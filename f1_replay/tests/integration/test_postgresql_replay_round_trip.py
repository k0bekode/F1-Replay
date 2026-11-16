"""Opt-in tests against a real disposable PostgreSQL database."""

import math
import os

import pytest

from f1_replay.database import DatabaseConfig, database_read_transaction, database_transaction
from f1_replay.database.migration_runner import apply_migrations
from f1_replay.database.replay_repository import ReplayRepository
from f1_replay.models.race_timing import DriverTimingUpdate, LapCompletion, TyreCompoundUpdate
from f1_replay.models.replay_loading import (
    DriverReplaySample, DriverReplaySeries, LoadedReplaySession, LoadedWeekendReplay,
    RaceControlReplayEvent, WeatherReplaySample,
)
from f1_replay.models.replay_session import ReplayScope, ReplaySession, ReplaySessionType, WeekendReplayPlan
from f1_replay.track.circuit_geometry import build_circuit_geometry

pytestmark = pytest.mark.skipif(
    os.environ.get("F1_REPLAY_TEST_DATABASE") != "1",
    reason="set F1_REPLAY_TEST_DATABASE=1 for disposable PostgreSQL tests",
)


def test_complete_replay_round_trip_is_idempotent() -> None:
    config = DatabaseConfig.from_environment()
    if not config.dbname.startswith("test_f1_replay_"):
        pytest.fail("Integration tests require a dedicated test_f1_replay_ database")
    marker = os.environ.get("F1_REPLAY_DISPOSABLE_DATABASE")
    if marker != config.dbname or config.dbname == "test_f1_replay_restore":
        pytest.fail("A dedicated disposable target must be explicitly confirmed; restored evidence is protected")
    scheduled = ReplaySession(ReplaySessionType.RACE, 5)
    plan = WeekendReplayPlan(2024, 1, "Test Grand Prix", ReplayScope.RACE_ONLY, (scheduled,))
    points = tuple(
        (1000.0 * math.cos(index * math.tau / 24), 1000.0 * math.sin(index * math.tau / 24))
        for index in range(24)
    )
    driver = DriverReplaySeries(
        "TST", "Test Driver", "Test Team", "112233",
        (DriverReplaySample(0.0, 1.0, 2.0, 200.0, 10000, 7, 80.0, False, 10, 1, 1, None),),
        grid_position=1, driver_number="99",
        timing_updates=(DriverTimingUpdate(0.0, 1, "LEADER", "", 0, "99", None, 0.0),),
        lap_completions=(LapCompletion(1, 90.0, 1, 90.0),),
        tyre_updates=(TyreCompoundUpdate(0.0, "SOFT"),),
    )
    session = LoadedReplaySession(
        scheduled, plan.event_name, (driver,), 90.0, 1,
        ("telemetry", "timing"), "Test Circuit", "United Kingdom",
        weather_samples=(WeatherReplaySample(0.0, 20.0, 30.0, 50.0, 10.0),),
        race_control_events=(RaceControlReplayEvent(0.0, "Flag", "GREEN LIGHT"),),
        circuit_geometry=build_circuit_geometry(points),
    )
    replay = LoadedWeekendReplay(plan, (session,))

    with database_transaction(config) as connection:
        apply_migrations(connection)
        repository = ReplayRepository(connection)
        repository.save_weekend(replay)
        repository.save_weekend(replay)
    with database_read_transaction(config) as connection:
        restored = ReplayRepository(connection).load_weekend(plan)

    assert restored is not None
    assert restored.sessions[0].drivers[0].samples == driver.samples
    assert restored.sessions[0].drivers[0].timing_updates == driver.timing_updates
    assert restored.sessions[0].drivers[0].lap_completions == driver.lap_completions
    assert restored.sessions[0].circuit_geometry is not None
    assert len(restored.sessions[0].circuit_geometry.centre_line) > 100

    # Later imports may update shared metadata, but must not rewrite history.
    with database_transaction(config) as connection:
        with connection.cursor() as cursor:
            cursor.execute("UPDATE f1_replay.driver SET driver_name='Later name' WHERE driver_code='TST'")
        from f1_replay.database.corrections import set_correction
        set_correction(connection,restored.sessions[0].storage_session_id,"TST","driver_name","Corrected name","Synthetic correction test")
    with database_read_transaction(config) as connection:
        corrected=ReplayRepository(connection).load_weekend(plan)
    assert corrected.sessions[0].drivers[0].driver_name == "Corrected name"
    assert corrected.sessions[0].storage_fingerprint == restored.sessions[0].storage_fingerprint
    with database_transaction(config) as connection:
        from f1_replay.database.corrections import set_correction
        set_correction(connection,restored.sessions[0].storage_session_id,"TST","driver_name","Corrected name","Reset test",enabled=False)
    with database_read_transaction(config) as connection:
        reset=ReplayRepository(connection).load_weekend(plan)
    assert reset.sessions[0].drivers[0].driver_name == "Test Driver"

    # A damaged sample must be detected before replaying it.
    with pytest.raises(ValueError,match="fingerprint"):
        with database_transaction(config) as connection:
            with connection.cursor() as cursor:
                cursor.execute("UPDATE f1_replay.telemetry_sample SET speed_kmh=123 WHERE session_entry_id IN (SELECT session_entry_id FROM f1_replay.session_entry WHERE replay_session_id=%s)",(restored.sessions[0].storage_session_id,))
            ReplayRepository(connection).load_weekend(plan)
