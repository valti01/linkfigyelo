import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    fail_threshold: int
    http_timeout_s: float
    batch_size: int
    poll_interval_s: float
    retention_days: int
    worker_metrics_port: int
    log_level: str


def load_settings() -> Settings:
    return Settings(
        database_url=os.environ.get(
            "DATABASE_URL", "postgresql://linkfigyelo:linkfigyelo@localhost:5432/linkfigyelo"
        ),
        fail_threshold=int(os.environ.get("FAIL_THRESHOLD", "3")),
        http_timeout_s=float(os.environ.get("HTTP_TIMEOUT_S", "5")),
        batch_size=int(os.environ.get("BATCH_SIZE", "20")),
        poll_interval_s=float(os.environ.get("POLL_INTERVAL_S", "2")),
        retention_days=int(os.environ.get("RETENTION_DAYS", "14")),
        worker_metrics_port=int(os.environ.get("WORKER_METRICS_PORT", "9100")),
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )
