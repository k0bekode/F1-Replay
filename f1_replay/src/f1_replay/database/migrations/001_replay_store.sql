CREATE TABLE f1_replay.import_batch (
    import_batch_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name VARCHAR(40) NOT NULL,
    source_version VARCHAR(80),
    started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'complete', 'failed')),
    error_message TEXT
);

CREATE TABLE f1_replay.circuit (
    circuit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    circuit_key VARCHAR(120) NOT NULL UNIQUE,
    circuit_name VARCHAR(120) NOT NULL,
    country_name VARCHAR(120) NOT NULL,
    min_x DOUBLE PRECISION NOT NULL,
    max_x DOUBLE PRECISION NOT NULL,
    min_y DOUBLE PRECISION NOT NULL,
    max_y DOUBLE PRECISION NOT NULL,
    CHECK (min_x < max_x),
    CHECK (min_y < max_y)
);

CREATE TABLE f1_replay.circuit_layout (
    circuit_layout_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    circuit_id BIGINT NOT NULL REFERENCES f1_replay.circuit(circuit_id) ON DELETE RESTRICT,
    layout_hash CHAR(64) NOT NULL,
    track_width DOUBLE PRECISION NOT NULL CHECK (track_width > 0),
    rotation_degrees DOUBLE PRECISION NOT NULL DEFAULT 0,
    rotation_origin_x DOUBLE PRECISION NOT NULL,
    rotation_origin_y DOUBLE PRECISION NOT NULL,
    UNIQUE (circuit_id, layout_hash)
);

CREATE TABLE f1_replay.circuit_corner (
    circuit_corner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    circuit_layout_id BIGINT NOT NULL REFERENCES f1_replay.circuit_layout(circuit_layout_id) ON DELETE CASCADE,
    corner_order INTEGER NOT NULL CHECK (corner_order >= 0),
    label VARCHAR(30) NOT NULL,
    x_coordinate DOUBLE PRECISION NOT NULL,
    y_coordinate DOUBLE PRECISION NOT NULL,
    UNIQUE (circuit_layout_id, corner_order)
);

CREATE TABLE f1_replay.track_control_point (
    control_point_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    circuit_layout_id BIGINT NOT NULL REFERENCES f1_replay.circuit_layout(circuit_layout_id) ON DELETE CASCADE,
    point_order INTEGER NOT NULL CHECK (point_order >= 0),
    x_coordinate DOUBLE PRECISION NOT NULL,
    y_coordinate DOUBLE PRECISION NOT NULL,
    UNIQUE (circuit_layout_id, point_order)
);

CREATE TABLE f1_replay.generated_track_sample (
    generated_sample_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    circuit_layout_id BIGINT NOT NULL REFERENCES f1_replay.circuit_layout(circuit_layout_id) ON DELETE CASCADE,
    sample_order INTEGER NOT NULL CHECK (sample_order >= 0),
    centre_x DOUBLE PRECISION NOT NULL,
    centre_y DOUBLE PRECISION NOT NULL,
    left_x DOUBLE PRECISION NOT NULL,
    left_y DOUBLE PRECISION NOT NULL,
    right_x DOUBLE PRECISION NOT NULL,
    right_y DOUBLE PRECISION NOT NULL,
    tangent_x DOUBLE PRECISION NOT NULL,
    tangent_y DOUBLE PRECISION NOT NULL,
    normal_x DOUBLE PRECISION NOT NULL,
    normal_y DOUBLE PRECISION NOT NULL,
    cumulative_distance DOUBLE PRECISION NOT NULL CHECK (cumulative_distance >= 0),
    UNIQUE (circuit_layout_id, sample_order)
);

CREATE TABLE f1_replay.race_weekend (
    race_weekend_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    season INTEGER NOT NULL CHECK (season BETWEEN 1950 AND 2200),
    round_number INTEGER NOT NULL CHECK (round_number > 0),
    event_name VARCHAR(160) NOT NULL,
    circuit_id BIGINT REFERENCES f1_replay.circuit(circuit_id) ON DELETE RESTRICT,
    UNIQUE (season, round_number)
);

