from dataclasses import replace
from datetime import UTC, datetime

import fastf1
import pandas as pd

from f1_replay.importers.replay_session_cache import ReplaySessionCache
from f1_replay.importers.replay_session_composer import ReplaySessionComposer
from f1_replay.importers.replay_session_loader import FastF1ReplaySessionLoader
from f1_replay.models.replay_loading import ReplayLoadError, ReplayLoadStageState
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)


class FakeSession:
    def __init__(self, *, include_position: bool = True) -> None:
        self.load_arguments = None
        self.pos_data = (
            {
                "1": [
                    {"SessionTime": 0.0, "X": 10.0, "Y": 20.0},
                    {"SessionTime": 1.0, "X": 14.0, "Y": 26.0},
                ]
            }
            if include_position
            else {}
        )
        self.car_data = {
            "1": [
                {
                    "SessionTime": 0.0,
                    "Speed": 200.0,
                    "RPM": 10500,
                    "nGear": 6,
                    "Throttle": 75.0,
                    "Brake": False,
                    "DRS": 10,
                },
                {
                    "SessionTime": 1.0,
                    "Speed": 210.0,
                    "RPM": 10900,
                    "nGear": 7,
                    "Throttle": 82.0,
                    "Brake": True,
                    "DRS": 12,
                },
            ]
        }
        self.laps = [
            {
                "Driver": "VER",
                "LapStartTime": 0.0,
                "LapNumber": 1,
                "Position": 1,
            }
        ]
        self.results = [
            {
                "Abbreviation": "VER",
                "DriverNumber": "1",
                "FullName": "Max Verstappen",
                "TeamName": "Red Bull Racing",
                "TeamColor": "3671C6",
            }
        ]
        self.weather_data = [{"Time": 0.0, "AirTemp": 24.0}]
        self.race_control_messages = []
        self.track_status = []
        self.session_status = []
        self.event = {
            "CircuitName": "Miami International Autodrome",
            "Location": "Miami",
            "Country": "United States",
            "Session5DateUtc": datetime(2024, 5, 5, 20, 0, tzinfo=UTC),
        }

    def load(self, **kwargs) -> None:
        self.load_arguments = kwargs


def plan() -> WeekendReplayPlan:
    return WeekendReplayPlan(
        season=2024,
        round_number=6,
        event_name="Miami Grand Prix",
        scope=ReplayScope.RACE_ONLY,
        sessions=(ReplaySession(ReplaySessionType.RACE, 5),),
    )


def test_loader_converts_fastf1_tables_to_plain_records() -> None:
    session = FakeSession()
    updates = []
    loader = FastF1ReplaySessionLoader(lambda *_args: session)

    loaded = loader.load(plan(), updates.append)

    assert session.load_arguments == {
        "laps": True,
        "telemetry": True,
        "weather": True,
        "messages": True,
    }
    assert loaded.sessions[0].drivers[0].driver_name == "Max Verstappen"
    assert loaded.sessions[0].drivers[0].samples[0].timestamp == 0.0
    assert loaded.sessions[0].drivers[0].samples[-1].brake_applied is True
    assert loaded.sessions[0].sample_count == 2
    assert loaded.sessions[0].circuit_name == "Miami International Autodrome"
    assert loaded.sessions[0].scheduled_session.scheduled_start == datetime(
        2024, 5, 5, 20, 0, tzinfo=UTC
    )
    assert [update.state for update in updates].count(
        ReplayLoadStageState.COMPLETE
    ) == 4


