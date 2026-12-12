import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.db import make_pool, migrate

DB_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://linkfigyelo:linkfigyelo@localhost:55432/linkfigyelo_test"
)


@pytest.fixture(scope="session")
def db_url():
    try:
        with psycopg.connect(DB_URL, autocommit=True) as conn:
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    except psycopg.OperationalError as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"no test database: {exc}")
    migrate(DB_URL)
    return DB_URL


@pytest.fixture(autouse=False)
def clean_db(db_url):
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute("TRUNCATE targets, checks, incidents RESTART IDENTITY CASCADE")
    return db_url


@pytest.fixture
def client(clean_db):
    with TestClient(create_app(clean_db, run_migrations=False)) as c:
        yield c


@pytest.fixture
def pool(clean_db):
    p = make_pool(clean_db, max_size=2)
    yield p
    p.close()


class FakeTarget:
    """Local HTTP server whose health can be switched on and off from a test."""

    def __init__(self):
        self.healthy = True
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if outer.healthy else 503)
                self.end_headers()
                self.wfile.write(b"ok" if outer.healthy else b"down")

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/health"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


@pytest.fixture
def fake_target():
    t = FakeTarget()
    yield t
    t.close()
