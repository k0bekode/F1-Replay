"""P1/mandatory regression tests: clocks, starts, status, pits and timings."""

import math
from dataclasses import replace

import pytest

from f1_replay.importers.race_timing import (
    lap_records,
    prepare_driver_timing,
    split_timing,
    tyre_records,
)
from f1_replay.importers.replay_session_composer import ReplaySessionComposer
from f1_replay.importers.replay_session_loader import FastF1ReplaySessionLoader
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
)
from f1_replay.models.replay_page import DriverBadgeKind
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay.page_controller import ReplayPageController
from f1_replay.replay.start_positions import initialise_grid
from f1_replay.timing.driver_lifecycle import (
    DriverLifecycleState,
    determine_driver_lifecycle,
    fastest_lap_events,
    pit_timer_at,
)
from f1_replay.timing.race_timing import RaceTimingIndex, format_gap, format_race_time
from f1_replay.track.circuit_geometry import build_circuit_geometry


def driver(code="AAA", pos=1, **changes):
    result = DriverReplaySeries(
        code,
        code,
        "Test Team",
        "FF0000",
        tuple(
            DriverReplaySample(
                float(t),
                float(t),
                0.0,
                speed_kmh=200.0,
                lap_number=1,
                race_position=pos,
            )
            for t in range(301)
        ),
        grid_position=pos,
        driver_number=str(pos),
    )
    return replace(result, **changes)


def controller(drivers, geometry=None, duration=300):
    schedule = ReplaySession(ReplaySessionType.RACE, 1)
    plan = WeekendReplayPlan(2024, 1, "Test race", ReplayScope.RACE_ONLY, (schedule,))
    session = LoadedReplaySession(
        schedule,
        "Test race",
        tuple(drivers),
        duration,
        4,
        ("position",),
        circuit_geometry=geometry,
    )
    return ReplayPageController(LoadedWeekendReplay(plan, (session,)))


def geometry():
    return build_circuit_geometry(
        tuple(
            (
                1000 * math.cos(i * 2 * math.pi / 100),
                1000 * math.sin(i * 2 * math.pi / 100),
            )
            for i in range(101)
        ),
        track_width=100,
    )


def test_recorded_tyres_change_at_exit_not_start_of_pit_out_lap():
    rows = [
        {"LapNumber": 1, "LapStartTime": 100, "Compound": "medium"},
        {"LapNumber": 2, "LapStartTime": 160, "Compound": "MEDIUM"},
        {"LapNumber": 3, "LapStartTime": 220, "PitOutTime": 235, "Compound": "HARD"},
        {"LapNumber": 4, "LapStartTime": 290, "Compound": "HARD"},
    ]
    tyres = tyre_records(list(reversed(rows)), 100)
    assert tyres == (
        TyreCompoundUpdate(0, "MEDIUM", "lap start"),
        TyreCompoundUpdate(135, "HARD", "pit exit"),
    )
    c = controller((driver(tyre_updates=tyres),))
    for timestamp, expected in [
        (0, "MEDIUM"),
        (134.999, "MEDIUM"),
        (135, "HARD"),
        (200, "HARD"),
        (90, "MEDIUM"),
        (135, "HARD"),
    ]:
        c.seek_relative(timestamp - c.state.current_timestamp)
        assert c.frame().timing_tower.rows[0].tyre_text == expected
        assert c.frame().selected_driver.tyre_compound == expected
    c.reset()
    assert c.frame().timing_tower.rows[0].tyre_text == "MEDIUM"
    assert c.frame().selected_driver.tyre_compound == "MEDIUM"


@pytest.mark.parametrize(
    "compound", [None, "UNKNOWN", "", float("nan"), "C3", "TEST_UNKNOWN"]
)
def test_unknown_compound_clears_old_tyre_instead_of_guessing(compound):
    tyres = tyre_records(
        [
            {"LapNumber": 1, "LapStartTime": 0, "Compound": "SOFT"},
            {
                "LapNumber": 2,
                "LapStartTime": 60,
                "PitOutTime": 65,
                "Compound": compound,
            },
        ],
        0,
    )
    c = controller((driver(tyre_updates=tyres),))
    c.seek_relative(65)
    assert c.frame().timing_tower.rows[0].tyre_text == ""


