CREATE TABLE targets (
    id                   BIGSERIAL PRIMARY KEY,
    url                  TEXT NOT NULL UNIQUE,
    name                 TEXT NOT NULL,
    interval_s           INTEGER NOT NULL CHECK (interval_s BETWEEN 10 AND 86400),
    status               TEXT NOT NULL DEFAULT 'unknown' CHECK (status IN ('unknown', 'up', 'down')),
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    next_check_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX targets_next_check_idx ON targets (next_check_at);

CREATE TABLE checks (
    id          BIGSERIAL PRIMARY KEY,
    target_id   BIGINT NOT NULL REFERENCES targets (id) ON DELETE CASCADE,
    checked_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    ok          BOOLEAN NOT NULL,
    status_code INTEGER,
    latency_ms  INTEGER NOT NULL,
    error       TEXT
);

CREATE INDEX checks_target_time_idx ON checks (target_id, checked_at DESC);

CREATE TABLE incidents (
    id        BIGSERIAL PRIMARY KEY,
    target_id BIGINT NOT NULL REFERENCES targets (id) ON DELETE CASCADE,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_at TIMESTAMPTZ,
    reason    TEXT NOT NULL
);

CREATE UNIQUE INDEX incidents_one_open_per_target ON incidents (target_id) WHERE closed_at IS NULL;
