from types import SimpleNamespace

from f1_replay.models.driver_view import (
    DriverContextKind,
    PitTimingClass,
    SectorTimingClass,
)
from f1_replay.models.race_timing import (
    DriverStatusEvent,
    LapCompletion,
    PitTimer,
    PitVisit,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    SessionStatusReplayEvent,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay import driver_view_adapter as driver_view_adapter_module
from f1_replay.replay.driver_view_adapter import (
    _driver_context,
    _extrema_preserving_samples,
    _normalise_throttle,
    _pit_timing_result,
    build_driver_view_frame,
)
from f1_replay.replay.page_controller import ReplayPageController
from f1_replay.timing.driver_lifecycle import DriverLifecycleState


def test_adapter_uses_real_telemetry_without_inventing_brake_percentage() -> None:
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    driver = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (
            DriverReplaySample(
                0.0,
                0.0,
                0.0,
                speed_kmh=280.0,
                rpm=11000,
                gear=7,
                throttle_percent=82.0,
                brake_applied=True,
                drs=12,
                lap_number=1,
                race_position=1,
            ),
        ),
        grid_position=1,
        driver_number="1",
    )
    rival = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8000",
        (
            DriverReplaySample(
                0.0,
                1.0,
                1.0,
                race_position=2,
            ),
        ),
        grid_position=2,
        driver_number="4",
    )
    session = LoadedReplaySession(
        scheduled,
        "Miami Grand Prix",
        (driver, rival),
        10.0,
        57,
        ("position", "telemetry"),
        circuit_name="Miami",
        country_name="United States",
        weather_samples=(WeatherReplaySample(0.0, 27.0, 44.0, 60.0, 12.0),),
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))

    frame = build_driver_view_frame(controller)

    assert frame.identity.code == "VER"
    assert frame.identity.number == "1"
    assert frame.identity.car_image is None
    assert frame.telemetry.speed_kmh == 280.0
    assert frame.telemetry.brake_percent is None
    assert frame.telemetry.brake_active is True
    assert frame.telemetry.drs_open is True
    assert frame.session.air_temperature_c == 27.0
    assert frame.session.rival.code == "NOR"
    assert frame.session.rival.number == "4"
    assert frame.session.rival.team_name == "McLaren"
    assert frame.trend[0].gear == 7
    assert frame.trend[0].lap_number == 1


def test_throttle_is_normalised_for_live_telemetry_and_graph_history() -> None:
    assert _normalise_throttle(104.0) == 100.0
    assert _normalise_throttle(-4.0) == 0.0
    assert _normalise_throttle(None) is None


def test_graph_endpoint_matches_interpolated_live_gauges() -> None:
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    driver = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (
            DriverReplaySample(
                0.0,
                speed_kmh=100.0,
                throttle_percent=20.0,
                lap_number=1,
                race_position=1,
            ),
            DriverReplaySample(
                10.0,
                speed_kmh=200.0,
                throttle_percent=80.0,
                lap_number=1,
                race_position=1,
            ),
        ),
        grid_position=1,
    )
    session = LoadedReplaySession(
        scheduled,
        "Miami Grand Prix",
        (driver,),
        10.0,
        57,
        ("position", "telemetry"),
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))
    controller.state.current_timestamp = 5.0

    frame = build_driver_view_frame(controller)

    assert frame.telemetry.speed_kmh == 150.0
    assert frame.telemetry.throttle_percent == 50.0
    assert frame.trend[-1].timestamp == 5.0
    assert frame.trend[-1].speed_kmh == frame.telemetry.speed_kmh
    assert frame.trend[-1].throttle_percent == frame.telemetry.throttle_percent


def test_pit_timing_colours_compare_only_completed_visits_at_replay_time() -> None:
    def result(current_duration, rival_duration, previous_duration=10.0):
        selected = DriverReplaySeries(
            "VER",
            "Max Verstappen",
            "Red Bull Racing",
            "3671C6",
            (DriverReplaySample(0.0),),
            pit_visits=(
                PitVisit(1, 10.0, 10.0 + previous_duration),
                PitVisit(2, 40.0, 40.0 + current_duration),
            ),
        )
        rival = DriverReplaySeries(
            "NOR",
            "Lando Norris",
            "McLaren",
            "FF8000",
            (DriverReplaySample(0.0),),
            pit_visits=(PitVisit(1, 25.0, 25.0 + rival_duration),),
        )
        return _pit_timing_result((selected, rival), selected, 2, 60.0)

    assert result(7.0, 8.0) == (
        PitTimingClass.SESSION_BEST,
        "SESSION BEST",
    )
    assert result(9.0, 8.0) == (
        PitTimingClass.PERSONAL_BEST,
        "PERSONAL BEST",
    )
    assert result(10.0, 8.0) == (
        PitTimingClass.MATCHED_BEST,
        "MATCHED BEST",
    )
    assert result(11.0, 8.0) == (PitTimingClass.SLOWER, "SLOWER")


