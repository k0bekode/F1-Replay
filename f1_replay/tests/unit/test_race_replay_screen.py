from datetime import UTC, datetime

import pygame
import pytest

from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay.driver_focus_controller import DriverFocusController
from f1_replay.replay.driver_view_adapter import build_driver_view_frame
from f1_replay.ui.components.race_replay.controls import ReplayControlAction
from f1_replay.ui.replay_pause_context import build_replay_pause_context
from f1_replay.ui.screens.race_replay import RaceReplayAction, RaceReplayScreen
from f1_replay.ui.screens.replay_pause import ReplayPauseOrigin


def _replay() -> LoadedWeekendReplay:
    scheduled = ReplaySession(
        ReplaySessionType.RACE, 1, datetime(2026, 5, 3, tzinfo=UTC)
    )
    driver = DriverReplaySeries(
        "NOR",
        "Lando Norris",
        "McLaren",
        "FF8700",
        (
            DriverReplaySample(0.0, 0.0, 0.0, lap_number=1, race_position=1),
            DriverReplaySample(20.0, 20.0, 10.0, lap_number=2, race_position=1),
        ),
    )
    session = LoadedReplaySession(
        scheduled, "Miami Grand Prix", (driver,), 20.0, 57, ("position",)
    )
    plan = WeekendReplayPlan(
        2026, 6, "Miami Grand Prix", ReplayScope.RACE_ONLY, (scheduled,)
    )
    return LoadedWeekendReplay(plan, (session,))


def test_page_regions_are_separate_at_reference_and_minimum_sizes() -> None:
    for size in ((1536, 1024), (1280, 720)):
        rects = RaceReplayScreen.component_rects(size)
        assert not rects["timing_tower"].colliderect(rects["track"])
        assert not rects["controls"].colliderect(rects["track"])
        assert rects["session_information"].left > rects["driver_summary"].left
        assert rects["scene"].contains(rects["track"])


def test_pause_context_uses_live_track_and_selected_driver_data() -> None:
    screen = RaceReplayScreen(_replay())
    race_frame = screen.frame

    track = build_replay_pause_context(
        race_frame,
        ReplayPauseOrigin.TRACK,
        season=screen.controller.replay.plan.season,
    )
    driver_frame = build_driver_view_frame(screen.controller, DriverFocusController())
    driver = build_replay_pause_context(
        race_frame,
        ReplayPauseOrigin.DRIVER,
        driver_frame=driver_frame,
        season=screen.controller.replay.plan.season,
    )

    assert track.event_name == race_frame.session_information.race_name
    assert track.track_points == race_frame.track.track_points
    assert track.driver_code == ""
    assert track.hero_image_path is not None
    assert track.hero_image_path.name.casefold() == "miami.avif"
    assert track.session_type == race_frame.session_information.session_type
    assert track.race_time_seconds == race_frame.controls.current_timestamp
    assert track.date_time_text == race_frame.session_information.date_time_text
    assert driver.driver_code == "NOR"
    assert driver.team_name == "McLaren"
    assert driver.accent_colour == driver_frame.identity.team_colour


def test_widescreen_layout_recovers_side_letterboxing_for_the_circuit() -> None:
    reference = RaceReplayScreen.component_rects((1536, 1024))
    widescreen = RaceReplayScreen.component_rects((1280, 720))
    old_uniform_track_width = round(RaceReplayScreen.TRACK_RECT.width * 720 / 1024)

    assert reference["timing_tower"] == RaceReplayScreen.TIMING_TOWER_RECT
    assert reference["track"] == RaceReplayScreen.TRACK_RECT
    assert widescreen["timing_tower"].left <= 6
    assert widescreen["session_information"].right >= 1268
    assert widescreen["controls"].right >= 1268
    assert widescreen["track"].width > old_uniform_track_width * 1.3
    assert widescreen["track"].height == round(
        RaceReplayScreen.TRACK_RECT.height * 720 / 1024
    )
    assert widescreen["scene"].contains(widescreen["track"])


