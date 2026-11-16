import os
from dataclasses import replace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.models.replay_page import ReplayControlsFrame
from f1_replay.ui.components.race_replay.controls import (
    ICON_FILES,
    TRANSPORT,
    ReplayControlAction,
    ReplayControls,
    ReplaySeekRequest,
)
from f1_replay.ui.components.race_replay.qualifying_timeline import (
    QualifyingTimeline,
)


@pytest.fixture
def controls_frame() -> ReplayControlsFrame:
    return ReplayControlsFrame(
        current_timestamp=65.0,
        duration_seconds=3600.0,
        playback_speed=1.0,
        is_playing=True,
    )


def test_each_control_has_an_independent_hit_target(controls_frame) -> None:
    controls = ReplayControls()
    rect = pygame.Rect(0, 0, 900, 110)
    regions = controls.action_rects(rect, controls_frame)

    assert set(regions) == set(ReplayControlAction) - {ReplayControlAction.PLAY}
    assert all(
        not first.colliderect(second)
        for index, first in enumerate(regions.values())
        for second in list(regions.values())[index + 1 :]
    )


@pytest.mark.parametrize("action", list(ReplayControlAction))
def test_pointer_release_returns_semantic_action(controls_frame, action) -> None:
    controls_frame = replace(
        controls_frame, is_playing=action is not ReplayControlAction.PLAY
    )
    controls = ReplayControls()
    rect = pygame.Rect(0, 0, 900, 110)
    target = controls.action_rects(rect, controls_frame)[action]
    event = pygame.event.Event(
        pygame.MOUSEBUTTONUP,
        {"button": 1, "pos": target.center},
    )

    assert controls.handle_event(event, rect, controls_frame) is action


def test_non_primary_pointer_event_is_ignored(controls_frame) -> None:
    controls = ReplayControls()
    rect = pygame.Rect(0, 0, 900, 110)
    event = pygame.event.Event(pygame.MOUSEBUTTONUP, {"button": 3, "pos": (20, 80)})

    assert controls.handle_event(event, rect, controls_frame) is None


def test_speed_actions_expose_their_requested_value() -> None:
    assert ReplayControlAction.SET_SPEED_0_5.playback_speed == 0.5
    assert ReplayControlAction.SET_SPEED_1.playback_speed == 1.0
    assert ReplayControlAction.SET_SPEED_2.playback_speed == 2.0
    assert ReplayControlAction.SET_SPEED_4.playback_speed == 4.0
    assert ReplayControlAction.RESET.playback_speed is None


def test_controls_draw_current_timeline_and_button_state(controls_frame) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((900, 110), pygame.SRCALPHA)
    controls = ReplayControls()

    controls.draw(surface, surface.get_rect(), controls_frame)

    assert surface.get_bounding_rect().width > 0
    assert surface.get_at((surface.get_width() // 2, 0)).a == 0
    assert ReplayControls._format_time(3661.9) == "01:01:01"
    assert ReplayControls._format_time(1967.125) == "00:32:47"
    pygame.quit()


@pytest.mark.parametrize("scale", [0.625, 0.703125, 1.0, 1.25])
def test_transport_icons_and_targets_fit_the_footer(controls_frame, scale):
    controls = ReplayControls()
    rect = pygame.Rect(25, 30, round(1210 * scale), round(154 * scale))
    regions = controls.action_rects(rect, controls_frame, scale)
    for action, target in regions.items():
        assert rect.contains(target)
        if action in TRANSPORT:
            assert target.contains(controls.transport_icon_rect(target, scale))
    assert all(
        not first.colliderect(second)
        for index, first in enumerate(regions.values())
        for second in list(regions.values())[index + 1 :]
    )


def test_short_footer_icons_do_not_extend_outside_hit_targets(controls_frame):
    controls = ReplayControls()
    rect = pygame.Rect(0, 0, 900, 110)
    for action, target in controls.action_rects(rect, controls_frame).items():
        assert rect.contains(target)
        if action in TRANSPORT:
            assert target.contains(controls.transport_icon_rect(target))


def test_supplied_pngs_are_loaded_once_and_cached_without_generated_symbols(
    monkeypatch, controls_frame
):
    pygame.font.init()
    calls = []
    real_load = pygame.image.load

    def load(path):
        calls.append(path)
        return real_load(path)

    def unexpected(*args, **kwargs):
        raise AssertionError("transport symbols must come from supplied PNGs")

    monkeypatch.setattr(pygame.image, "load", load)
    monkeypatch.setattr(pygame.draw, "polygon", unexpected)
    monkeypatch.setattr(pygame.draw, "arc", unexpected)
    controls = ReplayControls()
    surface = pygame.Surface((1210, 154), pygame.SRCALPHA)
    controls.draw(surface, surface.get_rect(), controls_frame)
    controls.draw(
        surface, surface.get_rect(), replace(controls_frame, is_playing=False)
    )
    controls.draw(surface, surface.get_rect(), controls_frame)
    assert len(calls) == 5
    assert {os.path.basename(p) for p in calls} == set(ICON_FILES.values())
    for action in TRANSPORT:
        icon = controls._icon_for(action, 32)
        assert icon is controls._icon_for(action, 32)
        assert icon.get_bounding_rect().width > 0
        assert max(icon.get_size()) == 32


def test_missing_icons_keep_labelled_buttons_functional(monkeypatch, controls_frame):
    pygame.font.init()
    calls = []

    def unavailable(path):
        calls.append(path)
        raise FileNotFoundError(path)

    monkeypatch.setattr(
        "f1_replay.ui.components.race_replay.controls.resolve_asset", unavailable
    )
    controls = ReplayControls()
    surface = pygame.Surface((1210, 154), pygame.SRCALPHA)
    for playing in (True, False, True):
        controls.draw(
            surface, surface.get_rect(), replace(controls_frame, is_playing=playing)
        )
    assert len(calls) == 5
    assert all(source is None for source in controls._icon_sources.values())
    controls_frame = replace(controls_frame, is_playing=False)
    target = controls.action_rects(surface.get_rect(), controls_frame)[
        ReplayControlAction.PLAY
    ]
    assert (
        controls.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=target.center),
            surface.get_rect(),
            controls_frame,
        )
        is ReplayControlAction.PLAY
    )


