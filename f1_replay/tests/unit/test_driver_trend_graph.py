from __future__ import annotations

from itertools import pairwise

import pygame
import pytest

from f1_replay.models.driver_view import (
    DriverIdentity,
    DriverTrendPoint,
    DriverViewFrame,
)
from f1_replay.ui.components.driver_view.trend_graph import DriverTrendGraph


def _frame() -> DriverViewFrame:
    return DriverViewFrame(
        identity=DriverIdentity("VER", "Max Verstappen", "Red Bull Racing"),
        elapsed_seconds=100.0,
        duration_seconds=200.0,
        trend_lap_start=80.0,
    )


def test_graph_modes_expose_lap_recent_and_full_race_bounds() -> None:
    graph = DriverTrendGraph()
    frame = _frame()

    assert graph.time_bounds(frame) == (80.0, 100.0)
    graph.mode = "90S"
    assert graph.time_bounds(frame) == (10.0, 100.0)
    graph.mode = "RACE"
    assert graph.time_bounds(frame) == (0.0, 200.0)


def test_mode_buttons_change_view_without_requesting_a_seek() -> None:
    graph = DriverTrendGraph()
    rect = pygame.Rect(0, 0, 968, 188)
    recent_button = graph._layout(rect, 1.0).buttons[1]

    result = graph.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=recent_button.center,
            button=1,
        ),
        rect,
        _frame(),
    )

    assert result is None
    assert graph.mode == "90S"


def test_graph_clicks_never_seek_into_future_data_and_navigator_is_removed() -> None:
    graph = DriverTrendGraph()
    graph.mode = "RACE"
    rect = pygame.Rect(0, 0, 968, 188)
    layout = graph._layout(rect, 1.0)
    graph.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            pos=(layout.speed.centerx, layout.speed.centery),
            button=1,
        ),
        rect,
        _frame(),
    )

    graph_seek = graph.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=(layout.speed.centerx, layout.speed.centery),
            button=1,
        ),
        rect,
        _frame(),
    )
    assert graph_seek <= 100.0
    assert graph_seek == pytest.approx(100.0, abs=0.2)
    assert not hasattr(layout, "navigator")


def test_mouse_wheel_zooms_around_pointer() -> None:
    graph = DriverTrendGraph()
    graph.mode = "RACE"
    rect = pygame.Rect(0, 0, 968, 188)
    speed = graph._layout(rect, 1.0).speed

    graph.handle_event(
        pygame.event.Event(
            pygame.MOUSEWHEEL,
            pos=speed.center,
            y=1,
        ),
        rect,
        _frame(),
    )

    assert graph.time_bounds(_frame()) == pytest.approx((20.0, 180.0), abs=0.1)


def test_drag_selects_time_range_and_double_click_resets_it() -> None:
    graph = DriverTrendGraph()
    graph.mode = "RACE"
    rect = pygame.Rect(0, 0, 968, 188)
    speed = graph._layout(rect, 1.0).speed
    start = (speed.x + speed.width // 4, speed.centery)
    end = (speed.x + speed.width * 3 // 4, speed.centery)

    graph.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=start, button=1),
        rect,
        _frame(),
    )
    graph.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=end), rect, _frame())
    graph.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=1),
        rect,
        _frame(),
    )

    assert graph.time_bounds(_frame()) == pytest.approx((50.0, 150.0), abs=0.2)

    graph.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=speed.center, button=1),
        rect,
        _frame(),
    )
    graph.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=speed.center,
            button=1,
            clicks=2,
        ),
        rect,
        _frame(),
    )

    assert graph.time_bounds(_frame()) == (0.0, 200.0)


def test_shift_drag_pans_selected_window() -> None:
    graph = DriverTrendGraph()
    graph.mode = "RACE"
    graph._view_bounds = (50.0, 150.0)
    rect = pygame.Rect(0, 0, 968, 188)
    speed = graph._layout(rect, 1.0).speed
    end = (speed.centerx + round(speed.width * 0.1), speed.centery)

    graph.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            pos=speed.center,
            button=1,
            mod=pygame.KMOD_SHIFT,
        ),
        rect,
        _frame(),
    )
    graph.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=end), rect, _frame())
    graph.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=end, button=1),
        rect,
        _frame(),
    )

    assert graph.time_bounds(_frame()) == pytest.approx((40.0, 140.0), abs=0.2)


def test_speed_axis_uses_visible_data_instead_of_fixed_zero_to_350() -> None:
    selected = (
        DriverTrendPoint(speed_kmh=182.0),
        DriverTrendPoint(speed_kmh=311.0),
    )
    comparison = (DriverTrendPoint(speed_kmh=274.0),)

    ticks = DriverTrendGraph._speed_ticks(selected, comparison)

    assert 0.0 < ticks[0] <= 182.0
    assert ticks[-1] >= 311.0
    assert len({right - left for left, right in pairwise(ticks)}) == 1


def test_speed_and_throttle_use_separate_plot_surfaces() -> None:
    layout = DriverTrendGraph()._layout(pygame.Rect(0, 0, 968, 194), 1.0)

    assert layout.speed.bottom < layout.throttle.top


def test_hover_information_and_help_have_equal_space_below_throttle() -> None:
    graph = DriverTrendGraph()
    rect = pygame.Rect(0, 0, 968, 194)
    layout = graph._layout(rect, 1.0)

    readout, help_rect = graph._hover_readout_rects(
        rect, layout, (420, 9), (530, 7), 1.0
    )

    assert readout.top - layout.throttle.bottom == help_rect.top - readout.bottom
    assert help_rect.bottom <= rect.bottom


def test_downsampling_always_preserves_live_endpoint() -> None:
    points = tuple(
        DriverTrendPoint(timestamp=float(index), speed_kmh=float(index))
        for index in range(100)
    )

    result = DriverTrendGraph._downsample(points, pixel_width=5)

    assert result[0] is points[0]
    assert result[-1] is points[-1]
    assert all(left.timestamp < right.timestamp for left, right in pairwise(result))