def test_loader_preserves_track_and_session_status_timelines() -> None:
    session = FakeSession()
    session.session_start_time = 0.0
    session.track_status = [
        {"Time": 5.0, "Status": "4", "Message": "Safety Car"},
        {"Time": 15.0, "Status": "1", "Message": "All clear"},
    ]
    session.session_status = [
        {"Time": 0.0, "Status": "Started"},
        {"Time": 20.0, "Status": "Aborted"},
    ]

    loaded = FastF1ReplaySessionLoader(lambda *_: session).load(plan()).sessions[0]

    assert [
        (event.timestamp, event.status) for event in loaded.track_status_events
    ] == [
        (5.0, "4"),
        (15.0, "1"),
    ]
    assert [
        (event.timestamp, event.status) for event in loaded.session_status_events
    ] == [(0.0, "Started"), (20.0, "Aborted")]


def test_recorded_race_start_and_raw_timing_reach_the_main_controller() -> None:
    from f1_replay.replay.page_controller import ReplayPageController

    session = FakeSession()
    session.session_start_time = 100.0
    session.pos_data = {
        "1": [
            {"SessionTime": 99.8, "X": 10, "Y": 20},
            {"SessionTime": 110, "X": 30, "Y": 20},
            {"SessionTime": 200, "X": 50, "Y": 20},
        ]
    }
    session.car_data = {}
    session.results[0]["GridPosition"] = 1
    session.laps = [
        {
            "Driver": "VER",
            "LapStartTime": 101,
            "LapNumber": 1,
            "Time": 190,
            "Position": 2,
            "LapTime": 89,
        }
    ]
    session.replay_timing_data = [
        (99, {"Lines": {"1": {"Position": "1", "InPit": False}}}),
        (120, {"Lines": {"1": {"InPit": True}}}),
        (140, {"Lines": {"1": {"InPit": False}}}),
        (180, {"Lines": {"1": {"Position": "2"}}}),
    ]
    loaded = FastF1ReplaySessionLoader(lambda *_: session).load(plan())
    driver = loaded.sessions[0].drivers[0]
    assert loaded.sessions[0].session_origin_seconds == 100
    assert driver.samples[0].timestamp == 0
    assert driver.samples[0].x_coordinate == 10
    assert driver.pit_visits[0].duration_seconds == 20
    assert driver.lap_completions[0].timestamp == 90
    c = ReplayPageController(loaded)
    c.seek_relative(25)
    assert not c.frame().timing_tower.rows[0].pit_timer_text
    assert c.pit_timer_for_driver("VER").label == "IN PIT"
    assert c.pit_timer_for_driver("VER").elapsed_seconds == 5
    c.seek_relative(16)
    assert not c.frame().timing_tower.rows[0].pit_timer_text
    assert c.pit_timer_for_driver("VER").label == "OUT PIT"
    assert c.pit_timer_for_driver("VER").elapsed_seconds == 1
    c.toggle_timing_mode()
    c.toggle_timing_mode()
    assert c.frame().timing_tower.rows[0].interval_text == "—"
    c.seek_relative(49)
    assert c.frame().timing_tower.rows[0].interval_text == "00:01:30"


def test_dns_entry_is_not_dropped_when_it_has_no_telemetry() -> None:
    from f1_replay.replay.page_controller import ReplayPageController

    session = FakeSession()
    session.results.append(
        {
            "Abbreviation": "DNS",
            "DriverNumber": "2",
            "FullName": "Non Starter",
            "TeamName": "Test",
            "Status": "Did not start",
            "GridPosition": 0,
        }
    )
    loaded = FastF1ReplaySessionLoader(lambda *_: session).load(plan())
    frame = ReplayPageController(loaded).frame()
    assert len(frame.timing_tower.rows) == 2
    assert frame.timing_tower.rows[-1].status_text == "DNS"
    assert [marker.driver_code for marker in frame.track.markers] == ["VER"]


