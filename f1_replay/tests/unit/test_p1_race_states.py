from dataclasses import replace
from datetime import UTC, datetime

import pygame

from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
    TyreCompoundUpdate,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    RaceControlReplayEvent,
    SessionStatusReplayEvent,
    TrackStatusReplayEvent,
)
from f1_replay.models.replay_page import (
    DriverBadgeKind,
    PositionMovementDirection,
    RaceFlagState,
    TimingTowerRowFrame,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay.driver_status_manager import DriverStatusManager
from f1_replay.replay.page_controller import ReplayPageController
from f1_replay.replay.race_flag_presentation import (
    NORMAL_CIRCUIT_BORDER,
    NORMAL_TOWER_BORDER,
    race_flag_presentation,
)
from f1_replay.replay.race_state_timeline import RaceStateSnapshot, RaceStateTimeline
from f1_replay.replay.timing_tower_position_changes import (
    TimingTowerPositionChanges,
)
from f1_replay.timing.driver_lifecycle import DriverLifecycleState
from f1_replay.ui.components.race_replay.timing_tower_driver_badge import (
    TimingTowerBadgeAnimator,
    TimingTowerDriverBadge,
)
from f1_replay.ui.components.race_replay.timing_tower_position_marker import (
    TimingTowerPositionMarker,
)


def _scheduled() -> ReplaySession:
    return ReplaySession(
        ReplaySessionType.RACE, 1, datetime(2026, 8, 30, 14, 0, tzinfo=UTC)
    )


def _driver(code: str = "NOR", number: str = "4") -> DriverReplaySeries:
    return DriverReplaySeries(
        code,
        code,
        "McLaren",
        "FF8700",
        (
            DriverReplaySample(0, 0, 0, lap_number=1, race_position=1),
            DriverReplaySample(10, 10, 0, lap_number=1, race_position=1),
            DriverReplaySample(20, 20, 0, lap_number=2, race_position=1),
            DriverReplaySample(30, 30, 0, lap_number=2, race_position=1),
            DriverReplaySample(40, 40, 0, lap_number=3, race_position=1),
        ),
        grid_position=1,
        driver_number=number,
    )


def _session(**changes) -> LoadedReplaySession:
    values = {
        "scheduled_session": _scheduled(),
        "event_name": "Test Grand Prix",
        "drivers": (_driver(),),
        "duration_seconds": 40,
        "lap_count": 3,
        "available_data": ("position",),
    }
    values.update(changes)
    return LoadedReplaySession(**values)


def _replay(session: LoadedReplaySession) -> LoadedWeekendReplay:
    plan = WeekendReplayPlan(
        2026,
        1,
        session.event_name,
        ReplayScope.RACE_ONLY,
        (session.scheduled_session,),
    )
    return LoadedWeekendReplay(plan, (session,))


def test_race_state_timeline_combines_track_session_and_control_feeds() -> None:
    session = _session(
        track_status_events=(
            TrackStatusReplayEvent(5, "4", "Safety Car"),
            TrackStatusReplayEvent(12, "1", "All clear"),
            TrackStatusReplayEvent(20, "6", "VSC"),
            TrackStatusReplayEvent(25, "7", "VSC ending"),
        ),
        race_control_events=(RaceControlReplayEvent(30, "Flag", "RED FLAG"),),
        session_status_events=(SessionStatusReplayEvent(35, "Started"),),
    )
    timeline = RaceStateTimeline(session)

    assert timeline.at(4).state is RaceFlagState.GREEN
    assert timeline.at(5).state is RaceFlagState.SAFETY_CAR
    assert timeline.at(15).state is RaceFlagState.GREEN
    assert timeline.at(22).state is RaceFlagState.VIRTUAL_SAFETY_CAR
    assert timeline.at(26).state is RaceFlagState.VSC_ENDING
    assert timeline.at(32).state is RaceFlagState.RED_FLAG
    assert timeline.at(36).state is RaceFlagState.GREEN


def test_flag_presentation_flashes_only_borders_then_keeps_circuit_colour() -> None:
    snapshot = RaceStateSnapshot(RaceFlagState.SAFETY_CAR, 10)
    opening = race_flag_presentation(snapshot, 10.1)
    peak = race_flag_presentation(snapshot, 10.75)
    between_pulses = race_flag_presentation(snapshot, 11.5)
    persistent = race_flag_presentation(snapshot, 15)

    assert opening.circuit_border_colour != NORMAL_CIRCUIT_BORDER
    assert opening.tower_border_colour != NORMAL_TOWER_BORDER
    assert peak.circuit_border_colour != opening.circuit_border_colour
    assert between_pulses.circuit_border_colour == NORMAL_CIRCUIT_BORDER
    assert between_pulses.tower_border_colour == NORMAL_TOWER_BORDER
    assert persistent.circuit_border_colour != NORMAL_CIRCUIT_BORDER
    assert persistent.tower_border_colour == NORMAL_TOWER_BORDER
    assert not persistent.show_status_panel


def test_final_lap_flashes_tower_white_without_recolouring_circuit() -> None:
    frame = race_flag_presentation(
        RaceStateSnapshot(RaceFlagState.GREEN, 0),
        30.75,
        final_lap=True,
        final_lap_started_at=30,
    )
    settled = race_flag_presentation(
        RaceStateSnapshot(RaceFlagState.GREEN, 0),
        35,
        final_lap=True,
        final_lap_started_at=30,
    )

    assert frame.tower_border_colour == (255, 255, 255)
    assert frame.circuit_border_colour == NORMAL_CIRCUIT_BORDER
    assert settled.tower_border_colour == NORMAL_TOWER_BORDER


def test_driver_status_manager_handles_investigation_penalty_and_served() -> None:
    driver = _driver()
    session = _session(
        race_control_events=(
            RaceControlReplayEvent(5, "Other", "CAR 4 UNDER INVESTIGATION - TURN 1"),
            RaceControlReplayEvent(10, "Penalty", "10 SECOND PENALTY FOR CAR 4"),
            RaceControlReplayEvent(15, "Penalty", "PENALTY SERVED BY CAR 4"),
        )
    )
    manager = DriverStatusManager(session)

    assert manager.at(driver, DriverLifecycleState.ACTIVE, 4).visible is None
    assert (
        manager.at(driver, DriverLifecycleState.ACTIVE, 6).visible
        is DriverBadgeKind.INVESTIGATION
    )
    assert (
        manager.at(driver, DriverLifecycleState.ACTIVE, 12).visible
        is DriverBadgeKind.PENALTY
    )
    assert manager.at(driver, DriverLifecycleState.ACTIVE, 16).visible is None
    assert (
        manager.at(driver, DriverLifecycleState.PITTING, 16).visible
        is DriverBadgeKind.PIT
    )


def test_status_parser_handles_noted_penalty_expiry_and_finish_priority() -> None:
    driver = _driver()
    session = _session(
        race_control_events=(
            RaceControlReplayEvent(
                5,
                "Other",
                "CAR 4 (NORRIS) - LEAVING THE TRACK - NOTED",
            ),
            RaceControlReplayEvent(10, "Penalty", "5 SECOND PENALTY FOR CAR 4"),
        )
    )
    manager = DriverStatusManager(session)

    assert (
        manager.at(driver, DriverLifecycleState.ACTIVE, 6, fastest_lap=True).visible
        is DriverBadgeKind.INVESTIGATION
    )
    assert (
        manager.at(driver, DriverLifecycleState.ACTIVE, 12, fastest_lap=True).visible
        is DriverBadgeKind.PENALTY
    )
    assert (
        manager.at(driver, DriverLifecycleState.ACTIVE, 19, fastest_lap=True).visible
        is DriverBadgeKind.FASTEST_LAP
    )
    assert (
        manager.at(driver, DriverLifecycleState.FINISHED, 12, fastest_lap=True).visible
        is DriverBadgeKind.FINISHED
    )


def test_driver_badges_retract_before_priority_replacement_extends() -> None:
    animator = TimingTowerBadgeAnimator()

    initial = animator.resolve("NOR", DriverBadgeKind.FASTEST_LAP, 0)
    retracting = animator.resolve("NOR", DriverBadgeKind.PENALTY, 1)
    halfway_in = animator.resolve("NOR", DriverBadgeKind.PENALTY, 1.44)
    settled = animator.resolve("NOR", DriverBadgeKind.PENALTY, 1.7)

    assert initial.badge is DriverBadgeKind.FASTEST_LAP
    assert initial.reveal == 1.0
    assert retracting.badge is DriverBadgeKind.FASTEST_LAP
    assert retracting.reveal == 1.0
    assert halfway_in.badge is DriverBadgeKind.PENALTY
    assert 0 < halfway_in.reveal < 1
    assert settled.badge is DriverBadgeKind.PENALTY
    assert settled.reveal == 1.0


def test_position_change_controller_animates_swaps_but_reset_does_not() -> None:
    changes = TimingTowerPositionChanges(duration_seconds=1)
    changes.reset({"NOR": 1, "VER": 2}, {"NOR", "VER"})

    movement = changes.observe({"NOR": 2, "VER": 1}, {"NOR", "VER"})

    assert movement["NOR"].direction is PositionMovementDirection.DOWN
    assert movement["VER"].direction is PositionMovementDirection.UP
    changes.update(0.5)
    assert changes.active()["NOR"].progress == 0.5
    changes.reset({"NOR": 1, "VER": 2}, {"NOR", "VER"})
    assert changes.active() == {}


def test_controller_exposes_persistent_sc_track_border_and_transient_tower_border() -> (
    None
):
    session = _session(track_status_events=(TrackStatusReplayEvent(5, "4"),))
    controller = ReplayPageController(_replay(session))

    controller.seek_relative(5.1)
    opening = controller.frame()
    controller.seek_relative(4.5)
    persistent = controller.frame()

    assert opening.track.race_flag.state is RaceFlagState.SAFETY_CAR
    assert opening.timing_tower.race_flag.tower_border_colour != NORMAL_TOWER_BORDER
    assert persistent.track.race_flag.circuit_border_colour != NORMAL_CIRCUIT_BORDER
    assert persistent.timing_tower.race_flag.tower_border_colour == NORMAL_TOWER_BORDER


def test_red_flag_keeps_telemetry_moving_to_pits_until_restart() -> None:
    session = _session(
        track_status_events=(
            TrackStatusReplayEvent(10, "5"),
            TrackStatusReplayEvent(30, "1"),
        )
    )
    controller = ReplayPageController(_replay(session))

    controller.seek_relative(12)
    red_marker = controller.frame().track.markers[0]
    controller.seek_relative(10)
    later_red_marker = controller.frame().track.markers[0]
    controller.seek_relative(10)
    restarted_marker = controller.frame().track.markers[0]

    assert red_marker.x_coordinate < later_red_marker.x_coordinate
    assert later_red_marker.x_coordinate < restarted_marker.x_coordinate


def test_red_flag_keeps_p1_clock_running_at_selected_replay_speed() -> None:
    session = _session(
        track_status_events=(
            TrackStatusReplayEvent(10, "5"),
            TrackStatusReplayEvent(30, "1"),
        )
    )
    controller = ReplayPageController(_replay(session))
    controller.seek_relative(12)
    assert controller.frame().timing_tower.rows[0].interval_text == "LEADER"

    controller.set_speed(2)
    controller.play()
    controller.update(1)

    assert controller.state.current_speed == 2
    assert controller.state.current_timestamp == 14
    assert controller.frame().timing_tower.rows[0].interval_text == "LEADER"


def test_red_flag_keeps_recorded_gaps_live_without_reordering_classification() -> None:
    leader = replace(
        _driver(),
        timing_updates=(DriverTimingUpdate(10, 1), DriverTimingUpdate(20, 1)),
    )
    trailer = replace(
        _driver("LAW", "30"),
        grid_position=2,
        samples=tuple(replace(sample, race_position=2) for sample in _driver().samples),
        timing_updates=(
            DriverTimingUpdate(10, 2, "+2.000", "+2.000", leader_number="4"),
            DriverTimingUpdate(20, 2, "+5.000", "+5.000", leader_number="4"),
        ),
    )
    session = _session(
        drivers=(leader, trailer),
        track_status_events=(
            TrackStatusReplayEvent(10, "5"),
            TrackStatusReplayEvent(30, "1"),
        ),
    )
    controller = ReplayPageController(_replay(session))

    controller.seek_relative(12)
    first = controller.frame().timing_tower.rows
    controller.seek_relative(10)
    second = controller.frame().timing_tower.rows

    assert [row.driver_code for row in first] == ["NOR", "LAW"]
    assert [row.driver_code for row in second] == ["NOR", "LAW"]
    assert first[1].interval_text == "+2.000"
    assert second[1].interval_text == "+5.000"


def test_red_flag_driver_disappears_from_circuit_at_recorded_pit_entry() -> None:
    driver = replace(_driver(), pit_visits=(PitVisit(1, 15, 28),))
    session = _session(
        drivers=(driver,),
        track_status_events=(
            TrackStatusReplayEvent(10, "5"),
            TrackStatusReplayEvent(30, "1"),
        ),
    )
    controller = ReplayPageController(_replay(session))

    controller.seek_relative(14)
    assert {marker.driver_code for marker in controller.frame().track.markers} == {
        "NOR"
    }
    controller.seek_relative(2)
    frame = controller.frame()

    assert frame.track.markers == ()
    assert {driver.driver_code for driver in frame.track.pit_lane_drivers} == {"NOR"}
    assert frame.timing_tower.rows[0].driver_badge is DriverBadgeKind.PIT


def test_retired_driver_leaves_pit_panel_and_loses_tyre_compound() -> None:
    driver = replace(
        _driver(),
        pit_visits=(PitVisit(1, 10, None),),
        status_events=(DriverStatusEvent(20, "retired"),),
        tyre_updates=(TyreCompoundUpdate(0, "SOFT"),),
    )
    controller = ReplayPageController(_replay(_session(drivers=(driver,))))

    controller.seek_relative(15)
    assert {item.driver_code for item in controller.frame().track.pit_lane_drivers} == {
        "NOR"
    }
    controller.seek_relative(10)
    frame = controller.frame()

    assert frame.track.pit_lane_drivers == ()
    assert frame.track.markers == ()
    assert frame.timing_tower.rows[0].status_text == "OUT"
    assert frame.timing_tower.rows[0].tyre_text == ""


def test_supplied_badge_and_position_assets_render_through_dedicated_files() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((100, 50), pygame.SRCALPHA)
    badge = TimingTowerDriverBadge()
    marker = TimingTowerPositionMarker()
    row = TimingTowerRowFrame(
        2,
        "NOR",
        "McLaren",
        (255, 128, 0),
        movement_direction=PositionMovementDirection.UP,
        movement_progress=0.5,
        previous_position=3,
    )

    badge.draw(surface, pygame.Rect(0, 0, 40, 40), DriverBadgeKind.PIT)
    marker.draw(surface, row, (70, 20), pygame.Rect(50, 0, 40, 40), 1)

    assert pygame.mask.from_surface(surface).count() > 0
    assert badge._sources[DriverBadgeKind.PIT] is not None
    assert any(path.name == "moved_up.png" for path in marker._sources)
    pygame.quit()


def test_final_lap_and_chequered_are_derived_from_leader_crossings() -> None:
    leader = _driver()
    leader = replace(
        leader,
        lap_completions=(
            LapCompletion(2, 20, 1, 20),
            LapCompletion(3, 40, 1, 20),
        ),
    )
    session = _session(drivers=(leader,))
    controller = ReplayPageController(_replay(session))

    controller.seek_relative(20.1)
    assert controller.frame().timing_tower.race_flag.final_lap
    controller.seek_relative(19.9)
    assert controller.frame().timing_tower.race_flag.state is RaceFlagState.CHEQUERED
