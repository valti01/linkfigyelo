import logging
import signal
import time

import httpx
from prometheus_client import Counter, Gauge, Histogram, start_http_server
from psycopg_pool import ConnectionPool

from app.checker import Action, check_url, evaluate
from app.config import Settings, load_settings
from app.db import make_pool, migrate
from app.logging_setup import setup_logging

log = logging.getLogger("worker")

CHECKS = Counter("linkfigyelo_checks_total", "Completed target checks", ["result"])
CHECK_LATENCY = Histogram(
    "linkfigyelo_check_duration_seconds",
    "Latency of the checked targets",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
INCIDENTS = Counter("linkfigyelo_incidents_total", "Incident transitions", ["action"])
OPEN_INCIDENTS = Gauge("linkfigyelo_open_incidents", "Currently open incidents")
LAST_CYCLE = Gauge("linkfigyelo_worker_last_cycle_timestamp_seconds", "End of the last successful cycle")
CYCLE_ERRORS = Counter("linkfigyelo_worker_cycle_errors_total", "Worker cycles that failed")

CLAIM_SQL = """
UPDATE targets t
   SET next_check_at = now() + make_interval(secs => t.interval_s)
  FROM (SELECT id FROM targets
         WHERE next_check_at <= now()
         ORDER BY next_check_at
         LIMIT %s
         FOR UPDATE SKIP LOCKED) due
 WHERE t.id = due.id
RETURNING t.id, t.url
"""


def run_once(pool: ConnectionPool, client: httpx.Client, settings: Settings) -> int:
    """Claims due targets, checks them and stores the results. Returns the number checked."""
    with pool.connection() as conn:
        claimed = conn.execute(CLAIM_SQL, (settings.batch_size,)).fetchall()

    for row in claimed:
        result = check_url(client, row["url"])
        CHECKS.labels("ok" if result.ok else "fail").inc()
        CHECK_LATENCY.observe(result.latency_ms / 1000)

        with pool.connection() as conn, conn.transaction():
            target = conn.execute(
                "SELECT status, consecutive_failures FROM targets WHERE id = %s FOR UPDATE",
                (row["id"],),
            ).fetchone()
            if target is None:  # deleted while being checked
                continue
            conn.execute(
                "INSERT INTO checks (target_id, ok, status_code, latency_ms, error)"
                " VALUES (%s, %s, %s, %s, %s)",
                (row["id"], result.ok, result.status_code, result.latency_ms, result.error),
            )
            tr = evaluate(
                target["status"], target["consecutive_failures"], result.ok, settings.fail_threshold
            )
            conn.execute(
                "UPDATE targets SET status = %s, consecutive_failures = %s WHERE id = %s",
                (tr.status, tr.consecutive_failures, row["id"]),
            )
            if tr.action is Action.OPEN_INCIDENT:
                conn.execute(
                    "INSERT INTO incidents (target_id, reason) VALUES (%s, %s)",
                    (row["id"], result.error or "check failed"),
                )
            elif tr.action is Action.CLOSE_INCIDENT:
                conn.execute(
                    "UPDATE incidents SET closed_at = now() WHERE target_id = %s AND closed_at IS NULL",
                    (row["id"],),
                )

        if tr.action is not Action.NONE:
            INCIDENTS.labels(tr.action.value).inc()
            log.warning(
                "incident %s",
                "opened" if tr.action is Action.OPEN_INCIDENT else "closed",
                extra={"target_id": row["id"], "url": row["url"], "error": result.error},
            )

    with pool.connection() as conn:
        n_open = conn.execute("SELECT count(*) AS n FROM incidents WHERE closed_at IS NULL").fetchone()["n"]
    OPEN_INCIDENTS.set(n_open)
    return len(claimed)


def prune(pool: ConnectionPool, retention_days: int) -> int:
    with pool.connection() as conn:
        cur = conn.execute(
            "DELETE FROM checks WHERE checked_at < now() - make_interval(days => %s)", (retention_days,)
        )
        return cur.rowcount


def main() -> None:
    settings = load_settings()
    setup_logging(settings.log_level)
    migrate(settings.database_url)
    start_http_server(settings.worker_metrics_port)
    pool = make_pool(settings.database_url, max_size=4)

    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    log.info("worker started", extra={"fail_threshold": settings.fail_threshold})
    last_prune = 0.0
    with httpx.Client(timeout=settings.http_timeout_s, headers={"User-Agent": "linkfigyelo/1"}) as client:
        while not stopping:
            try:
                checked = run_once(pool, client, settings)
                if time.monotonic() - last_prune > 3600:
                    prune(pool, settings.retention_days)
                    last_prune = time.monotonic()
                LAST_CYCLE.set_to_current_time()
            except Exception:
                # Database restarts land here. The loop keeps going and the
                # pool reconnects once Postgres is back.
                CYCLE_ERRORS.inc()
                log.exception("worker cycle failed")
                checked = 0
            if not checked:
                time.sleep(settings.poll_interval_s)
    pool.close()
    log.info("worker stopped")


if __name__ == "__main__":
    main()