def test_wet_compounds_pit_start_and_missing_or_generated_laps():
    rows = [
        {"LapNumber": 1, "LapStartTime": 100, "PitOutTime": 110, "Compound": "WET"},
        {
            "LapNumber": 2,
            "LapStartTime": 180,
            "PitOutTime": 191,
            "Compound": "INTERMEDIATE",
        },
        {
            "LapNumber": 3,
            "LapStartTime": 260,
            "Compound": "HARD",
            "FastF1Generated": True,
        },
        {"LapNumber": 4, "LapStartTime": float("nan"), "Compound": "HARD"},
    ]
    fields = prepare_driver_timing(
        [], rows, 100, duration=300, result={"grid_position": 0}, race_finished_at=None
    )
    assert fields["tyre_updates"] == (
        TyreCompoundUpdate(0, "WET", "lap start"),
        TyreCompoundUpdate(91, "INTERMEDIATE", "pit exit"),
    )
    fields = prepare_driver_timing(
        [],
        rows,
        100,
        duration=300,
        result={"status": "Did not start"},
        race_finished_at=None,
    )
    assert fields["tyre_updates"] == ()
    assert tyre_records([], 100) == ()


def test_missing_opening_laps_do_not_backfill_future_compound():
    tyres = tyre_records([{"LapNumber": 4, "LapStartTime": 100, "Compound": "SOFT"}], 0)
    c = controller((driver(tyre_updates=tyres),))
    assert c.frame().timing_tower.rows[0].tyre_text == ""
    c.seek_relative(100)
    assert c.frame().timing_tower.rows[0].tyre_text == "SOFT"


@pytest.mark.parametrize(
    "timestamp,compound", [(-1, "SOFT"), (float("nan"), "HARD"), (0, "C4")]
)
def test_invalid_tyre_record_rejected(timestamp, compound):
    with pytest.raises(ValueError):
        TyreCompoundUpdate(timestamp, compound)


def test_fastest_status_only_triggers_on_strict_new_race_record():
    drivers = (
        driver(
            "AAA",
            lap_completions=(LapCompletion(1, 60, 1, 60), LapCompletion(2, 125, 1, 65)),
        ),
        driver(
            "BBB",
            2,
            lap_completions=(
                LapCompletion(1, 65, 2, 65),
                LapCompletion(2, 124, 1, 59),
                LapCompletion(3, 183, 1, 59),
            ),
        ),
        driver(
            "CCC",
            3,
            lap_completions=(
                LapCompletion(1, 50, 3, float("nan")),
                LapCompletion(2, 100, 3, -1),
            ),
        ),
    )
    assert [(e.timestamp, e.driver_code) for e in fastest_lap_events(drivers)] == [
        (60, "AAA"),
        (124, "BBB"),
    ]
    assert fastest_lap_events((driver(),)) == ()


@pytest.mark.parametrize("speed", [0.5, 1, 2, 4])
def test_fastest_flash_is_brief_readable_at_each_speed_and_expires_while_paused(speed):
    c = controller(
        (
            driver(
                lap_completions=(
                    LapCompletion(1, 60, 1, 60),
                    LapCompletion(2, 125, 1, 65),
                )
            ),
        )
    )
    c.seek_relative(60 - speed)
    assert not c.frame().timing_tower.rows[0].fastest_lap_time_text
    c.set_speed(speed)
    c.play()
    c.update(1)
    row = c.frame().timing_tower.rows[0]
    assert "FASTEST LAP" in row.outside_statuses
    assert row.fastest_lap_time_text == "01:00.000"
    c.update(0.5)
    assert c.frame().timing_tower.rows[0].fastest_lap_time_text
    c.pause()
    c.update(1.001)
    row = c.frame().timing_tower.rows[0]
    assert "FASTEST LAP" in row.outside_statuses
    assert row.driver_badge is DriverBadgeKind.FASTEST_LAP
    assert row.fastest_lap_time_text == ""
    c.seek_relative(125 - c.state.current_timestamp)
    assert not c.frame().timing_tower.rows[0].fastest_lap_time_text


