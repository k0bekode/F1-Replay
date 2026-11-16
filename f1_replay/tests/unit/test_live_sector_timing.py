import pytest

from f1_replay.models.race_timing import LapCompletion
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
)
from f1_replay.models.replay_session import ReplaySession, ReplaySessionType
from f1_replay.replay.sectors import LiveSectorTimingService


def _session(session_type=ReplaySessionType.RACE):
    driver = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8000",
        (
            DriverReplaySample(30.0, lap_number=2),
            DriverReplaySample(60.0, lap_number=2),
        ),
        lap_completions=(
            LapCompletion(
                1,
                30.0,
                lap_time_seconds=30.0,
                sector_1_seconds=10.0,
                sector_2_seconds=10.0,
                sector_3_seconds=10.0,
                sector_1_timestamp=10.0,
                sector_2_timestamp=20.0,
                sector_3_timestamp=30.0,
            ),
            LapCompletion(
                2,
                60.0,
                lap_time_seconds=30.0,
                sector_1_seconds=10.0,
                sector_2_seconds=10.0,
                sector_3_seconds=10.0,
                sector_1_timestamp=40.0,
                sector_2_timestamp=50.0,
                sector_3_timestamp=60.0,
            ),
        ),
    )
    return LoadedReplaySession(
        ReplaySession(session_type, 1),
        "Test Grand Prix",
        (driver,),
        60.0,
        2,
        ("timing",),
    ), driver


def test_progress_changes_fluidly_between_samples() -> None:
    session, driver = _session()
    service = LiveSectorTimingService(session)
    sample = driver.samples[0]

    first = service.frame("NOR", sample, 35.0)
    second = service.frame("NOR", sample, 35.1)

    assert first.current_sector == 1
    assert first.sectors[0].progress == 0.5
    assert second.sectors[0].progress == pytest.approx(0.51)


def test_crossings_drive_exact_sector_and_completion_token() -> None:
    session, driver = _session(ReplaySessionType.QUALIFYING)
    service = LiveSectorTimingService(session)

    before = service.frame("NOR", driver.samples[0], 39.999)
    after = service.frame("NOR", driver.samples[0], 40.0)

    assert before.current_sector == 1
    assert not before.sectors[0].completed
    assert after.current_sector == 2
    assert after.sectors[0].completed
    assert after.sectors[0].progress == 1.0
    assert after.latest_completed_sector == 1
    assert after.latest_completion_token


def test_seek_snapshot_is_deterministic() -> None:
    session, driver = _session(ReplaySessionType.SPRINT)
    service = LiveSectorTimingService(session)
    sample = driver.samples[0]

    original = service.frame("NOR", sample, 47.25)
    service.frame("NOR", sample, 58.0)

    assert service.frame("NOR", sample, 47.25) == original
