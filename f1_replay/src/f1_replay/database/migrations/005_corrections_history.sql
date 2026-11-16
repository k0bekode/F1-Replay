CREATE TABLE f1_replay.manual_correction (
    correction_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session ON DELETE CASCADE,
    driver_code VARCHAR(10) NOT NULL DEFAULT '',
    field_name VARCHAR(40) NOT NULL CHECK (field_name IN
        ('circuit_name','country_name','driver_name','team_name','team_colour')),
    field_value VARCHAR(160) NOT NULL,
    source_reason TEXT NOT NULL CHECK (length(trim(source_reason)) > 0),
    revision INTEGER NOT NULL DEFAULT 1,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(replay_session_id,driver_code,field_name),
    CHECK ((field_name IN ('circuit_name','country_name') AND driver_code='') OR
           (field_name IN ('driver_name','team_name','team_colour') AND driver_code<>''))
);
ALTER TABLE f1_replay.replay_history
    ADD COLUMN payload_fingerprint CHAR(64),
    ADD COLUMN selected_driver_code VARCHAR(10),
    ADD COLUMN replay_speed DOUBLE PRECISION NOT NULL DEFAULT 1;
