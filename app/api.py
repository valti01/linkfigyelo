import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field, HttpUrl

from app.config import load_settings
from app.db import make_pool, migrate
from app.logging_setup import setup_logging

log = logging.getLogger("api")
STATIC_DIR = Path(__file__).parent / "static"

REQUESTS = Counter("linkfigyelo_http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram(
    "linkfigyelo_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5),
)


class TargetIn(BaseModel):
    url: HttpUrl
    name: str | None = Field(default=None, max_length=100)
    interval_s: int = Field(default=60, ge=10, le=86400)


class Target(BaseModel):
    id: int
    url: str
    name: str
    interval_s: int
    status: str
    consecutive_failures: int
    created_at: datetime


class TargetDetail(Target):
    uptime_24h: float | None
    open_incident_id: int | None


class Check(BaseModel):
    checked_at: datetime
    ok: bool
    status_code: int | None
    latency_ms: int
    error: str | None


class Incident(BaseModel):
    id: int
    opened_at: datetime
    closed_at: datetime | None
    reason: str


def create_app(database_url: str | None = None, run_migrations: bool = True) -> FastAPI:
    settings = load_settings()
    db_url = database_url or settings.database_url

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if run_migrations:
            migrate(db_url)
        app.state.pool = make_pool(db_url)
        yield
        app.state.pool.close()

    app = FastAPI(title="Linkfigyelő", version="1.0", lifespan=lifespan)

    @app.middleware("http")
    async def observe(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["x-request-id"] = request_id
            return response
        finally:
            route = request.scope.get("route")
            path = route.path if route else "unmatched"
            elapsed = time.perf_counter() - start
            if path not in ("/metrics", "/healthz", "/readyz"):
                REQUESTS.labels(request.method, path, str(status)).inc()
                LATENCY.labels(request.method, path).observe(elapsed)
                log.info(
                    "request",
                    extra={
                        "request_id": request_id,
                        "method": request.method,
                        "path": path,
                        "status": status,
                        "duration_ms": round(elapsed * 1000, 1),
                    },
                )

    def query(sql: str, params: tuple = (), one: bool = False):
        with app.state.pool.connection() as conn:
            cur = conn.execute(sql, params)
            return cur.fetchone() if one else cur.fetchall()

    def get_target_or_404(target_id: int) -> dict:
        row = query("SELECT * FROM targets WHERE id = %s", (target_id,), one=True)
        if row is None:
            raise HTTPException(404, "target not found")
        return row

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return {"status": "ok", "version": os.environ.get("APP_VERSION", "dev")}

    @app.get("/readyz", include_in_schema=False)
    def readyz():
        try:
            query("SELECT 1", one=True)
        except psycopg.Error as exc:
            raise HTTPException(503, "database unavailable") from exc
        return {"status": "ready"}

    @app.get("/metrics", include_in_schema=False)
    async def metrics():
        return Response(await run_in_threadpool(generate_latest), media_type=CONTENT_TYPE_LATEST)

    @app.post("/targets", status_code=201, response_model=Target)
    def create_target(body: TargetIn):
        url = str(body.url)
        try:
            return query(
                "INSERT INTO targets (url, name, interval_s) VALUES (%s, %s, %s) RETURNING *",
                (url, body.name or body.url.host, body.interval_s),
                one=True,
            )
        except psycopg.errors.UniqueViolation as exc:
            raise HTTPException(409, "target already registered") from exc

    @app.get("/targets", response_model=list[Target])
    def list_targets(status: str | None = Query(default=None, pattern="^(unknown|up|down)$")):
        if status:
            return query("SELECT * FROM targets WHERE status = %s ORDER BY id", (status,))
        return query("SELECT * FROM targets ORDER BY id")

    @app.get("/targets/{target_id}", response_model=TargetDetail)
    def get_target(target_id: int):
        target = get_target_or_404(target_id)
        stats = query(
            "SELECT avg(ok::int)::float AS uptime FROM checks"
            " WHERE target_id = %s AND checked_at > now() - interval '24 hours'",
            (target_id,),
            one=True,
        )
        incident = query(
            "SELECT id FROM incidents WHERE target_id = %s AND closed_at IS NULL", (target_id,), one=True
        )
        return {
            **target,
            "uptime_24h": stats["uptime"],
            "open_incident_id": incident["id"] if incident else None,
        }

    @app.get("/targets/{target_id}/checks", response_model=list[Check])
    def list_checks(target_id: int, limit: int = Query(default=50, ge=1, le=500)):
        get_target_or_404(target_id)
        return query(
            "SELECT * FROM checks WHERE target_id = %s ORDER BY checked_at DESC, id DESC LIMIT %s",
            (target_id, limit),
        )

    @app.get("/targets/{target_id}/incidents", response_model=list[Incident])
    def list_incidents(target_id: int):
        get_target_or_404(target_id)
        return query("SELECT * FROM incidents WHERE target_id = %s ORDER BY opened_at DESC", (target_id,))

    @app.delete("/targets/{target_id}", status_code=204)
    def delete_target(target_id: int):
        get_target_or_404(target_id)
        query("DELETE FROM targets WHERE id = %s RETURNING id", (target_id,), one=True)
        return Response(status_code=204)

    return app


def main() -> None:
    import uvicorn

    settings = load_settings()
    setup_logging(settings.log_level)
    uvicorn.run(create_app(), host="0.0.0.0", port=8000, log_config=None)


if __name__ == "__main__":
    main()
