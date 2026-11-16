from datetime import UTC, datetime

import pygame
import pytest

from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay.completion import (
    build_replay_result,
    build_session_summary,
    build_replay_transition,
)
from f1_replay.ui.components.replay_results.result_actions import ResultAction
from f1_replay.ui.screens.replay_results import ReplayResultsScreen
from f1_replay.ui.screens.replay_transition import (
    ReplayTransitionAction,
    ReplayTransitionScreen,
)


def _driver(
    code: str,
    name: str,
    team: str,
    colour: str,
    position: int,
    timestamps: tuple[float, ...],
    lap_times: tuple[float, ...],
    *,
    number: str,
    pit: float | None = None,
    status: str = "finished",
) -> DriverReplaySeries:
    laps = tuple(
        LapCompletion(index, timestamp, position, lap_time)
        for index, (timestamp, lap_time) in enumerate(
            zip(timestamps, lap_times, strict=True), 1
        )
    )
    pits = (
        (PitVisit(1, 100.0, 100.0 + pit),)
        if pit is not None
        else ()
    )
    return DriverReplaySeries(
        code,
        name,
        team,
        colour,
        (DriverReplaySample(0.0, race_position=position),),
        driver_number=number,
        timing_updates=(
            DriverTimingUpdate(
                timestamps[-1],
                position=position,
                completed_laps=len(timestamps),
            ),
        ),
        lap_completions=laps,
        pit_visits=pits,
        status_events=(DriverStatusEvent(timestamps[-1], status),),
    )


def _race_replay() -> LoadedWeekendReplay:
    qualifying = ReplaySession(
        ReplaySessionType.QUALIFYING,
        1,
        datetime(2026, 7, 4, 15, 0, tzinfo=UTC),
    )
    race = ReplaySession(
        ReplaySessionType.RACE,
        2,
        datetime(2026, 7, 5, 15, 0, tzinfo=UTC),
    )
    drivers = (
        _driver(
            "NOR",
            "Lando Norris",
            "McLaren",
            "FF8700",
            1,
            (90.0, 180.0, 270.0),
            (90.0, 90.0, 90.0),
            number="4",
            pit=2.1,
        ),
        _driver(
            "LEC",
            "Charles Leclerc",
            "Ferrari",
            "E80020",
            2,
            (91.0, 183.0, 276.5),
            (91.0, 92.0, 93.5),
            number="16",
            pit=2.4,
        ),
        _driver(
            "VER",
            "Max Verstappen",
            "Red Bull Racing",
            "3671C6",
            3,
            (89.0, 185.0, 281.0),
            (89.0, 96.0, 96.0),
            number="3",
        ),
        _driver(
            "RUS",
            "George Russell",
            "Mercedes",
            "27F4D2",
            4,
            (94.0, 188.0, 284.0),
            (94.0, 94.0, 96.0),
            number="63",
        ),
    )
    quali_session = LoadedReplaySession(
        qualifying,
        "British Grand Prix",
        drivers,
        3600.0,
        None,
        ("laps",),
        circuit_name="Silverstone Circuit",
        weather_samples=(WeatherReplaySample(0.0, air_temperature_c=19.6),),
    )
    race_session = LoadedReplaySession(
        race,
        "British Grand Prix",
        drivers,
        284.0,
        3,
        ("laps", "timing"),
        circuit_name="Silverstone Circuit",
        weather_samples=(WeatherReplaySample(0.0, air_temperature_c=21.2),),
    )
    plan = WeekendReplayPlan(
        2026,
        12,
        "British Grand Prix",
        ReplayScope.FULL,
        (qualifying, race),
    )
    return LoadedWeekendReplay(plan, (quali_session, race_session))


def test_race_results_use_each_driver_full_elapsed_time() -> None:
    frame = build_replay_result(_race_replay(), 1)

    assert frame.title == "RACE RESULT"
    assert tuple(entry.driver_code for entry in frame.entries) == (
        "NOR",
        "LEC",
        "VER",
        "RUS",
    )
    assert tuple(entry.full_time_seconds for entry in frame.entries) == (
        270.0,
        276.5,
        281.0,
        284.0,
    )
    assert frame.statistics.race_time_seconds == 270.0
    assert frame.statistics.fastest_lap_driver == "VER"
    assert frame.statistics.fastest_pit_seconds == pytest.approx(2.1)


def test_qualifying_results_are_ranked_by_best_lap() -> None:
    frame = build_replay_result(_race_replay(), 0)

    assert frame.qualifying is True
    assert frame.title == "QUALIFYING RESULT"
    assert tuple(entry.driver_code for entry in frame.entries) == (
        "VER",
        "NOR",
        "LEC",
        "RUS",
    )
    assert tuple(entry.full_time_seconds for entry in frame.entries) == (
        89.0,
        90.0,
        91.0,
        94.0,
    )
    assert frame.statistics.fastest_pit_seconds is None
    assert frame.statistics.race_time_seconds is None