def test_numeric_lap_identity_preserves_last_finisher_and_duration():
    session = FakeSession()
    session.pos_data["1"].append({"SessionTime": 110, "X": 20, "Y": 30})
    session.session_status = [{"Time": 90, "Status": "Finished"}]
    session.results[0]["Status"] = "Lapped"
    session.laps = [
        {
            "Driver": "1",
            "Abbreviation": "VER",
            "LapStartTime": 0,
            "Time": 100,
            "LapNumber": 1,
            "Position": 1,
        }
    ]
    loaded = FastF1ReplaySessionLoader(lambda *_: session).load(plan())
    assert loaded.sessions[0].duration_seconds == 100
    assert loaded.sessions[0].drivers[0].status_events[-1].status == "finished"


def test_loader_rejects_session_without_position_samples() -> None:
    loader = FastF1ReplaySessionLoader(
        lambda *_args: FakeSession(include_position=False)
    )

    try:
        loader.load(plan())
    except ReplayLoadError as error:
        assert "Position data" in error.user_message
    else:
        raise AssertionError("missing position data should reject the replay")


def test_loader_converts_backend_failure_to_safe_message() -> None:
    def fail(*_args):
        raise ConnectionError("backend token and internal URL")

    loader = FastF1ReplaySessionLoader(fail)

    try:
        loader.load(plan())
    except ReplayLoadError as error:
        assert error.user_message == "The selected replay session could not be found."
        assert "backend token" not in error.user_message
    else:
        raise AssertionError("backend failure should become ReplayLoadError")


def test_loader_creates_and_enables_explicit_fastf1_cache(
    tmp_path, monkeypatch
) -> None:
    cache_directory = tmp_path / "fastf1-cache"
    enabled = []
    monkeypatch.setattr(
        "f1_replay.importers.replay_session_cache.configure_cache",
        lambda path: enabled.append(path),
    )
    loader = FastF1ReplaySessionLoader(
        lambda *_args: FakeSession(),
        cache_directory=cache_directory,
    )

    loader.load(plan())

    assert cache_directory.is_dir()
    assert enabled == [str(cache_directory)]


def test_timed_rows_downsamples_before_sample_composition() -> None:
    rows = [{"SessionTime": index / 20, "X": index, "Y": index} for index in range(21)]

    timed = ReplaySessionComposer._timed_rows(
        rows,
        minimum_interval=0.2,
    )

    assert [round(timestamp, 2) for timestamp, _ in timed] == [
        0.0,
        0.2,
        0.4,
        0.6,
        0.8,
        1.0,
    ]


def test_timed_rows_projects_only_requested_dataframe_fields() -> None:
    rows = pd.DataFrame(
        {
            "SessionTime": pd.to_timedelta([0.0, 0.1, 0.5, 1.0], unit="s"),
            "X": [10.0, 11.0, 15.0, 20.0],
            "Y": [20.0, 21.0, 25.0, 30.0],
            "UnusedTimestamp": pd.to_datetime(
                ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"]
            ),
        }
    )

    timed = ReplaySessionComposer._timed_rows(
        rows,
        minimum_interval=0.5,
        fields=("X", "Y"),
    )

    assert [timestamp for timestamp, _ in timed] == [0.0, 0.5, 1.0]
    assert [row for _, row in timed] == [
        {"X": 10.0, "Y": 20.0},
        {"X": 15.0, "Y": 25.0},
        {"X": 20.0, "Y": 30.0},
    ]


def test_driver_laps_matches_abbreviation_when_driver_column_is_numeric() -> None:
    laps = ReplaySessionComposer._driver_laps(
        "ALO",
        [
            {
                "Driver": "14",
                "Abbreviation": "ALO",
                "LapStartTime": 10.0,
                "LapNumber": 2,
                "Position": 8,
            }
        ],
    )

    assert laps == [(10.0, 2, None)]  # position 8 is not known at lap start


def test_session_timestamps_start_at_first_racing_lap() -> None:
    rows = [
        {"LapStartTime": 1200.0, "LapNumber": 1},
        {"LapStartTime": 1290.0, "LapNumber": 2},
    ]

    origin = ReplaySessionComposer._session_origin(rows)
    laps = ReplaySessionComposer._driver_laps(
        "ALO",
        [
            {
                "Abbreviation": "ALO",
                "LapStartTime": 1200.0,
                "LapNumber": 1,
                "Position": 8,
            }
        ],
        origin,
    )

    assert origin == 1200.0
    assert laps == [(0.0, 1, None)]