def test_fastest_uses_counted_lap_duration_not_deleted_lap_or_crossing_time():
    rows = [
        {"LapNumber": 1, "Time": 190, "LapTime": 90, "IsPersonalBest": True},
        {
            "LapNumber": 2,
            "Time": 260,
            "LapTime": 70,
            "Deleted": True,
            "IsPersonalBest": True,
        },
        {"LapNumber": 3, "Time": 335, "LapTime": 75, "IsPersonalBest": False},
        {"LapNumber": 4, "Time": 420, "LapTime": 85, "IsPersonalBest": True},
        {"LapNumber": 5, "Time": 505, "LapTime": 85, "IsPersonalBest": True},
    ]
    completions = lap_records(rows, 100)
    assert len(completions) == 5
    assert completions[1].lap_time_seconds == 70
    assert not completions[1].counts_for_fastest
    assert not completions[1].counts_for_sector_records
    assert not completions[2].counts_for_fastest
    events = fastest_lap_events((driver(lap_completions=completions),))
    assert [(e.timestamp, e.lap_time_seconds) for e in events] == [(90, 90), (320, 85)]


def test_lap_records_preserve_recorded_sector_times() -> None:
    completion = lap_records(
        [
            {
                "LapNumber": 1,
                "Time": 170,
                "LapTime": 70,
                "Sector1Time": 21.5,
                "Sector2Time": "0:00:28.250",
                "Sector3Time": 20.25,
                "Sector1SessionTime": 121.5,
                "Sector2SessionTime": 149.75,
                "Sector3SessionTime": 170.0,
                "IsPersonalBest": False,
            }
        ],
        100,
    )[0]

    assert completion.sector_1_seconds == 21.5
    assert completion.sector_2_seconds == 28.25
    assert completion.sector_3_seconds == 20.25
    assert completion.sector_1_timestamp == 21.5
    assert completion.sector_2_timestamp == 49.75
    assert completion.sector_3_timestamp == 70.0
    assert not completion.counts_for_fastest
    assert completion.counts_for_sector_records


def test_fastest_flash_seek_reset_replay_and_switching_modes():
    c = controller((driver(lap_completions=(LapCompletion(1, 60, 1, 60),)),))
    c.seek_relative(60)
    assert c.frame().timing_tower.rows[0].fastest_lap_time_text
    c.toggle_timing_mode()
    c.toggle_timing_mode()
    c.update(1.5)
    row = c.frame().timing_tower.rows[0]
    assert row.fastest_lap_time_text == ""
    assert row.interval_text == "00:01:00"
    c.seek_relative(80)
    assert not c.frame().timing_tower.rows[0].fastest_lap_time_text


def test_fastest_lap_badge_persists_and_moves_only_when_record_is_beaten():
    a = driver(
        lap_completions=(
            LapCompletion(1, 60, 1, 60),
            LapCompletion(2, 130, 1, 70),
        )
    )
    b = driver(
        "BBB",
        2,
        lap_completions=(
            LapCompletion(1, 65, 2, 65),
            LapCompletion(2, 120, 2, 55),
        ),
    )
    c = controller((a, b))

    c.seek_relative(70)
    first = {row.driver_code: row.driver_badge for row in c.frame().timing_tower.rows}
    c.seek_relative(51)
    second = {row.driver_code: row.driver_badge for row in c.frame().timing_tower.rows}

    assert first == {"AAA": DriverBadgeKind.FASTEST_LAP, "BBB": None}
    assert second == {"AAA": None, "BBB": DriverBadgeKind.FASTEST_LAP}
    c.reset()
    c.seek_relative(59)
    c.play()
    c.update(1)
    assert c.frame().timing_tower.rows[0].fastest_lap_time_text
    c.reset()
    assert not c.frame().timing_tower.rows[0].fastest_lap_time_text


@pytest.mark.parametrize(
    "timestamp,label,elapsed",
    [
        (9.999, "", None),
        (10, "IN PIT", 0),
        (20, "IN PIT", 10),
        (30, "OUT PIT", 0),
        (34.999, "OUT PIT", 4.999),
        (35, "", 5),
    ],
)
def test_pit_boundaries(timestamp, label, elapsed):
    d = driver(pit_visits=(PitVisit(1, 10, 30),))
    timer = pit_timer_at(d, timestamp)
    assert timer.label == label
    assert (
        timer.elapsed_seconds == pytest.approx(elapsed)
        if elapsed is not None
        else timer.elapsed_seconds is None
    )
    if timestamp < 30:
        assert timer.exit_timestamp is None
        assert timer.duration_seconds is None
    else:
        assert timer.duration_seconds == 20