def test_information_rail_uses_the_removed_notification_space() -> None:
    rects = RaceReplayScreen.component_rects(RaceReplayScreen.DESIGN_SIZE)

    assert "notification" not in rects
    assert rects["session_information"] == pygame.Rect(1150, 19, 370, 812)


def test_narrower_than_design_layout_still_centres_without_compression() -> None:
    rects = RaceReplayScreen.component_rects((1024, 768))
    assert rects["timing_tower"].left == round(8 * 1024 / 1536)
    assert rects["track"].width == round(866 * 1024 / 1536)


def test_keyboard_controls_mutate_the_controller_and_backspace_returns() -> None:
    screen = RaceReplayScreen(_replay())

    screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), (1280, 720)
    )
    screen.update(2.0)
    screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT), (1280, 720)
    )

    assert screen.controller.state.is_playing is True
    assert screen.controller.state.current_timestamp == 7.0
    assert (
        screen.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE), (1280, 720)
        )
        is RaceReplayAction.BACK
    )


def test_c_toggles_corners_and_t_cycles_the_race_timing_mode() -> None:
    screen = RaceReplayScreen(_replay())
    original_drivers = screen.controller.session.drivers
    screen.controller.select_driver("NOR")
    before = screen.controller.frame()

    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c), (1280, 720))

    assert screen.track_viewport.show_corners is True
    assert screen.controller.session.drivers is original_drivers
    assert screen.controller.manual_driver_code == "NOR"
    assert screen.controller.frame().controls == before.controls
    assert screen.controller.frame().timing_tower == before.timing_tower
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t), (1280, 720))
    assert screen.controller.frame().timing_tower.timing_label == "INTERVAL"
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t), (1280, 720))
    assert screen.controller.frame().timing_tower.timing_label == "TIME"
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t), (1280, 720))
    assert screen.controller.frame().timing_tower.timing_label == "GAP"
    assert screen.track_viewport.show_corners is True
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c), (1280, 720))
    assert screen.track_viewport.show_corners is False


def test_driver_summary_and_keys_open_driver_and_pause_views() -> None:
    screen = RaceReplayScreen(_replay())
    summary = screen.component_rects((1280, 720))["driver_summary"]

    assert (
        screen.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONUP, pos=summary.center, button=1),
            (1280, 720),
        )
        is RaceReplayAction.OPEN_DRIVER_VIEW
    )
    assert (
        screen.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d), (1280, 720)
        )
        is RaceReplayAction.OPEN_DRIVER_VIEW
    )
    assert (
        screen.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), (1280, 720)
        )
        is RaceReplayAction.PAUSE
    )
    assert (
        screen.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p), (1280, 720)
        )
        is RaceReplayAction.OPEN_PAUSE_MENU
    )


def test_visible_pause_control_pauses_in_place() -> None:
    screen = RaceReplayScreen(_replay())
    screen.controller.play()
    screen._frame = screen.controller.frame()
    controls = screen.component_rects((1280, 720))["controls"]
    pause = screen.replay_controls.action_rects(
        controls, screen._frame.controls, 720 / 1024
    )[ReplayControlAction.PAUSE]

    action = screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pause.center, button=1),
        (1280, 720),
    )

    assert action is None
    assert screen.controller.state.is_playing is False