def test_normalised_timed_rows_keep_latest_pre_race_baseline() -> None:
    rows = [(1199.0, {"X": 1}), (1200.0, {"X": 2}), (1201.0, {"X": 3})]

    normalised = ReplaySessionComposer._normalise_timed_rows(rows, 1200.0)

    assert normalised == [(0.0, {"X": 2}), (1.0, {"X": 3})]


def test_prepared_replay_cache_skips_reloading_same_plan(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        "f1_replay.importers.replay_session_cache.configure_cache", lambda _path: None
    )
    calls = []

    def factory(*_args):
        calls.append(True)
        return FakeSession()

    first = FastF1ReplaySessionLoader(
        factory,
        cache_directory=tmp_path / "cache",
    ).load(plan())
    second = FastF1ReplaySessionLoader(
        lambda *_args: (_ for _ in ()).throw(AssertionError("factory called")),
        cache_directory=tmp_path / "cache",
    ).load(plan())

    assert calls == [True]
    assert second == first


def test_prepared_cache_rejects_samples_from_an_older_record_schema(
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "f1_replay.importers.replay_session_cache.configure_cache", lambda _path: None
    )
    cache_directory = tmp_path / "cache"
    loader = FastF1ReplaySessionLoader(
        lambda *_args: FakeSession(),
        cache_directory=cache_directory,
    )
    stale = loader.load(plan())
    object.__delattr__(
        stale.sessions[0].drivers[0].samples[0],
        "last_lap_time_seconds",
    )
    assert not ReplaySessionCache.is_compatible(stale)


