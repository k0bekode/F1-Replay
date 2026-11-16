from dataclasses import replace
from datetime import UTC, datetime

import pytest

from f1_replay.models.race_timing import LapCompletion
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    RaceControlReplayEvent,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay.page_controller import ReplayPageController


def _loaded_replay() -> LoadedWeekendReplay:
    scheduled = ReplaySession(
        ReplaySessionType.RACE,
        1,
        datetime(2026, 5, 3, 20, 0, tzinfo=UTC),
    )
    drivers = (
        DriverReplaySeries(
            "NOR",
            "Lando Norris",
            "McLaren",
            "FF8700",
            (
                DriverReplaySample(0.0, 0.0, 0.0, lap_number=1, race_position=1),
                DriverReplaySample(10.0, 10.0, 5.0, lap_number=2, race_position=2),
            ),
            grid_position=1,
        ),
        DriverReplaySeries(
            "VER",
            "Max Verstappen",
            "Red Bull Racing",
            "3671C6",
            (
                DriverReplaySample(0.0, 1.0, 0.0, lap_number=1, race_position=2),
                DriverReplaySample(10.0, 11.0, 5.0, lap_number=2, race_position=1),
            ),
            grid_position=2,
        ),
    )
    loaded = LoadedReplaySession(
        scheduled,
        "Miami Grand Prix",
        drivers,
        10.0,
        57,
        ("position",),
        circuit_name="Miami International Autodrome",
        country_name="United States",
        weather_samples=(WeatherReplaySample(0.0, 27.0, 43.0, 62.0, 14.4),),
        race_control_events=(
            RaceControlReplayEvent(
                3.0,
                "Flag",
                "YELLOW IN TRACK SECTOR 2",
                "YELLOW",
                "Sector",
                2,
            ),
        ),
    )
    plan = WeekendReplayPlan(
        2026, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    return LoadedWeekendReplay(plan, (loaded,))


def test_defaults_to_current_race_leader_without_decorating_the_map_dot() -> None:
    controller = ReplayPageController(_loaded_replay())

    frame = controller.frame()

    assert frame.selected_driver.driver_code == "NOR"
    assert not any(marker.manually_selected for marker in frame.track.markers)
    assert frame.session_information.circuit_name == "Miami International Autodrome"
    assert frame.session_information.air_temperature_c == 27.0
    assert frame.session_information.date_time_text == "03 May 2026 · 20:00"


def test_race_frame_does_not_calculate_live_sector_presentations() -> None:
    controller = ReplayPageController(_loaded_replay())

    def unexpected_sector_calculation(*_args, **_kwargs):
        raise AssertionError("Race frames must not calculate qualifying sectors")

    controller._sector_timing.frame = unexpected_sector_calculation

    frame = controller.frame()

    assert all(
        sector.progress == 0 and not sector.completed
        for row in frame.timing_tower.rows
        for sector in row.sector_timing.sectors
    )


def test_session_information_clock_of_day_tracks_seek_position() -> None:
    replay = _loaded_replay()
    extended_session = replace(replay.sessions[0], duration_seconds=120.0)
    controller = ReplayPageController(
        LoadedWeekendReplay(replay.plan, (extended_session,))
    )

    controller.seek_relative(65.0)

    assert (
        controller.frame().session_information.date_time_text == "03 May 2026 · 20:01"
    )


def test_session_records_appear_only_after_their_recorded_timestamp() -> None:
    replay = _loaded_replay()
    session = replay.sessions[0]
    drivers = (
        replace(
            session.drivers[0],
            lap_completions=(LapCompletion(1, 8.0, 1, 70.0, True, 22.0, 28.0, 20.0),),
        ),
        replace(
            session.drivers[1],
            lap_completions=(LapCompletion(1, 9.0, 2, 69.5, True, 21.5, 28.5, 19.5),),
        ),
    )
    with_records = replace(session, drivers=drivers)
    controller = ReplayPageController(LoadedWeekendReplay(replay.plan, (with_records,)))

    before = controller.frame().session_information
    controller.seek_relative(8.0)
    after_first = controller.frame().session_information
    controller.seek_relative(1.0)
    after_second = controller.frame().session_information

    assert before.sector_1_seconds is None
    assert before.best_lap_seconds is None
    assert after_first.sector_1_seconds == 22.0
    assert after_first.sector_1_driver_code == "NOR"
    assert after_first.best_lap_seconds == 70.0
    assert after_first.best_lap_driver_code == "NOR"
    assert after_second.sector_1_seconds == 21.5
    assert after_second.sector_1_driver_code == "VER"
    assert after_second.sector_2_seconds == 28.0
    assert after_second.sector_2_driver_code == "NOR"
    assert after_second.best_lap_seconds == 69.5
    assert after_second.best_lap_driver_code == "VER"


def test_weather_does_not_reveal_a_future_sample() -> None:
    replay = _loaded_replay()
    session = replay.sessions[0]
    delayed = replace(
        session,
        weather_samples=(WeatherReplaySample(5.0, 27.0, 43.0, 62.0, 14.4),),
    )
    controller = ReplayPageController(LoadedWeekendReplay(replay.plan, (delayed,)))

    assert controller.frame().session_information.air_temperature_c is None
    controller.seek_relative(5.0)
    assert controller.frame().session_information.air_temperature_c == 27.0


def test_grid_position_is_used_before_live_position_and_events_follow_time() -> None:
    replay = _loaded_replay()
    session = replay.sessions[0]
    drivers = tuple(
        DriverReplaySeries(
            driver.driver_code,
            driver.driver_name,
            driver.team_name,
            driver.team_colour,
            tuple(
                DriverReplaySample(
                    sample.timestamp + 1.0,
                    sample.x_coordinate,
                    sample.y_coordinate,
                    lap_number=sample.lap_number,
                    race_position=sample.race_position,
                )
                for sample in driver.samples
            ),
            grid_position=driver.grid_position,
        )
        for driver in session.drivers
    )
    replaced = LoadedReplaySession(
        session.scheduled_session,
        session.event_name,
        drivers,
        session.duration_seconds,
        session.lap_count,
        session.available_data,
        session.circuit_name,
        session.country_name,
        session.weather_samples,
        session.race_control_events,
    )
    controller = ReplayPageController(LoadedWeekendReplay(replay.plan, (replaced,)))

    assert controller.frame().selected_driver.driver_code == "NOR"
    controller.seek_relative(3.0)
    assert controller.frame().track.race_flag.state.value == "yellow"


def test_manual_selection_adds_only_the_manual_marker_state_and_toggles_off() -> None:
    controller = ReplayPageController(_loaded_replay())

    controller.select_driver("VER")
    selected = controller.frame()
    controller.select_driver("VER")
    cleared = controller.frame()

    assert selected.selected_driver.driver_code == "VER"
    assert [
        marker.driver_code
        for marker in selected.track.markers
        if marker.manually_selected
    ] == ["VER"]
    assert cleared.selected_driver.driver_code == "NOR"
    assert not any(marker.manually_selected for marker in cleared.track.markers)


def test_locked_driver_selection_does_not_toggle_automatic_switching_back_on() -> None:
    controller = ReplayPageController(_loaded_replay())

    controller.lock_driver_selection("VER")
    controller.lock_driver_selection("VER")

    assert controller.manual_driver_code == "VER"
    assert controller.frame().selected_driver.driver_code == "VER"


def test_manual_selection_freezes_focus_while_playback_changes_leader() -> None:
    controller = ReplayPageController(_loaded_replay())
    controller.select_driver("NOR")
    controller.play()

    controller.update(10.0)
    frame = controller.frame()

    assert frame.selected_driver.driver_code == "NOR"
    assert [
        marker.driver_code for marker in frame.track.markers if marker.manually_selected
    ] == ["NOR"]


def test_auto_focus_shows_overtaker_then_overtaken_without_map_callout() -> None:
    replay = _loaded_replay()
    extended = replace(replay.sessions[0], duration_seconds=30.0)
    controller = ReplayPageController(replace(replay, sessions=(extended,)))
    controller.play()

    controller.update(10.0)
    overtaker = controller.frame()
    controller.update(10.0)
    overtaken = controller.frame()

    assert overtaker.selected_driver.driver_code == "VER"
    assert overtaken.selected_driver.driver_code == "NOR"
    assert not any(marker.manually_selected for marker in overtaken.track.markers)


def test_playback_clamps_to_duration_and_new_leader_updates_selection() -> None:
    controller = ReplayPageController(_loaded_replay())
    controller.toggle_playback()

    controller.update(30.0)
    frame = controller.frame()

    assert frame.controls.current_timestamp == 10.0
    assert frame.controls.is_playing is False
    assert frame.selected_driver.driver_code == "VER"
    assert not hasattr(frame, "notifications")


def test_auto_selected_driver_is_highlighted_in_summary_but_not_tower_until_manual_selection() -> (
    None
):
    controller = ReplayPageController(_loaded_replay())

    frame = controller.frame()

    assert frame.timing_tower.selected_driver_code is None
    assert not any(marker.manually_selected for marker in frame.track.markers)

    controller.select_driver("NOR")
    manual_frame = controller.frame()
    assert manual_frame.timing_tower.selected_driver_code == "NOR"


def test_seek_and_speed_validation() -> None:
    controller = ReplayPageController(_loaded_replay())
    controller.seek_relative(4.0)
    controller.seek_relative(-10.0)
    assert controller.frame().controls.current_timestamp == 0.0

    with pytest.raises(ValueError, match="speed"):
        controller.set_speed(3.0)


def test_continuous_telemetry_is_interpolated_between_samples() -> None:
    controller = ReplayPageController(_loaded_replay())

    controller.seek_relative(5.0)
    frame = controller.frame()
    markers = {marker.driver_code: marker for marker in frame.track.markers}

    assert markers["NOR"].x_coordinate == pytest.approx(5.0)
    assert markers["NOR"].y_coordinate == pytest.approx(2.5)
    # Classification values remain on the last authoritative sample until the
    # next timing sample is actually reached.
    assert frame.selected_driver.driver_code == "NOR"
    assert frame.selected_driver.position == 1


def test_controller_preserves_all_twenty_two_timing_rows_and_markers() -> None:
    replay = _loaded_replay()
    base_session = replay.sessions[0]
    drivers = tuple(
        DriverReplaySeries(
            f"D{index:02}",
            f"Driver {index}",
            "Test Team",
            "ABCDEF",
            (
                DriverReplaySample(
                    0.0,
                    float(index),
                    float(index),
                    lap_number=1,
                    race_position=index,
                ),
            ),
        )
        for index in range(1, 23)
    )
    loaded = LoadedReplaySession(
        base_session.scheduled_session,
        base_session.event_name,
        drivers,
        base_session.duration_seconds,
        base_session.lap_count,
        base_session.available_data,
    )
    expanded = LoadedWeekendReplay(replay.plan, (loaded,))

    frame = ReplayPageController(expanded).frame()

    assert len(frame.timing_tower.rows) == 22
    assert len(frame.track.markers) == 22
    assert frame.timing_tower.rows[-1].position == 22


def test_missing_reference_geometry_does_not_rebuild_a_circuit_from_driver_dots() -> (
    None
):
    replay = _loaded_replay()
    base_session = replay.sessions[0]
    driver = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8700",
        (
            DriverReplaySample(0.0, 0.0, 0.0, lap_number=1, race_position=1),
            DriverReplaySample(1.0, 1.0, 0.0, lap_number=1, race_position=1),
            DriverReplaySample(2.0, 1.0, 1.0, lap_number=1, race_position=1),
            DriverReplaySample(3.0, 100.0, 100.0, lap_number=2, race_position=1),
            DriverReplaySample(4.0, 110.0, 100.0, lap_number=2, race_position=1),
            DriverReplaySample(5.0, 110.0, 100.0, lap_number=2, race_position=1),
            DriverReplaySample(6.0, 110.0, 110.0, lap_number=2, race_position=1),
            DriverReplaySample(7.0, 100.0, 110.0, lap_number=2, race_position=1),
            DriverReplaySample(8.0, float("inf"), 105.0, lap_number=2, race_position=1),
        ),
    )
    loaded = LoadedReplaySession(
        base_session.scheduled_session,
        base_session.event_name,
        (driver,),
        base_session.duration_seconds,
        base_session.lap_count,
        base_session.available_data,
    )

    frame = ReplayPageController(LoadedWeekendReplay(replay.plan, (loaded,))).frame()

    assert frame.track.track_points == ()
    assert "unavailable" in frame.track.unavailable_reason
    assert frame.track.markers[0].driver_code == "NOR"


