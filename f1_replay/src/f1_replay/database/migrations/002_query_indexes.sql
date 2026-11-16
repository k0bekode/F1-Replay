-- Primary keys and UNIQUE constraints in migration 001 already create the
-- playback-prefix indexes. These two cover queries not served by those indexes.
CREATE INDEX replay_history_recent_idx
    ON f1_replay.replay_history (last_opened_at DESC);
CREATE INDEX race_weekend_event_search_idx
    ON f1_replay.race_weekend USING GIN (to_tsvector('simple', event_name));