def test_multiple_visits_rewind_and_playback_clock():
    d = driver(pit_visits=(PitVisit(1, 10, 30), PitVisit(2, 100, 120)))
    c = controller([d])
    c.seek_relative(12)
    assert c.pit_timer_for_driver("AAA").elapsed_seconds == 2
    c.update(10)  # paused
    assert c.pit_timer_for_driver("AAA").elapsed_seconds == 2
    c.set_speed(4)
    c.play()
    c.update(2)
    assert c.pit_timer_for_driver("AAA").elapsed_seconds == 10
    c.seek_relative(85)
    assert c.pit_timer_for_driver("AAA").visit_id == 2
    c.seek_relative(-85)
    assert c.pit_timer_for_driver("AAA").visit_id == 1
    c.reset()
    assert c.pit_timer_for_driver("AAA").label == ""


def test_unclosed_pit_visit_is_unknown_after_evidence_ends():
    d = driver(pit_visits=(PitVisit(1, None, active_from=10, observed_until=40),))
    assert pit_timer_at(d, 20).label == "IN PIT"
    assert pit_timer_at(d, 20).elapsed_seconds is None
    assert pit_timer_at(d, 40).label == ""


def test_retirement_overrides_pit_and_freezes_marker_without_future_leak():
    d = driver(
        pit_visits=(PitVisit(1, 10, None),),
        status_events=(DriverStatusEvent(20, "retired"),),
    )
    c = controller([d])
    c.seek_relative(15)
    assert c.frame().timing_tower.rows[0].status_text == ""
    assert c.frame().timing_tower.rows[0].pit_timer_text == ""
    assert c.pit_timer_for_driver(d.driver_code).label == "IN PIT"
    assert c.pit_timer_for_driver(d.driver_code).elapsed_seconds == 5
    c.seek_relative(30)
    frame = c.frame()
    assert frame.track.markers == ()
    assert frame.timing_tower.rows[0].status_text == "OUT"
    assert not frame.timing_tower.rows[0].pit_timer_text
    c.seek_relative(-30)
    assert c.frame().timing_tower.rows[0].status_text == ""
    assert c.pit_timer_for_driver(d.driver_code).label == "IN PIT"


@pytest.mark.parametrize(
    "timestamp,label",
    [(10, "IN PIT"), (15, "IN PIT"), (30, "OUT PIT"), (34, "OUT PIT"), (35, "")],
)
def test_pit_timers_are_available_without_tower_or_summary_display(timestamp, label):
    a = driver()
    b = driver(
        "BBB",
        2,
        pit_visits=(PitVisit(1, 10, 30),),
        timing_updates=(
            DriverTimingUpdate(
                0, 2, "+2.500", "+2.500", leader_number="1", ahead_number="1"
            ),
        ),
    )
    c = controller((a, b))
    c.select_driver("BBB")
    c.seek_relative(timestamp)
    for _ in range(2):
        row = next(r for r in c.frame().timing_tower.rows if r.driver_code == "BBB")
        assert row.interval_text == "+2.500"
        assert not row.pit_timer_text
        assert row.status_text != "IN PIT"
        assert "P" not in row.outside_statuses
        assert not c.frame().selected_driver.pit_timer_text
        assert c.pit_timer_for_driver("BBB").label == label
        pit_codes = {driver.driver_code for driver in c.frame().track.pit_lane_drivers}
        marker_codes = {marker.driver_code for marker in c.frame().track.markers}
        if label == "IN PIT":
            assert pit_codes == {"BBB"}
            assert "BBB" not in marker_codes
        else:
            assert pit_codes == set()
            assert "BBB" in marker_codes
        c.toggle_timing_mode()
    assert b.pit_visits[0].duration_seconds == 20


def test_slow_car_is_not_a_pit_stop_and_missing_telemetry_is_not_retirement():
    d = driver(samples=(DriverReplaySample(0, 0, 0, speed_kmh=0, race_position=2),))
    assert (
        determine_driver_lifecycle(d, d.samples[0], 1, 300)
        is DriverLifecycleState.ACTIVE
    )
    assert (
        determine_driver_lifecycle(d, d.samples[0], 20, 300)
        is DriverLifecycleState.UNKNOWN
    )
    assert (
        determine_driver_lifecycle(replace(d, samples=()), None, 20, 300)
        is DriverLifecycleState.UNKNOWN
    )