def test_full_weekend_waits_for_transition_before_rebuilding_session_data() -> None:
    sprint_schedule = ReplaySession(
        ReplaySessionType.SPRINT,
        1,
        datetime(2026, 5, 2, 16, 0, tzinfo=UTC),
    )
    race_schedule = ReplaySession(
        ReplaySessionType.RACE,
        2,
        datetime(2026, 5, 3, 20, 0, tzinfo=UTC),
    )
    sprint_driver = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8700",
        (
            DriverReplaySample(0.0, 0.0, 0.0, lap_number=1, race_position=1),
            DriverReplaySample(2.0, 1.0, 0.0, lap_number=1, race_position=1),
            DriverReplaySample(5.0, 1.0, 1.0, lap_number=1, race_position=1),
        ),
    )
    race_driver = DriverReplaySeries(
        "VER",
        "Max Verstappen",
        "Red Bull Racing",
        "3671C6",
        (
            DriverReplaySample(0.0, 100.0, 100.0, lap_number=1, race_position=1),
            DriverReplaySample(5.0, 110.0, 100.0, lap_number=1, race_position=1),
            DriverReplaySample(10.0, 110.0, 110.0, lap_number=1, race_position=1),
        ),
    )
    sessions = (
        LoadedReplaySession(
            sprint_schedule,
            "Miami Grand Prix",
            (sprint_driver,),
            5.0,
            19,
            ("position",),
        ),
        LoadedReplaySession(
            race_schedule,
            "Miami Grand Prix",
            (race_driver,),
            10.0,
            57,
            ("position",),
        ),
    )
    plan = WeekendReplayPlan(
        2026,
        6,
        "Miami Grand Prix",
        ReplayScope.FULL,
        (sprint_schedule, race_schedule),
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, sessions))
    controller.select_driver("NOR")
    controller.play()

    controller.update(7.0)

    assert controller.session_index == 0
    assert controller.session is sessions[0]
    assert controller.state.current_timestamp == pytest.approx(5.0)
    assert controller.state.is_playing is False
    assert controller.pending_session_transition is True

    controller.advance_session()
    frame = controller.frame()

    assert controller.session_index == 1
    assert controller.session is sessions[1]
    assert frame.controls.current_timestamp == pytest.approx(0.0)
    assert frame.controls.is_playing is False
    assert controller.pending_session_transition is False
    assert frame.session_information.session_type == "Race"
    assert frame.selected_driver.driver_code == "VER"
    assert controller.manual_driver_code is None
    assert frame.track.track_points == ()
    assert frame.track.markers[0].driver_code == "VER"
    assert frame.track.markers[0].x_coordinate == pytest.approx(100.0)


