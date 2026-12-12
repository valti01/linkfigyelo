"""The three documented user flows, run against a real Postgres and a local HTTP target."""

import httpx
import psycopg

from app.config import load_settings
from app.worker import run_once

SETTINGS = load_settings()


def cycle(pool, db_url):
    """Makes every target due and runs one worker cycle."""
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("UPDATE targets SET next_check_at = now()")
    with httpx.Client(timeout=2) as http:
        return run_once(pool, http, SETTINGS)


def test_flow1_register_and_see_status(client, pool, clean_db, fake_target):
    tid = client.post("/targets", json={"url": fake_target.url, "name": "demo"}).json()["id"]

    assert cycle(pool, clean_db) == 1

    target = client.get(f"/targets/{tid}").json()
    assert target["status"] == "up"
    assert target["uptime_24h"] == 1.0


def test_flow2_history(client, pool, clean_db, fake_target):
    tid = client.post("/targets", json={"url": fake_target.url}).json()["id"]
    for _ in range(3):
        cycle(pool, clean_db)

    checks = client.get(f"/targets/{tid}/checks?limit=2").json()
    assert len(checks) == 2
    assert all(c["ok"] and c["status_code"] == 200 for c in checks)


def test_flow3_outage_opens_and_recovery_closes_incident(client, pool, clean_db, fake_target):
    tid = client.post("/targets", json={"url": fake_target.url}).json()["id"]
    cycle(pool, clean_db)

    fake_target.healthy = False
    for _ in range(SETTINGS.fail_threshold - 1):
        cycle(pool, clean_db)
    assert client.get(f"/targets/{tid}/incidents").json() == []

    cycle(pool, clean_db)
    detail = client.get(f"/targets/{tid}").json()
    assert detail["status"] == "down"
    assert detail["open_incident_id"] is not None
    assert client.get("/targets?status=down").json()[0]["id"] == tid

    fake_target.healthy = True
    cycle(pool, clean_db)
    detail = client.get(f"/targets/{tid}").json()
    incidents = client.get(f"/targets/{tid}/incidents").json()
    assert detail["status"] == "up"
    assert detail["open_incident_id"] is None
    assert len(incidents) == 1
    assert incidents[0]["closed_at"] is not None
    assert incidents[0]["reason"] == "HTTP 503"


def test_unreachable_target_counts_as_failure(client, pool, clean_db):
    tid = client.post("/targets", json={"url": "http://127.0.0.1:9/"}).json()["id"]
    cycle(pool, clean_db)
    checks = client.get(f"/targets/{tid}/checks").json()
    assert checks[0]["ok"] is False
    assert checks[0]["status_code"] is None


def test_claimed_targets_are_not_picked_again(client, pool, clean_db, fake_target):
    for i in range(5):
        client.post("/targets", json={"url": f"{fake_target.url}?n={i}"})
    with psycopg.connect(clean_db, autocommit=True) as conn:
        conn.execute("UPDATE targets SET next_check_at = now()")
    with httpx.Client(timeout=2) as http:
        first = run_once(pool, http, SETTINGS)
        second = run_once(pool, http, SETTINGS)
    assert (first, second) == (5, 0)