def test_driver_context_distinguishes_pit_in_pit_out_and_retirement() -> None:
    driver = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (DriverReplaySample(0.0),),
        pit_visits=(PitVisit(1, 10.0, 20.0),),
    )
    controller = SimpleNamespace(session=SimpleNamespace(drivers=(driver,)))

    pit_in = _driver_context(
        controller,
        driver,
        PitTimer("IN PIT", 4.2, 1, 10.0),
        DriverLifecycleState.PITTING,
        3,
        14.2,
    )
    pit_out = _driver_context(
        controller,
        driver,
        PitTimer("OUT PIT", 0.2, 1, 10.0, 20.0, 10.0),
        DriverLifecycleState.ACTIVE,
        3,
        20.2,
    )
    retired = _driver_context(
        controller,
        driver,
        PitTimer(),
        DriverLifecycleState.RETIRED,
        8,
        30.0,
    )

    assert pit_in.kind is DriverContextKind.PIT_IN
    assert pit_in.timer_seconds == 4.2
    assert pit_out.kind is DriverContextKind.PIT_OUT
    assert pit_out.timer_seconds == 10.0
    assert pit_out.timing_class is PitTimingClass.SESSION_BEST
    assert retired.kind is DriverContextKind.STATUS
    assert (retired.primary_status, retired.secondary_status) == ("OUT", "RETIRED")
    assert retired.last_position == 8


def test_adapter_drives_pit_and_out_cards_from_the_shared_replay_clock() -> None:
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    driver = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (
            DriverReplaySample(0.0, 0.0, 0.0, race_position=1),
            DriverReplaySample(100.0, 1.0, 1.0, race_position=1),
        ),
        grid_position=1,
        pit_visits=(PitVisit(1, 10.0, 20.0),),
        status_events=(DriverStatusEvent(30.0, "retired"),),
    )
    session = LoadedReplaySession(
        scheduled,
        "Miami Grand Prix",
        (driver,),
        100.0,
        57,
        ("position", "telemetry"),
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))

    controller.seek_relative(15.0)
    pit_frame = build_driver_view_frame(controller)
    pit_in = pit_frame.session.driver_context
    controller.seek_relative(5.2)
    pit_out = build_driver_view_frame(controller).session.driver_context
    controller.seek_relative(10.8)
    retired = build_driver_view_frame(controller).session.driver_context

    assert pit_in.kind is DriverContextKind.PIT_IN
    assert pit_in.timer_seconds == 5.0
    assert all(
        sector.progress == 0 and not sector.completed
        for sector in pit_frame.session.sector_timing.sectors
    )
    assert all(
        sector.progress == 0
        for sector in controller.frame().timing_tower.rows[0].sector_timing.sectors
    )
    assert pit_out.kind is DriverContextKind.PIT_OUT
    assert pit_out.timer_seconds == 10.0
    assert retired.kind is DriverContextKind.STATUS
    assert retired.primary_status == "OUT"


def test_race_history_downsampling_preserves_telemetry_extrema() -> None:
    samples = tuple(
        DriverReplaySample(
            float(index),
            speed_kmh=350.0 if index == 1_537 else 180.0,
            throttle_percent=0.0 if index == 2_041 else 100.0,
            brake_applied=2_000 <= index <= 2_050,
        )
        for index in range(3_000)
    )

    reduced = _extrema_preserving_samples(samples, 300)

    assert max(sample.speed_kmh or 0.0 for sample in reduced) == 350.0
    assert min(sample.throttle_percent or 0.0 for sample in reduced) == 0.0
    assert any(sample.brake_applied for sample in reduced)


def test_driver_view_prepares_graph_history_only_once(monkeypatch) -> None:
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    driver = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        tuple(
            DriverReplaySample(
                float(index), speed_kmh=float(index), race_position=1
            )
            for index in range(3_000)
        ),
    )
    session = LoadedReplaySession(
        scheduled, "Test Grand Prix", (driver,), 3_000.0, 50, ("position",)
    )
    replay = LoadedWeekendReplay(
        WeekendReplayPlan(
            2024, 1, "Test Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
        ),
        (session,),
    )
    controller = ReplayPageController(replay)
    original = driver_view_adapter_module._extrema_preserving_samples
    calls = []

    def counted(samples, maximum_points):
        calls.append(True)
        return original(samples, maximum_points)

    monkeypatch.setattr(
        driver_view_adapter_module, "_extrema_preserving_samples", counted
    )

    build_driver_view_frame(controller)
    build_driver_view_frame(controller)

    assert calls == [True]


def test_adapter_compares_selected_driver_with_current_p1() -> None:
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    leader = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (DriverReplaySample(0.0, speed_kmh=290.0, race_position=1),),
        grid_position=1,
    )
    selected = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8000",
        (DriverReplaySample(0.0, speed_kmh=285.0, race_position=2),),
        grid_position=2,
    )
    session = LoadedReplaySession(
        scheduled,
        "Miami Grand Prix",
        (leader, selected),
        10.0,
        57,
        ("position", "telemetry"),
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))
    controller.select_driver("NOR")

    frame = build_driver_view_frame(controller)

    assert frame.comparison_identity is not None
    assert frame.comparison_identity.code == "VER"
    assert frame.comparison_identity.position == 1
    assert frame.comparison_trend[0].speed_kmh == 290.0