def test_exact_session_boundary_opens_transition_without_advancing() -> None:
    sprint_schedule = ReplaySession(ReplaySessionType.SPRINT, 1)
    race_schedule = ReplaySession(ReplaySessionType.RACE, 2)

    def session(schedule, code, duration):
        driver = DriverReplaySeries(
            code,
            f"Driver {code}",
            "Test Team",
            None,
            (DriverReplaySample(0.0, 0.0, 0.0, lap_number=1, race_position=1),),
        )
        return LoadedReplaySession(
            schedule, "Test Grand Prix", (driver,), duration, 1, ("position",)
        )

    sessions = (
        session(sprint_schedule, "SPR", 5.0),
        session(race_schedule, "RAC", 10.0),
    )
    plan = WeekendReplayPlan(
        2026, 1, "Test Grand Prix", ReplayScope.FULL, (sprint_schedule, race_schedule)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, sessions))
    controller.play()

    controller.update(5.0)

    assert controller.session_index == 0
    assert controller.state.current_timestamp == 5.0
    assert controller.state.is_playing is False
    assert controller.pending_session_transition is True


def test_session_transition_updates_the_tower_mode_from_the_playlist() -> None:
    qualifying = ReplaySession(ReplaySessionType.QUALIFYING, 1)
    sprint = ReplaySession(ReplaySessionType.SPRINT, 2)
    race = ReplaySession(ReplaySessionType.RACE, 3)

    def loaded(schedule):
        driver = DriverReplaySeries(
            "NOR",
            "Lando Norris",
            "McLaren",
            None,
            (DriverReplaySample(0.0, lap_number=1, race_position=1),),
        )
        return LoadedReplaySession(
            schedule, "Test Grand Prix", (driver,), 1.0, 1, ("position",)
        )

    schedules = (qualifying, sprint, race)
    replay = LoadedWeekendReplay(
        WeekendReplayPlan(
            2026, 1, "Test Grand Prix", ReplayScope.FULL, schedules
        ),
        tuple(loaded(schedule) for schedule in schedules),
    )
    controller = ReplayPageController(replay)

    assert controller.frame().timing_tower.session_mode == "qualifying"
    controller.play()
    controller.update(1.0)
    controller.advance_session()
    assert controller.frame().timing_tower.session_mode == "sprint"
    controller.play()
    controller.update(1.0)
    controller.advance_session()
    assert controller.frame().timing_tower.session_mode == "race"