def test_stopped_car_can_resume_without_retirement():
    d = driver(
        status_events=(
            DriverStatusEvent(20, "stopped"),
            DriverStatusEvent(30, "racing"),
        )
    )
    assert (
        determine_driver_lifecycle(d, d.samples[20], 25, 300)
        is DriverLifecycleState.STOPPED
    )
    assert (
        determine_driver_lifecycle(d, d.samples[30], 30, 300)
        is DriverLifecycleState.ACTIVE
    )


def test_stopped_car_freezes_on_map_and_uses_tower_only_status():
    d = driver(status_events=(DriverStatusEvent(20, "stopped"),))
    c = controller([d])

    c.seek_relative(40)
    frame = c.frame()

    assert frame.track.markers[0].x_coordinate == 20
    assert frame.timing_tower.rows[0].status_text == "STOPPED"
    assert frame.selected_driver.status_text == ""


def test_internal_telemetry_outage_holds_position_and_marks_unknown():
    d = driver(
        samples=(
            DriverReplaySample(0, 0, 0, speed_kmh=100),
            DriverReplaySample(100, 100, 100, speed_kmh=200),
        )
    )
    c = controller([d])
    c.seek_relative(50)
    frame = c.frame()
    assert frame.track.markers[0].x_coordinate == 0
    assert frame.selected_driver.speed_kmh is None
    assert frame.timing_tower.rows[0].status_text == "NO DATA"
    assert frame.selected_driver.status_text == ""


def test_gap_reference_uses_latest_position_when_packets_arrive_separately():
    raw = [
        (0, {"Lines": {"1": {"Position": "1"}, "2": {"Position": "2"}}}),
        (10, {"Lines": {"2": {"Position": "1"}}}),
        (11, {"Lines": {"3": {"Position": "3", "GapToLeader": "+5"}}}),
    ]
    assert split_timing(raw, 0)["3"][-1][1]["leader_number"] == "2"


def test_timing_does_not_subtract_shared_replay_timestamps():
    a = driver(lap_completions=(LapCompletion(1, 90, 1, 90),))
    b = driver("BBB", 2, lap_completions=(LapCompletion(1, 92, 2, 92),))
    d = driver("CCC", 3, lap_completions=(LapCompletion(1, 95.5, 3, 95.5),))
    c = controller([a, b, d])
    c.seek_relative(100)
    assert [row.interval_text for row in c.frame().timing_tower.rows] == [
        "LEADER",
        "+2.000",
        "+5.500",
    ]
    assert c.toggle_timing_mode() == "INTERVAL"
    assert [row.interval_text for row in c.frame().timing_tower.rows] == [
        "INTERVAL",
        "+2.000",
        "+3.500",
    ]
    assert c.toggle_timing_mode() == "TIME"
    rows = c.frame().timing_tower.rows
    assert [row.interval_text for row in rows] == [
        "00:01:30",
        "00:01:32",
        "00:01:35",
    ]
    assert all(row.timing_lap is None for row in rows)
    assert c.toggle_timing_mode() == "LEADER"


def test_time_populates_drivers_at_one_shared_leader_lap_checkpoint():
    a = driver(lap_completions=(LapCompletion(1, 90, 1), LapCompletion(2, 180, 1)))
    b = driver("BBB", 2, lap_completions=(LapCompletion(1, 120, 2),))
    c = controller([a, b])
    c.toggle_timing_mode()
    c.toggle_timing_mode()
    c.seek_relative(100)
    assert [r.interval_text for r in c.frame().timing_tower.rows] == [
        "00:01:30",
        "—",
    ]
    c.seek_relative(90)
    assert [r.interval_text for r in c.frame().timing_tower.rows] == [
        "00:03:00",
        "—",
    ]
    assert all(r.timing_lap is None for r in c.frame().timing_tower.rows)
    c.reset()
    assert [r.interval_text for r in c.frame().timing_tower.rows] == [
        "—",
        "—",
    ]


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "00:00:00"),
        (59.9999, "00:00:59"),
        (60, "00:01:00"),
        (4354.999, "01:12:34"),
        (3600, "01:00:00"),
        (None, "—"),
        (-1, "—"),
        (float("nan"), "—"),
    ],
)
def test_whole_second_time_format_does_not_round_forward(seconds, expected):
    assert format_race_time(seconds, include_milliseconds=False) == expected