CREATE TABLE f1_replay.replay_session (
    replay_session_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    race_weekend_id BIGINT NOT NULL REFERENCES f1_replay.race_weekend(race_weekend_id) ON DELETE CASCADE,
    circuit_layout_id BIGINT REFERENCES f1_replay.circuit_layout(circuit_layout_id) ON DELETE RESTRICT,
    import_batch_id BIGINT REFERENCES f1_replay.import_batch(import_batch_id) ON DELETE SET NULL,
    session_type VARCHAR(20) NOT NULL CHECK (session_type IN ('qualifying', 'sprint', 'race')),
    session_number INTEGER NOT NULL CHECK (session_number BETWEEN 1 AND 9),
    scheduled_start TIMESTAMPTZ,
    duration_seconds DOUBLE PRECISION NOT NULL CHECK (duration_seconds >= 0),
    lap_count INTEGER CHECK (lap_count IS NULL OR lap_count >= 0),
    available_data TEXT[] NOT NULL DEFAULT '{}',
    circuit_unavailable_reason TEXT,
    timing_warnings TEXT[] NOT NULL DEFAULT '{}',
    session_origin_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    is_complete BOOLEAN NOT NULL DEFAULT FALSE,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (race_weekend_id, session_type)
);

CREATE TABLE f1_replay.driver (
    driver_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    driver_code VARCHAR(10) NOT NULL UNIQUE,
    driver_name VARCHAR(160) NOT NULL,
    driver_number VARCHAR(10) NOT NULL DEFAULT ''
);

CREATE TABLE f1_replay.team (
    team_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    team_name VARCHAR(160) NOT NULL UNIQUE,
    team_colour VARCHAR(20)
);

CREATE TABLE f1_replay.session_entry (
    session_entry_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session(replay_session_id) ON DELETE CASCADE,
    driver_id BIGINT NOT NULL REFERENCES f1_replay.driver(driver_id) ON DELETE RESTRICT,
    team_id BIGINT NOT NULL REFERENCES f1_replay.team(team_id) ON DELETE RESTRICT,
    grid_position INTEGER CHECK (grid_position IS NULL OR grid_position >= 0),
    pit_lane_start BOOLEAN NOT NULL DEFAULT FALSE,
    did_not_start BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (replay_session_id, driver_id)
);