def test_same_button_repeatedly_toggles_and_tracks_keyboard_reset_and_finish():
    screen = RaceReplayScreen(_replay())
    size = (1280, 720)
    rect = screen.component_rects(size)["controls"]
    scale = screen._layout(size)[0]
    target = screen.replay_controls.action_rects(rect, screen._frame.controls, scale)[
        ReplayControlAction.PLAY
    ]
    click = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=target.center)
    for playing in (True, False, True, False):
        assert screen.handle_event(click, size) is None
        assert screen._frame.controls.is_playing is playing
        visible = screen.replay_controls.action_rects(
            rect, screen._frame.controls, scale
        )
        next_action = ReplayControlAction.PAUSE if playing else ReplayControlAction.PLAY
        assert visible[next_action] == target
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), size)
    assert ReplayControlAction.PAUSE in screen.replay_controls.transport_actions(
        screen._frame.controls
    )
    screen.update(20)
    assert not screen._frame.controls.is_playing
    assert ReplayControlAction.PLAY in screen.replay_controls.transport_actions(
        screen._frame.controls
    )
    screen.handle_event(click, size)
    assert screen._frame.controls.current_timestamp == 0
    assert screen._frame.controls.is_playing
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_HOME), size)
    assert ReplayControlAction.PLAY in screen.replay_controls.transport_actions(
        screen._frame.controls
    )


def test_screen_renders_all_components_to_a_surface() -> None:
    pygame.font.init()
    screen = RaceReplayScreen(_replay())
    surface = pygame.Surface((1280, 720))

    screen.render(surface)

    assert surface.get_at((0, 0))[:3] == (3, 5, 9)


@pytest.mark.parametrize("playing", [False, True])
@pytest.mark.parametrize("size", [(1280, 720), (1536, 1024), (1920, 1080)])
def test_scrub_updates_race_frame_and_restores_previous_play_state(playing, size):
    screen = RaceReplayScreen(_replay())
    if playing:
        screen.controller.play()
    screen.controller.set_speed(4)
    screen.update(0)
    rect = screen.component_rects(size)["controls"]
    bar = screen.replay_controls.timeline_rect(rect, screen._layout(size)[0])
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bar.center), size
    )
    timestamp = screen.controller.state.current_timestamp
    assert timestamp == pytest.approx(10, abs=0.03)
    assert not screen.controller.state.is_playing
    assert screen._frame.controls.current_timestamp == timestamp
    sample = screen.controller.sample_for_driver("NOR")
    assert sample.timestamp <= timestamp
    assert screen._frame.track.markers[0].x_coordinate == sample.x_coordinate
    screen.update(1)
    assert screen.controller.state.current_timestamp == timestamp
    # Releasing outside the footer must finish this drag, not open driver details.
    result = screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(bar.centerx, 45)), size
    )
    assert result is None
    assert screen.controller.state.is_playing is playing
    assert screen.controller.state.current_speed == 4
    assert not screen.replay_controls.is_scrubbing


def test_drag_to_end_stays_paused_instead_of_restarting():
    screen = RaceReplayScreen(_replay())
    screen.controller.play()
    screen.update(0)
    size = (1280, 720)
    rect = screen.component_rects(size)["controls"]
    bar = screen.replay_controls.timeline_rect(rect, screen._layout(size)[0])
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bar.center), size
    )
    screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP, button=1, pos=(bar.right + 30, bar.centery)
        ),
        size,
    )
    assert screen.controller.state.current_timestamp == 20
    assert not screen.controller.state.is_playing


@pytest.mark.parametrize(
    "event",
    [
        pygame.event.Event(pygame.WINDOWFOCUSLOST),
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
    ],
)
def test_interrupted_drag_is_released_and_remains_paused(event):
    screen = RaceReplayScreen(_replay())
    screen.controller.play()
    screen.update(0)
    size = (1280, 720)
    rect = screen.component_rects(size)["controls"]
    bar = screen.replay_controls.timeline_rect(rect, screen._layout(size)[0])
    screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bar.center), size
    )
    screen.handle_event(event, size)
    assert not screen.replay_controls.is_scrubbing
    assert not screen.controller.state.is_playing
    assert screen._resume_after_scrub is None


def test_keyboard_changes_refresh_visible_frame_without_waiting_for_update():
    screen = RaceReplayScreen(_replay())
    screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT), (1280, 720)
    )
    assert screen._frame.controls.current_timestamp == 5
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_4), (1280, 720))
    assert screen._frame.controls.playback_speed == 4
    screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), (1280, 720)
    )
    assert screen._frame.controls.is_playing