def test_session_summary_and_transition_frames_use_loaded_session_data() -> None:
    replay = _race_replay()

    summary = build_session_summary(replay, 0)
    transition = build_replay_transition(replay, 0)

    assert summary.event_name == "British Grand Prix"
    assert summary.circuit_name == "Silverstone Circuit"
    assert summary.session_name == "Qualifying"
    assert summary.weather_text == "AIR 20°C"
    assert transition.completed.title == "QUALIFYING RESULT"
    assert transition.next_session.session_name == "Grand Prix"


def test_transition_builder_rejects_the_final_session() -> None:
    replay = _race_replay()

    with pytest.raises(ValueError, match="following session"):
        build_replay_transition(replay, len(replay.sessions) - 1)


def test_completion_screens_render_and_expose_only_expected_actions() -> None:
    pygame.init()
    try:
        surface = pygame.Surface((1536, 1024))
        replay = _race_replay()
        transition = ReplayTransitionScreen(build_replay_transition(replay, 0))
        results = ReplayResultsScreen(build_replay_result(replay, 1))

        transition.render(surface)
        results.render(surface)

        assert transition.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
            surface.get_size(),
        ) is ReplayTransitionAction.CONTINUE
        assert results.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
            surface.get_size(),
        ) is ResultAction.MAIN_MENU
        assert results.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
            surface.get_size(),
        ) is ResultAction.MAIN_MENU
        assert [action for _, action in results.scene.buttons] == ['primary', 'replay']
    finally:
        pygame.quit()


@pytest.mark.parametrize("size", [(1600, 900), (1100, 620), (1536, 1024)])
def test_podium_clicks_use_scaled_viewport_and_require_matching_press(size):
    pygame.init()
    try:
        screen = ReplayResultsScreen(build_replay_result(_race_replay(), 1))
        screen.render(pygame.Surface(size))
        dimensions, offset = screen.scene.layout(size)
        def point(x, y):
            return (offset[0]+round(x*dimensions[0]/1600), offset[1]+round(y*dimensions[1]/900))
        def click(kind, pos):
            return screen.handle_event(pygame.event.Event(kind, button=1, pos=pos), size)
        exit_point = point(1410, 562)
        replay_point = point(1410, 630)
        assert click(pygame.MOUSEBUTTONUP, exit_point) is None
        click(pygame.MOUSEBUTTONDOWN, exit_point)
        assert click(pygame.MOUSEBUTTONUP, replay_point) is None
        click(pygame.MOUSEBUTTONDOWN, exit_point)
        screen.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST), size)
        assert click(pygame.MOUSEBUTTONUP, exit_point) is None
        click(pygame.MOUSEBUTTONDOWN, exit_point)
        assert click(pygame.MOUSEBUTTONUP, exit_point) is ResultAction.MAIN_MENU
        click(pygame.MOUSEBUTTONDOWN, replay_point)
        assert click(pygame.MOUSEBUTTONUP, replay_point) is ResultAction.WATCH_AGAIN
        screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB), size)
        screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB), size)
        assert screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), size) is ResultAction.WATCH_AGAIN
    finally:
        pygame.quit()


def test_podium_missing_artwork_short_grid_and_real_result_labels(monkeypatch):
    from dataclasses import replace
    from f1_replay.ui.components.replay_results import completion_scene
    frame = build_replay_result(_race_replay(), 1)
    scene = completion_scene.CompletionScene(frame)
    assert scene.result_time(0) == "00:04:30.000"
    assert scene.result_time(1) == "+6.500"
    lapped = replace(frame.entries[1], completed_laps=1)
    scene.frame = replace(frame, entries=(frame.entries[0], lapped))
    assert scene.result_time(1) == "+2 LAPS"
    scene.frame = replace(frame, entries=(frame.entries[0], replace(lapped, status="DNF")))
    assert scene.result_time(1) == "DNF"
    def missing(path):
        raise FileNotFoundError(path)
    monkeypatch.setattr(completion_scene, "resolve_asset", missing)
    pygame.init()
    try:
        scene.frame = replace(frame, entries=(replace(frame.entries[0], team_name="Unknown", driver_name="A very long driver name for rendering"),))
        scene.render(pygame.Surface((1600, 900)))
    finally:
        pygame.quit()
    assert completion_scene.team_art("../mclaren") is None
    assert completion_scene.team_art("McLaren")[0] == "mclaren"


def test_replay_final_session_reset_keeps_the_current_race():
    from f1_replay.replay.page_controller import ReplayPageController
    controller = ReplayPageController(_race_replay())
    controller.play()
    controller.update(3601.0)
    controller.advance_session()
    controller.play()
    controller.update(285.0)
    assert controller.replay_complete
    controller.reset()
    controller.play()
    controller.update(0.0)
    assert controller.session_index == 1
    assert controller.state.current_timestamp == 0.0
    assert not controller.replay_complete
    assert not controller.pending_session_transition