CREATE TABLE f1_replay.telemetry_sample (
    telemetry_sample_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_entry_id BIGINT NOT NULL REFERENCES f1_replay.session_entry(session_entry_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    x_coordinate DOUBLE PRECISION,
    y_coordinate DOUBLE PRECISION,
    speed_kmh DOUBLE PRECISION CHECK (speed_kmh IS NULL OR speed_kmh >= 0),
    rpm INTEGER CHECK (rpm IS NULL OR rpm >= 0),
    gear INTEGER,
    throttle_percent DOUBLE PRECISION CHECK (throttle_percent IS NULL OR throttle_percent BETWEEN 0 AND 100),
    brake_applied BOOLEAN,
    drs INTEGER,
    lap_number INTEGER CHECK (lap_number IS NULL OR lap_number >= 1),
    race_position INTEGER CHECK (race_position IS NULL OR race_position >= 1),
    last_lap_time_seconds DOUBLE PRECISION CHECK (last_lap_time_seconds IS NULL OR last_lap_time_seconds >= 0),
    position_estimated BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (session_entry_id, replay_timestamp)
);

CREATE TABLE f1_replay.timing_update (
    timing_update_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_entry_id BIGINT NOT NULL REFERENCES f1_replay.session_entry(session_entry_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    position INTEGER CHECK (position IS NULL OR position >= 1),
    gap_to_leader VARCHAR(40),
    interval_to_ahead VARCHAR(40),
    completed_laps INTEGER CHECK (completed_laps IS NULL OR completed_laps >= 0),
    leader_number VARCHAR(10),
    ahead_number VARCHAR(10),
    position_timestamp DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (position_timestamp >= 0),
    UNIQUE (session_entry_id, replay_timestamp)
);

CREATE TABLE f1_replay.lap_completion (
    lap_completion_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_entry_id BIGINT NOT NULL REFERENCES f1_replay.session_entry(session_entry_id) ON DELETE CASCADE,
    lap_number INTEGER NOT NULL CHECK (lap_number >= 1),
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    position INTEGER CHECK (position IS NULL OR position >= 1),
    lap_time_seconds DOUBLE PRECISION CHECK (lap_time_seconds IS NULL OR lap_time_seconds >= 0),
    counts_for_fastest BOOLEAN NOT NULL DEFAULT TRUE,
    sector_1_seconds DOUBLE PRECISION,
    sector_2_seconds DOUBLE PRECISION,
    sector_3_seconds DOUBLE PRECISION,
    counts_for_sector_records BOOLEAN NOT NULL DEFAULT TRUE,
    sector_1_timestamp DOUBLE PRECISION,
    sector_2_timestamp DOUBLE PRECISION,
    sector_3_timestamp DOUBLE PRECISION,
    UNIQUE (session_entry_id, lap_number)
);

CREATE TABLE f1_replay.tyre_update (
    tyre_update_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_entry_id BIGINT NOT NULL REFERENCES f1_replay.session_entry(session_entry_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    compound VARCHAR(20) CHECK (compound IS NULL OR compound IN ('SOFT','MEDIUM','HARD','INTERMEDIATE','WET')),
    source VARCHAR(80) NOT NULL,
    UNIQUE (session_entry_id, replay_timestamp)
);

CREATE TABLE f1_replay.pit_visit (
    pit_visit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_entry_id BIGINT NOT NULL REFERENCES f1_replay.session_entry(session_entry_id) ON DELETE CASCADE,
    visit_number INTEGER NOT NULL CHECK (visit_number >= 1),
    entry_timestamp DOUBLE PRECISION,
    exit_timestamp DOUBLE PRECISION,
    entry_lap INTEGER,
    exit_lap INTEGER,
    source VARCHAR(80) NOT NULL,
    active_from DOUBLE PRECISION NOT NULL DEFAULT 0,
    observed_until DOUBLE PRECISION,
    CHECK (entry_timestamp IS NULL OR entry_timestamp >= 0),
    CHECK (exit_timestamp IS NULL OR exit_timestamp >= 0),
    CHECK (entry_timestamp IS NULL OR exit_timestamp IS NULL OR exit_timestamp >= entry_timestamp),
    UNIQUE (session_entry_id, visit_number)
);

CREATE TABLE f1_replay.driver_status_event (
    driver_status_event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_entry_id BIGINT NOT NULL REFERENCES f1_replay.session_entry(session_entry_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    status VARCHAR(20) NOT NULL CHECK (status IN ('racing','stopped','retired','finished','dns')),
    source VARCHAR(80) NOT NULL,
    UNIQUE (session_entry_id, replay_timestamp, status)
);

CREATE TABLE f1_replay.race_control_event (
    race_control_event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session(replay_session_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    category VARCHAR(80) NOT NULL,
    message TEXT NOT NULL,
    flag VARCHAR(40) NOT NULL DEFAULT '',
    scope VARCHAR(40) NOT NULL DEFAULT '',
    sector INTEGER,
    UNIQUE (replay_session_id, replay_timestamp, category, message)
);

CREATE TABLE f1_replay.track_status_event (
    track_status_event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session(replay_session_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    status VARCHAR(20) NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    UNIQUE (replay_session_id, replay_timestamp, status)
);

CREATE TABLE f1_replay.session_status_event (
    session_status_event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session(replay_session_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    status VARCHAR(40) NOT NULL,
    UNIQUE (replay_session_id, replay_timestamp, status)
);

CREATE TABLE f1_replay.weather_sample (
    weather_sample_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session(replay_session_id) ON DELETE CASCADE,
    replay_timestamp DOUBLE PRECISION NOT NULL CHECK (replay_timestamp >= 0),
    air_temperature_c DOUBLE PRECISION,
    track_temperature_c DOUBLE PRECISION,
    humidity_percent DOUBLE PRECISION CHECK (humidity_percent IS NULL OR humidity_percent BETWEEN 0 AND 100),
    wind_speed_kmh DOUBLE PRECISION CHECK (wind_speed_kmh IS NULL OR wind_speed_kmh >= 0),
    UNIQUE (replay_session_id, replay_timestamp)
);

CREATE TABLE f1_replay.replay_history (
    replay_history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    replay_session_id BIGINT NOT NULL REFERENCES f1_replay.replay_session(replay_session_id) ON DELETE CASCADE,
    last_opened_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_position_seconds DOUBLE PRECISION NOT NULL DEFAULT 0 CHECK (last_position_seconds >= 0),
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (replay_session_id)
);