def test_single_session_boundary_finishes_without_transition() -> None:
    controller = ReplayPageController(_loaded_replay())
    controller.play()

    controller.update(controller.session.duration_seconds)

    assert controller.session_index == 0
    assert controller.pending_session_transition is False
    assert controller.replay_complete is True


def test_restart_replay_returns_a_completed_weekend_to_session_zero() -> None:
    sprint_schedule = ReplaySession(ReplaySessionType.SPRINT, 1)
    race_schedule = ReplaySession(ReplaySessionType.RACE, 2)

    def loaded(schedule, code):
        driver = DriverReplaySeries(
            code,
            f"Driver {code}",
            "Test Team",
            None,
            (DriverReplaySample(0.0, lap_number=1, race_position=1),),
        )
        return LoadedReplaySession(
            schedule, "Test Grand Prix", (driver,), 5.0, 1, ("position",)
        )

    sessions = (loaded(sprint_schedule, "SPR"), loaded(race_schedule, "RAC"))
    plan = WeekendReplayPlan(
        2026, 1, "Test Grand Prix", ReplayScope.FULL, (sprint_schedule, race_schedule)
    )
    controller = ReplayPageController(LoadedWeekendReplay(plan, sessions))
    controller.play()
    controller.update(5.0)
    controller.advance_session()
    controller.play()
    controller.update(5.0)

    controller.restart_replay()

    assert controller.session_index == 0
    assert controller.session is sessions[0]
    assert controller.state.current_timestamp == 0.0
    assert controller.pending_session_transition is False
    assert controller.replay_complete is False


def test_advance_session_requires_a_completed_playlist_item() -> None:
    controller = ReplayPageController(_loaded_replay())

    with pytest.raises(ValueError, match="no pending replay session transition"):
        controller.advance_session()
