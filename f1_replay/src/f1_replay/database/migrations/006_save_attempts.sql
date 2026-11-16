CREATE TABLE f1_replay.save_attempt (
    save_token UUID PRIMARY KEY,
    season INTEGER NOT NULL,
    round_number INTEGER NOT NULL,
    session_type VARCHAR(20) NOT NULL,
    backend_pid INTEGER NOT NULL,
    backend_start TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running','saved','interrupted')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMPTZ
);
CREATE UNIQUE INDEX one_active_save_per_session ON f1_replay.save_attempt
    (season,round_number,session_type) WHERE status='running';
