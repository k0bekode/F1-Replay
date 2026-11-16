-- FastF1 can legitimately map several pre-session observations to replay time
-- zero. Keep every observation and use the identity key as the stable tie-break.
ALTER TABLE f1_replay.weather_sample
    DROP CONSTRAINT IF EXISTS weather_sample_replay_session_id_replay_timestamp_key;

CREATE INDEX weather_sample_session_time_idx
    ON f1_replay.weather_sample (replay_session_id, replay_timestamp, weather_sample_id);
