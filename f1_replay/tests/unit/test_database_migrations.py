from importlib.resources import files


def test_replay_migration_contains_normalised_core_tables() -> None:
    sql = files("f1_replay.database.migrations").joinpath("001_replay_store.sql").read_text(encoding="utf-8")

    for table in (
        "race_weekend", "replay_session", "session_entry",
        "telemetry_sample", "timing_update", "lap_completion", "replay_history",
    ):
        assert f"CREATE TABLE f1_replay.{table}" in sql
    assert "UNIQUE (session_entry_id, replay_timestamp)" in sql
    assert "CHECK (humidity_percent IS NULL OR humidity_percent BETWEEN 0 AND 100)" in sql


def test_weather_follow_up_migration_preserves_same_time_observations() -> None:
    sql = files("f1_replay.database.migrations").joinpath("003_allow_simultaneous_weather.sql").read_text(encoding="utf-8")

    assert "DROP CONSTRAINT IF EXISTS" in sql
    assert "weather_sample_id" in sql