def test_prepared_cache_rejects_a_loaded_session_with_the_wrong_identity(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(
        "f1_replay.importers.replay_session_cache.configure_cache", lambda _path: None
    )
    loader = FastF1ReplaySessionLoader(
        lambda *_args: FakeSession(), cache_directory=tmp_path / "cache"
    )
    stale = loader.load(plan())
    wrong_schedule = ReplaySession(ReplaySessionType.QUALIFYING, 4)
    wrong_session = replace(
        stale.sessions[0], scheduled_session=wrong_schedule
    )
    object.__setattr__(stale, "sessions", (wrong_session,))

    assert not ReplaySessionCache.is_compatible(stale)


def test_prepared_cache_preserves_fastest_eligibility_and_rejects_old_schema(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(
        "f1_replay.importers.replay_session_cache.configure_cache", lambda _path: None
    )
    raw = FakeSession()
    raw.laps[0].update(Time=1.0, LapTime=1.0, Deleted=True)
    loader = FastF1ReplaySessionLoader(
        lambda *_: raw, cache_directory=tmp_path / "cache"
    )
    loaded = loader.load(plan())
    cached = loader._cache.load(plan())
    lap = cached.sessions[0].drivers[0].lap_completions[0]
    assert not lap.counts_for_fastest
    assert lap.lap_time_seconds == 1.0
    assert cached == loaded
    object.__delattr__(lap, "counts_for_fastest")
    assert not ReplaySessionCache.is_compatible(cached)


def test_loader_keeps_recorded_tyres_through_prepared_cache(
    tmp_path, monkeypatch
) -> None:
    from f1_replay.models.race_timing import TyreCompoundUpdate

    monkeypatch.setattr(
        "f1_replay.importers.replay_session_cache.configure_cache", lambda _path: None
    )
    raw = FakeSession()
    raw.laps[0]["Compound"] = "MEDIUM"
    raw.laps.append(
        {
            "Driver": "VER",
            "LapNumber": 2,
            "LapStartTime": 0.5,
            "PitOutTime": 0.75,
            "Compound": "HARD",
        }
    )
    loader = FastF1ReplaySessionLoader(
        lambda *_: raw, cache_directory=tmp_path / "cache"
    )
    loaded = loader.load(plan())
    expected = (
        TyreCompoundUpdate(0, "MEDIUM", "lap start"),
        TyreCompoundUpdate(0.75, "HARD", "pit exit"),
    )
    assert loaded.sessions[0].drivers[0].tyre_updates == expected
    assert (
        loader._cache.load(plan()).sessions[0].drivers[0].tyre_updates
        == expected
    )
    object.__delattr__(loaded.sessions[0].drivers[0], "tyre_updates")
    assert not ReplaySessionCache.is_compatible(loaded)


def test_prepared_cache_identity_includes_session_schedule(tmp_path) -> None:
    loader = FastF1ReplaySessionLoader(
        lambda *_args: FakeSession(),
        cache_directory=tmp_path / "cache",
    )
    original = plan()
    scheduled = replace(
        original,
        sessions=(
            replace(
                original.sessions[0],
                scheduled_start=datetime(2024, 5, 5, 20, 0, tzinfo=UTC),
            ),
        ),
    )

    assert loader._cache.prepared_path(original) != loader._cache.prepared_path(
        scheduled
    )


def test_throttle_percentage_is_clamped_at_the_import_boundary() -> None:
    normalise = ReplaySessionComposer._optional_percentage

    assert normalise(104.0) == 100.0
    assert normalise(-3.0) == 0.0
    assert normalise(82.5) == 82.5
    assert normalise(None) is None


def test_custom_factory_without_directory_disables_cache(monkeypatch) -> None:
    def unexpected_cache(*_args):
        raise AssertionError("A custom factory must not enable the provider cache")

    monkeypatch.setattr("f1_replay.importers.replay_session_cache.configure_cache", unexpected_cache)
    loader = FastF1ReplaySessionLoader(lambda *_: FakeSession())
    assert loader.load(plan()).sessions[0].sample_count == 2


def test_default_provider_uses_platform_cache_directory(tmp_path, monkeypatch) -> None:
    from f1_replay.importers import replay_session_loader as loader_module

    directory = tmp_path / "platform-cache"
    enabled = []
    monkeypatch.setattr(loader_module, "default_cache_directory", lambda: directory)
    monkeypatch.setattr(fastf1, "get_session", lambda *_: FakeSession())
    monkeypatch.setattr("f1_replay.importers.replay_session_cache.configure_cache", enabled.append)
    FastF1ReplaySessionLoader().load(plan())

    assert enabled == [str(directory)]
    assert list((directory / "prepared").glob("*.pickle"))


def test_refresh_bypasses_prepared_cache(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("f1_replay.importers.replay_session_cache.configure_cache", lambda _: None)
    calls = []

    def factory(*_args):
        calls.append(True)
        return FakeSession()

    loader = FastF1ReplaySessionLoader(factory, cache_directory=tmp_path)
    loader.load(plan())
    refreshed = loader.load(replace(plan(), refresh_requested=True))
    assert calls == [True, True]
    assert refreshed.plan.refresh_requested


def test_unsigned_prepared_cache_is_rebuilt(tmp_path, monkeypatch) -> None:
    import pickle

    monkeypatch.setattr("f1_replay.importers.replay_session_cache.configure_cache", lambda _: None)
    cache = ReplaySessionCache(tmp_path)
    prepared = FastF1ReplaySessionLoader(lambda *_: FakeSession()).load(plan())
    path = cache.prepared_path(plan())
    path.parent.mkdir(parents=True)
    path.write_bytes(pickle.dumps(prepared))
    assert cache.load(plan()) is None

    loaded = FastF1ReplaySessionLoader(
        lambda *_: FakeSession(), cache_directory=tmp_path
    ).load(plan())
    assert loaded == prepared
    assert cache.load(plan()) == loaded