def test_recorded_gaps_preferred_and_lapped_values_preserved():
    a = driver()
    b = driver(
        "BBB",
        2,
        timing_updates=(
            DriverTimingUpdate(
                10, 2, "+1 LAP", "+1 LAP", leader_number="1", ahead_number="1"
            ),
        ),
    )
    c = controller([a, b])
    c.seek_relative(10)
    assert c.frame().timing_tower.rows[1].interval_text == "+1 LAP"
    c.toggle_timing_mode()
    assert c.frame().timing_tower.rows[1].interval_text == "+1 LAP"


def test_overtake_changes_reference_not_physical_neighbour():
    a = driver(
        timing_updates=(
            DriverTimingUpdate(
                20, 2, "+0.400", "+0.400", leader_number="2", ahead_number="2"
            ),
        )
    )
    b = driver("BBB", 2, timing_updates=(DriverTimingUpdate(20, 1),))
    c = controller([a, b])
    c.seek_relative(19)
    assert c.frame().timing_tower.rows[0].driver_code == "AAA"
    c.seek_relative(1)
    assert [r.driver_code for r in c.frame().timing_tower.rows] == ["BBB", "AAA"]
    assert c.frame().timing_tower.rows[1].interval_text == "+0.400"
    c.seek_relative(-1)
    assert c.frame().timing_tower.rows[0].driver_code == "AAA"


def test_gap_for_old_reference_is_not_reused():
    a, b = driver(), driver("BBB", 2)
    d = driver(
        "CCC",
        3,
        timing_updates=(
            DriverTimingUpdate(10, 3, "+5", "+2", leader_number="4", ahead_number="4"),
        ),
    )
    index = RaceTimingIndex([a, b, d])
    assert index.gap(d, a, 20)[0] == "—"
    assert index.gap(d, b, 20, interval=True)[0] == "—"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("nan", None),
        ("Leader", None),
        ("-2", None),
        ("0", "+0.000"),
        ("+1L", "+1 LAP"),
        ("2 LAPS", "+2 LAPS"),
        ("+2.25", "+2.250"),
    ],
)
def test_gap_format_validation(value, expected):
    assert format_gap(value) == expected


def test_hour_time_rounding_carries_correctly():
    assert format_race_time(3599.9999) == "01:00:00.000"
    assert format_race_time(4354.567) == "01:12:34.567"


def test_grid_fallback_present_at_zero_and_excludes_dns():
    g = geometry()
    a = driver(samples=(DriverReplaySample(10, 1000, 0, lap_number=1),))
    b = driver("BBB", 2, samples=(), did_not_start=True)
    c = controller([a, b], g)
    frame = c.frame()
    assert len(frame.track.markers) == 1
    assert frame.timing_tower.rows[0].position_estimated
    assert frame.timing_tower.rows[1].status_text == "DNS"
    c.seek_relative(10)
    assert not c.frame().timing_tower.rows[0].position_estimated
    c.reset()
    assert c.frame().track.markers == frame.track.markers


def test_recorded_start_is_preserved_and_pit_starter_is_not_on_grid():
    g = geometry()
    a = driver()
    b = driver("BBB", 0, pit_lane_start=True, samples=())
    prepared = initialise_grid((a, b), g)
    assert prepared[0] is a
    assert not prepared[1].samples


def test_baseline_rejects_stale_formation_lap_coordinate():
    rows = [(10, {"X": 999}), (101, {"X": 1})]
    assert ReplaySessionComposer._normalise_timed_rows(
        rows, 100, maximum_baseline_age=2
    ) == [(1, {"X": 1})]


def test_lap_records_do_not_publish_generated_retirement_lap():
    rows = [
        {"LapNumber": 1, "Time": 100, "LapTime": 90},
        {"LapNumber": 2, "Time": 190, "FastF1Generated": True},
    ]
    assert [lap.lap_number for lap in lap_records(rows, 10)] == [1]


def test_cross_lap_pit_boundaries_pair_and_incomplete_exit_stays_unknown():
    rows = [
        {"LapNumber": 1, "LapStartTime": 100, "Time": 190, "PitInTime": 185},
        {"LapNumber": 2, "LapStartTime": 190, "Time": 280, "PitOutTime": 205},
        {"LapNumber": 3, "LapStartTime": 280, "PitInTime": 300},
    ]
    data = prepare_driver_timing(
        [], rows, 100, duration=300, result={}, race_finished_at=None
    )
    first, second = data["pit_visits"]
    assert (
        first.entry_timestamp,
        first.exit_timestamp,
        first.entry_lap,
        first.exit_lap,
    ) == (85, 105, 1, 2)
    assert second.exit_timestamp is None
    assert second.duration_seconds is None