def test_adapter_hides_comparison_when_selected_driver_is_p1() -> None:
    scheduled = ReplaySession(ReplaySessionType.RACE, 1)
    leader = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (DriverReplaySample(0.0, speed_kmh=290.0, race_position=1),),
        grid_position=1,
    )
    session = LoadedReplaySession(
        scheduled, "Miami Grand Prix", (leader,), 10.0, 57, ("position", "telemetry")
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))

    frame = build_driver_view_frame(controller)

    assert frame.comparison_identity is None
    assert frame.comparison_trend == ()


def test_qualifying_uses_best_lap_order_and_live_recorded_sectors() -> None:
    scheduled = ReplaySession(ReplaySessionType.QUALIFYING, 1)
    leader = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (DriverReplaySample(0.0, speed_kmh=280.0, lap_number=1),),
        lap_completions=(
            LapCompletion(
                1,
                40.0,
                lap_time_seconds=69.0,
                sector_1_seconds=21.0,
                sector_2_seconds=28.0,
                sector_3_seconds=20.0,
                sector_1_timestamp=13.0,
                sector_2_timestamp=30.0,
                sector_3_timestamp=40.0,
            ),
        ),
    )
    selected = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8000",
        (DriverReplaySample(0.0, speed_kmh=278.0, lap_number=1),),
        lap_completions=(
            LapCompletion(
                1,
                45.0,
                lap_time_seconds=70.0,
                sector_1_seconds=22.0,
                sector_2_seconds=28.0,
                sector_3_seconds=20.0,
                sector_1_timestamp=18.0,
                sector_2_timestamp=35.0,
                sector_3_timestamp=45.0,
            ),
            LapCompletion(
                2,
                80.0,
                lap_time_seconds=69.2,
                sector_1_seconds=21.5,
                sector_2_seconds=27.8,
                sector_3_seconds=19.9,
                sector_1_timestamp=55.0,
                sector_2_timestamp=68.0,
                sector_3_timestamp=80.0,
            ),
        ),
    )
    session = LoadedReplaySession(
        scheduled,
        "Miami Grand Prix",
        (selected, leader),
        100.0,
        None,
        ("position", "telemetry"),
        session_status_events=(
            SessionStatusReplayEvent(0.0, "Started"),
            SessionStatusReplayEvent(20.0, "Finished"),
            SessionStatusReplayEvent(30.0, "Started"),
            SessionStatusReplayEvent(70.0, "Finished"),
            SessionStatusReplayEvent(80.0, "Started"),
            SessionStatusReplayEvent(100.0, "Finished"),
        ),
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.QUALIFYING_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))
    controller.lock_driver_selection("NOR")
    controller.seek_relative(56.0)

    page = controller.frame()
    frame = build_driver_view_frame(controller)

    assert page.timing_tower.session_mode == "qualifying"
    assert page.timing_tower.qualifying_part == "Q2"
    assert page.timing_tower.qualifying_time_remaining_seconds == 14.0
    assert page.selected_driver.qualifying_phase == "Q2"
    assert page.selected_driver.qualifying_time_remaining_seconds == 14.0
    assert page.selected_driver.qualifying_gap_to_p1_seconds == 1.0
    assert [row.driver_code for row in page.timing_tower.rows] == ["VER", "NOR"]
    assert page.timing_tower.rows[1].sector_statuses == (
        "GREEN",
        "NOT_SET",
        "NOT_SET",
    )
    assert frame.session.qualifying.enabled
    assert frame.session.qualifying.position == 2
    assert not frame.session.qualifying.traffic_relevant
    assert frame.session.qualifying.sectors[0].time_seconds == 21.5
    assert frame.session.qualifying.sectors[0].delta_seconds == -0.5
    assert (
        frame.session.qualifying.sectors[0].timing_class
        is SectorTimingClass.PERSONAL_BEST
    )
    assert frame.session.qualifying.sectors[1].current
    assert len(frame.session.qualifying.periods) == 3
    assert page.controls.timeline_sections == frame.session.qualifying.periods


def test_sprint_keeps_race_driver_view_and_tower_presentation() -> None:
    scheduled = ReplaySession(ReplaySessionType.SPRINT, 1)
    driver = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8000",
        (DriverReplaySample(0.0, lap_number=1, race_position=1),),
    )
    session = LoadedReplaySession(
        scheduled, "Miami Grand Prix", (driver,), 10.0, 19, ("position",)
    )
    plan = WeekendReplayPlan(
        2024, 6, "Miami Grand Prix", ReplayScope.SPRINT_ONLY, (scheduled,)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, (session,)))

    def unexpected_sector_calculation(*_args, **_kwargs):
        raise AssertionError("Sprint Driver View must not calculate sectors")

    controller._sector_timing.frame = unexpected_sector_calculation
    controller._qualifying_sector_statuses = unexpected_sector_calculation

    page = controller.frame()
    frame = build_driver_view_frame(controller)

    assert page.timing_tower.session_mode == "sprint"
    assert not frame.session.qualifying.enabled
    assert all(
        sector.progress == 0 and not sector.completed
        for sector in frame.session.sector_timing.sectors
    )