def test_timeline_drag_seeks_and_clamps_outside_bar(controls_frame):
    controls = ReplayControls()
    rect = pygame.Rect(50, 100, 900, 110)
    bar = controls.timeline_rect(rect)
    result = controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=bar.midleft),
        rect,
        controls_frame,
    )
    assert result == ReplaySeekRequest(0)
    assert controls.is_scrubbing
    result = controls.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=(bar.right + 100, 0)),
        rect,
        controls_frame,
    )
    assert result == ReplaySeekRequest(3600)
    result = controls.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(bar.left - 100, 0)),
        rect,
        controls_frame,
    )
    assert result == ReplaySeekRequest(0, finished=True)
    assert not controls.is_scrubbing


def test_qualifying_timeline_is_three_unlabelled_pills_with_linear_seeking(
    controls_frame,
):
    controls = ReplayControls()
    rect = pygame.Rect(50, 100, 900, 110)
    qualifying = replace(
        controls_frame,
        duration_seconds=100.0,
        current_timestamp=45.0,
        timeline_sections=((0.0, 30.0), (35.0, 65.0), (72.0, 100.0)),
    )
    timeline = controls.timeline_rect(rect)
    segments = QualifyingTimeline.segment_rects(timeline, qualifying)

    assert len(segments) == 3
    assert segments[0].right < segments[1].left
    assert segments[1].right < segments[2].left
    midpoint = segments[1].centerx
    result = controls.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=(midpoint, timeline.centery)
        ),
        rect,
        qualifying,
    )
    assert isinstance(result, ReplaySeekRequest)
    assert result.timestamp == pytest.approx(50.0, abs=0.2)

    left_gap = segments[0].right
    right_gap = segments[1].left - 1
    assert QualifyingTimeline.seek_time(left_gap, timeline, qualifying) == 30.0
    assert QualifyingTimeline.seek_time(right_gap, timeline, qualifying) == 35.0


def test_race_timeline_remains_one_unsegmented_track(controls_frame):
    timeline = ReplayControls.timeline_rect(pygame.Rect(0, 0, 900, 110))
    assert QualifyingTimeline.segment_rects(timeline, controls_frame) == ()


def test_zero_duration_cannot_start_a_drag(controls_frame):
    controls = ReplayControls()
    rect = pygame.Rect(0, 0, 900, 110)
    result = controls.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=controls.timeline_rect(rect).center
        ),
        rect,
        replace(controls_frame, current_timestamp=0, duration_seconds=0),
    )
    assert result is None
    assert not controls.is_scrubbing


@pytest.mark.parametrize("duration", [-1, float("nan"), float("inf")])
def test_invalid_duration_is_rejected_before_reaching_controls(
    controls_frame, duration
):
    with pytest.raises(ValueError):
        replace(controls_frame, current_timestamp=0, duration_seconds=duration)


def test_timeline_handle_is_visible_at_timestamp_zero(controls_frame):
    from f1_replay.ui.replay_theme import ACCENT_RED

    pygame.font.init()
    controls = ReplayControls()
    surface = pygame.Surface((900, 110))
    controls.draw(
        surface, surface.get_rect(), replace(controls_frame, current_timestamp=0)
    )
    bar = controls.timeline_rect(surface.get_rect())
    assert surface.get_at(bar.midleft)[:3] == ACCENT_RED


def test_play_pause_share_one_fixed_target_and_only_show_next_action(controls_frame):
    controls = ReplayControls()
    rect = pygame.Rect(0, 0, 900, 110)
    playing = controls.action_rects(rect, controls_frame)
    paused = controls.action_rects(rect, replace(controls_frame, is_playing=False))
    assert len(playing) == len(paused) == 8
    assert ReplayControlAction.PLAY not in playing
    assert ReplayControlAction.PAUSE not in paused
    assert playing[ReplayControlAction.PAUSE] == paused[ReplayControlAction.PLAY]
    assert len(controls.transport_actions(controls_frame)) == 4


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "00:00:00"),
        (59.9999, "00:00:59"),
        (60, "00:01:00"),
        (3599.9999, "00:59:59"),
        (3600, "01:00:00"),
        (4354.567, "01:12:34"),
    ],
)
def test_footer_clocks_use_whole_seconds_and_always_include_hours(seconds, expected):
    assert ReplayControls._format_time(seconds) == expected