def test_raw_timing_pit_events_duplicates_and_stopped_are_recorded():
    raw = [
        ("00:00:01.000", {"Lines": {"1": {"Position": "1", "InPit": False}}}),
        ("00:00:10.000", {"Lines": {"1": {"InPit": True}}}),
        ("00:00:11.000", {"Lines": {"1": {"InPit": True}}}),
        ("00:00:20.000", {"Lines": {"1": {"InPit": False}}}),
        ("00:00:30.000", {"Lines": {"1": {"Stopped": True}}}),
    ]
    updates = split_timing(raw, 0)["1"]
    data = prepare_driver_timing(
        updates, [], 0, duration=100, result={}, race_finished_at=None
    )
    assert len(data["pit_visits"]) == 1
    assert data["pit_visits"][0].duration_seconds == 10
    assert data["status_events"][-1].status == "stopped"


def test_final_result_does_not_reveal_retirement_early():
    data = prepare_driver_timing(
        [], [], 0, duration=300, result={"status": "Retired"}, race_finished_at=290
    )
    assert data["status_events"] == (
        DriverStatusEvent(300, "retired", "final result; instant unavailable"),
    )


def test_final_dnf_promotes_an_unresolved_stop_to_out_at_the_stop_time():
    data = prepare_driver_timing(
        [(20, {"Stopped": True})],
        [],
        0,
        duration=300,
        result={"status": "Water leak"},
        race_finished_at=290,
    )

    assert data["status_events"][-1] == DriverStatusEvent(
        20,
        "retired",
        "final result confirms unresolved stop",
    )


def test_immediately_cleared_retirement_feed_glitch_is_not_terminal():
    data = prepare_driver_timing(
        [
            (10, {"Retired": True}),
            (11, {"Retired": False}),
            (100, {"Retired": True}),
        ],
        [],
        0,
        duration=300,
        result={"status": "Retired"},
        race_finished_at=290,
    )

    assert not any(
        event.status == "retired" and event.timestamp == 10
        for event in data["status_events"]
    )
    assert data["status_events"][-1].status == "retired"
    assert data["status_events"][-1].timestamp == 100


def test_lapped_finisher_has_own_finish_crossing_not_winners_lap_count():
    rows = [{"LapNumber": 2, "Time": 210, "LapTime": 100}]
    data = prepare_driver_timing(
        [], rows, 0, duration=230, result={"status": "+1 Lap"}, race_finished_at=205
    )
    assert data["status_events"][-1] == DriverStatusEvent(
        210, "finished", "final lap crossing"
    )


@pytest.mark.parametrize("status", ["Lapped", "Finished", "+1 Lap"])
def test_fastf1_lapped_status_is_a_finisher_and_missing_laps_are_not_retirement(status):
    rows = [{"LapNumber": 2, "Time": 210, "LapTime": 100}]
    data = prepare_driver_timing(
        [], rows, 0, duration=230, result={"status": status}, race_finished_at=205
    )
    assert data["status_events"][-1].status == "finished"
    c = controller([driver(**data)])
    c.seek_relative(211)
    assert c.frame().selected_driver.current_lap == 2
    missing = prepare_driver_timing(
        [], [], 0, duration=230, result={"status": status}, race_finished_at=205
    )
    assert not missing["status_events"]


def test_later_position_update_wins_transient_duplicate_rank():
    a = driver(timing_updates=(DriverTimingUpdate(0, 1, position_timestamp=0),))
    b = driver(
        "BBB", 2, timing_updates=(DriverTimingUpdate(20, 1, position_timestamp=20),)
    )
    c = controller([a, b])
    c.seek_relative(20)
    assert [row.driver_code for row in c.frame().timing_tower.rows] == ["BBB", "AAA"]


def test_pit_start_has_unknown_entry_not_fake_zero_duration():
    updates = [(-10, {"InPit": True}), (5, {"InPit": False})]
    data = prepare_driver_timing(
        updates, [], 0, duration=30, result={"grid_position": 0}, race_finished_at=None
    )
    assert data["pit_lane_start"]
    d = driver(**data)
    assert pit_timer_at(d, 0).label == "IN PIT"
    assert pit_timer_at(d, 0).elapsed_seconds is None
    assert pit_timer_at(d, 5).duration_seconds is None
