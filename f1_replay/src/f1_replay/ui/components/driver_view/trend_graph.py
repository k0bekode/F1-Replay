"""Two-panel race telemetry comparison for the detailed Driver View."""

from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
from itertools import pairwise
from math import ceil, floor, log10

import pygame

from f1_replay.models.driver_view import DriverViewFrame
from f1_replay.ui.components.driver_view.primitives import (
    MUTED,
    RED,
    WHITE,
    panel,
)
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.trend_graph import DriverTrendGraph")


class TelemetryColours:
    """Palette dedicated to this component.

    Colours that are part of the app-wide theme (WHITE, MUTED, RED)
    still come from ``primitives`` so this stays in sync with the rest of
    the UI. Only the values that used to be scattered module-level tuples
    live here.
    """

    PANEL = (19, 21, 25)
    GRID = (42, 46, 52)
    GRID_MAJOR = (58, 63, 70)
    COMPARISON = (183, 92, 255)
    THROTTLE = (0, 220, 120)
    DRS = (0, 213, 63)
    PIT = (255, 146, 45)
    ACTIVE_RANGE = (166, 187, 204)


C = TelemetryColours


@dataclass(frozen=True)
class TrendLayout:
    """Typed replacement for the old ``dict`` layout."""

    speed: pygame.Rect
    throttle: pygame.Rect
    buttons: tuple[pygame.Rect, ...]

    @property
    def plots(self) -> pygame.Rect:
        return self.speed.union(self.throttle)


@dataclass(frozen=True)
class TrendView:
    """Everything a draw pass needs, computed once per frame."""

    start: float
    end: float
    selected: tuple
    comparison: tuple
    speed_ticks: tuple
    selected_timestamps: tuple[float, ...]
    comparison_timestamps: tuple[float, ...]

    @property
    def speed_range(self) -> tuple[float, float]:
        return self.speed_ticks[0], self.speed_ticks[-1]


class DriverTrendGraph:
    MODES = (("LAP", "CURRENT LAP"), ("90S", "LAST 90S"), ("RACE", "FULL RACE"))

    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self.mode = "LAP"
        self._view_bounds: tuple[float, float] | None = None
        self._drag_anchor_x: int | None = None
        self._drag_current_x: int | None = None
        self._drag_start_bounds: tuple[float, float] | None = None
        self._drag_mode: str | None = None
        # Reused SRCALPHA surfaces for glow/fill/overlay layers so we are
        # not allocating a new Surface for every frame we draw. Keyed by
        # pixel size; in practice there are only ever two distinct sizes
        # in play (the speed area and the throttle area).
        self._scratch_surfaces: dict[tuple[int, int], pygame.Surface] = {}

    def draw(self, surface, rect, frame: DriverViewFrame, scale=1.0):
        panel(surface, rect, border=False)
        layout = self._layout(rect, scale)
        view = self._build_view(frame, layout)

        self._draw_background(surface, layout)
        self._draw_grid(surface, layout, view, scale)
        self._draw_track_events(surface, layout, frame, view, scale)
        self._draw_telemetry(surface, layout, frame, view)
        self._draw_labels(surface, rect, layout, frame, view, scale)
        self._draw_overlay(surface, rect, layout, frame, view, scale)

    def handle_event(self, event, rect, frame: DriverViewFrame, scale=1.0):
        """Provide Plotly-style range exploration while preserving click-to-seek."""
        layout = self._layout(rect, scale)
        plots = layout.plots
        pos = (
            event.pos
            if hasattr(event, "pos")
            else pygame.mouse.get_pos()
            if pygame.get_init()
            else (-1, -1)
        )

        if event.type == pygame.MOUSEWHEEL and plots.collidepoint(pos):
            start, end = self.time_bounds(frame)
            ratio = (pos[0] - layout.speed.x) / max(1, layout.speed.width)
            focus = start + (end - start) * max(0.0, min(ratio, 1.0))
            factor = 0.8**event.y
            self._view_bounds = self._bounded_window(
                focus - (focus - start) * factor,
                focus + (end - focus) * factor,
                frame,
            )
            return None

        if event.type == pygame.MOUSEBUTTONDOWN and getattr(event, "button", None) in (
            1,
            2,
        ):
            if plots.collidepoint(pos):
                self._drag_anchor_x = pos[0]
                self._drag_current_x = pos[0]
                self._drag_start_bounds = self.time_bounds(frame)
                modifiers = (
                    event.mod
                    if hasattr(event, "mod")
                    else pygame.key.get_mods()
                    if pygame.get_init()
                    else 0
                )
                self._drag_mode = (
                    "pan"
                    if event.button == 2 or bool(modifiers & pygame.KMOD_SHIFT)
                    else "select"
                )
            return None

        if event.type == pygame.MOUSEMOTION and self._drag_anchor_x is not None:
            self._drag_current_x = pos[0]
            if self._drag_mode == "pan" and self._drag_start_bounds is not None:
                start, end = self._drag_start_bounds
                seconds_per_pixel = (end - start) / max(1, layout.speed.width)
                shift = -(pos[0] - self._drag_anchor_x) * seconds_per_pixel
                self._view_bounds = self._bounded_window(
                    start + shift, end + shift, frame
                )
            return None

        if event.type != pygame.MOUSEBUTTONUP or getattr(event, "button", None) not in (
            1,
            2,
        ):
            return None

        if event.button == 1:
            for (mode, _), button in zip(self.MODES, layout.buttons):
                if button.collidepoint(pos):
                    self.mode = mode
                    self.reset_view()
                    return None

        if self._drag_anchor_x is None:
            return None
        anchor = self._drag_anchor_x
        drag_mode = self._drag_mode
        self._clear_drag()
        if getattr(event, "clicks", 1) >= 2:
            self.reset_view()
            return None
        if drag_mode == "pan" or event.button != 1:
            return None
        if abs(pos[0] - anchor) >= round(6 * scale):
            start, end = self.time_bounds(frame)
            x0 = max(layout.speed.x, min(anchor, layout.speed.right))
            x1 = max(layout.speed.x, min(pos[0], layout.speed.right))
            seconds_per_pixel = (end - start) / max(1, layout.speed.width)
            self._view_bounds = self._bounded_window(
                start + (min(x0, x1) - layout.speed.x) * seconds_per_pixel,
                start + (max(x0, x1) - layout.speed.x) * seconds_per_pixel,
                frame,
            )
            return None
        if plots.collidepoint(pos):
            start, end = self.time_bounds(frame)
            ratio = (pos[0] - layout.speed.x) / max(1, layout.speed.width)
            return max(start, min(start + (end - start) * ratio, frame.elapsed_seconds))
        return None

    def time_bounds(self, frame: DriverViewFrame) -> tuple[float, float]:
        if self._view_bounds is not None:
            return self._bounded_window(*self._view_bounds, frame)
        end = max(0.0, frame.elapsed_seconds)
        if self.mode == "RACE":
            return 0.0, max(1.0, frame.duration_seconds)
        if self.mode == "90S":
            return max(0.0, end - 90.0), max(1.0, end)
        return max(0.0, min(frame.trend_lap_start, end)), max(
            frame.trend_lap_start + 1.0, end
        )

    def reset_view(self) -> None:
        self._view_bounds = None
        self._clear_drag()

    def _clear_drag(self) -> None:
        self._drag_anchor_x = None
        self._drag_current_x = None
        self._drag_start_bounds = None
        self._drag_mode = None

    @staticmethod
    def _bounded_window(start, end, frame):
        domain_end = max(1.0, frame.duration_seconds, frame.elapsed_seconds)
        width = max(5.0, min(float(end) - float(start), domain_end))
        start = max(0.0, min(float(start), domain_end - width))
        return start, start + width

    # ------------------------------------------------------------------
    # Layout / view-model construction
    # ------------------------------------------------------------------
    def _layout(self, rect, scale) -> TrendLayout:
        left = rect.x + round(51 * scale)
        right = rect.right - round(112 * scale)
        speed = pygame.Rect(
            left, rect.y + round(39 * scale), right - left, round(64 * scale)
        )
        throttle = pygame.Rect(
            left, rect.y + round(125 * scale), right - left, round(38 * scale)
        )
        button_width, gap = round(76 * scale), round(4 * scale)
        buttons = tuple(
            pygame.Rect(
                rect.right
                - round(10 * scale)
                - (3 - index) * button_width
                - (2 - index) * gap,
                rect.y + round(7 * scale),
                button_width,
                round(20 * scale),
            )
            for index in range(3)
        )
        return TrendLayout(speed=speed, throttle=throttle, buttons=buttons)

    def _build_view(self, frame: DriverViewFrame, layout: TrendLayout) -> TrendView:
        start, end = self.time_bounds(frame)
        selected = self._downsample(
            self._window(frame.trend, start, end), layout.speed.width
        )
        comparison = self._downsample(
            self._window(frame.comparison_trend, start, end), layout.speed.width
        )
        speed_ticks = self._speed_ticks(selected, comparison)
        return TrendView(
            start=start,
            end=end,
            selected=selected,
            comparison=comparison,
            speed_ticks=speed_ticks,
            selected_timestamps=tuple(point.timestamp for point in selected),
            comparison_timestamps=tuple(point.timestamp for point in comparison),
        )

    # ------------------------------------------------------------------
    # Layer 1: background
    # ------------------------------------------------------------------
    def _draw_background(self, surface, layout: TrendLayout):
        # Separate, borderless surfaces make the two telemetry channels read
        # independently without introducing boxes that could be mistaken for
        # lap markers.
        pygame.draw.rect(surface, C.PANEL, layout.speed, border_radius=3)
        pygame.draw.rect(surface, C.PANEL, layout.throttle, border_radius=3)

    def _draw_grid(self, surface, layout: TrendLayout, view: TrendView, scale):
        self._draw_axis_labels(surface, layout.speed, view.speed_ticks, scale)
        self._draw_axis_labels(surface, layout.throttle, (0, 50, 100), scale)

    def _draw_axis_labels(self, surface, area, ticks, scale):
        """Draw scale labels and short ticks, never background grid lines."""
        font = self.fonts.get(round(9 * scale))
        for index, value in enumerate(reversed(ticks)):
            ratio = index / max(1, len(ticks) - 1)
            y = area.y + round(area.height * ratio)
            pygame.draw.line(surface, MUTED, (area.x - 4, y), (area.x, y), 1)
            label = font.render(f"{value:g}", True, MUTED)
            surface.blit(label, label.get_rect(midright=(area.x - 8, y)))

    # ------------------------------------------------------------------
    # Layer 2a: track events (DRS / lap / pit) — drawn under the plotted
    # lines so the telemetry always reads on top of the context markers.
    # ------------------------------------------------------------------
    def _draw_track_events(
        self, surface, layout: TrendLayout, frame, view: TrendView, scale
    ):
        self._draw_drs_regions(
            surface, layout.speed, view.selected, view.start, view.end, scale
        )
        self._draw_lap_and_pit_markers(
            surface, layout, frame, view.start, view.end, scale
        )

    def _draw_drs_regions(self, surface, area, points, start, end, scale):
        if len(points) < 2:
            return
        overlay = self._get_scratch_surface(area.size)
        font = self.fonts.get(round(8 * scale))
        for first, second in pairwise(points):
            if not first.drs_open:
                continue
            x0 = self._time_x(first.timestamp, area, start, end) - area.x
            x1 = self._time_x(second.timestamp, area, start, end) - area.x
            width = max(1, x1 - x0)
            pygame.draw.rect(overlay, (*C.DRS, 45), (x0, 0, width, area.height))
            if width > 30:
                label = font.render("DRS", True, C.DRS)
                overlay.blit(label, label.get_rect(midtop=(x0 + width / 2, 2)))
        surface.blit(overlay, area.topleft)

    def _draw_lap_and_pit_markers(
        self, surface, layout: TrendLayout, frame, start, end, scale
    ):
        areas = (layout.speed, layout.throttle)
        for timestamp, lap_number in frame.trend_lap_markers:
            if not start <= timestamp <= end:
                continue
            x = self._time_x(timestamp, areas[0], start, end)
            major = lap_number % 5 == 0
            pygame.draw.line(
                surface,
                (90, 98, 107) if major else (72, 79, 86),
                (x, areas[0].y),
                (x, areas[1].bottom),
                2 if major else 1,
            )
            if self.mode != "RACE" or major:
                surface.blit(
                    self.fonts.get(round(8 * scale)).render(
                        f"L{lap_number}", True, MUTED
                    ),
                    (x + 3, areas[0].y + 2),
                )
        for timestamp in frame.trend_pit_markers:
            if start <= timestamp <= end:
                x = self._time_x(timestamp, areas[0], start, end)
                pygame.draw.line(
                    surface, C.PIT, (x, areas[0].y), (x, areas[1].bottom), 1
                )

    # ------------------------------------------------------------------
    # Layer 2b: telemetry lines
    # ------------------------------------------------------------------
    def _draw_telemetry(self, surface, layout: TrendLayout, frame, view: TrendView):
        minimum, maximum = view.speed_range

        # Throttle fill goes down first so the line and brake band sit on
        # top of it.
        self._draw_throttle_fill(
            surface, layout.throttle, view.selected, view.start, view.end
        )

        if view.comparison:
            self._plot(
                surface,
                layout.speed,
                view.comparison,
                "speed_kmh",
                minimum,
                maximum,
                C.COMPARISON,
                view.start,
                view.end,
                1,
            )

        # Only the primary driver's speed line gets the glow treatment —
        # it's the dominant signal on the chart; glowing everything would
        # just look noisy.
        self._draw_glow_line(
            surface,
            layout.speed,
            view.selected,
            "speed_kmh",
            minimum,
            maximum,
            frame.identity.team_colour,
            view.start,
            view.end,
        )

        self._plot(
            surface,
            layout.throttle,
            view.selected,
            "throttle_percent",
            0.0,
            100.0,
            C.THROTTLE,
            view.start,
            view.end,
            2,
        )
        self._draw_brake_band(
            surface, layout.throttle, view.selected, view.start, view.end
        )

    @staticmethod
    def _line_segments(area, points, field, minimum, maximum, start, end):
        """Points -> pixel-space polylines, split wherever the field is None."""
        segments = []
        current = []
        for point in points:
            raw = getattr(point, field)
            if raw is None:
                if len(current) > 1:
                    segments.append(current)
                current = []
                continue
            x = DriverTrendGraph._time_x(point.timestamp, area, start, end)
            y = area.bottom - round(
                area.height
                * (max(minimum, min(float(raw), maximum)) - minimum)
                / max(0.001, maximum - minimum)
            )
            current.append((x, y))
        if len(current) > 1:
            segments.append(current)
        return segments

    @staticmethod
    def _plot(
        surface, area, points, field, minimum, maximum, colour, start, end, width
    ):
        for segment in DriverTrendGraph._line_segments(
            area, points, field, minimum, maximum, start, end
        ):
            pygame.draw.lines(surface, colour, False, segment, width)
            pygame.draw.aalines(surface, colour, False, segment)

    def _draw_glow_line(
        self,
        surface,
        area,
        points,
        field,
        minimum,
        maximum,
        colour,
        start,
        end,
        width=2,
    ):
        segments = self._line_segments(
            area, points, field, minimum, maximum, start, end
        )
        if not segments:
            return
        glow = self._get_scratch_surface(area.size)
        for segment in segments:
            local = [(x - area.x, y - area.y) for x, y in segment]
            pygame.draw.lines(glow, (*colour, 35), False, local, 7)
            pygame.draw.lines(glow, (*colour, 70), False, local, 4)
        surface.blit(glow, area.topleft)
        for segment in segments:
            pygame.draw.lines(surface, colour, False, segment, width)
            pygame.draw.aalines(surface, colour, False, segment)

    def _draw_throttle_fill(self, surface, area, points, start, end):
        segments = self._line_segments(
            area, points, "throttle_percent", 0.0, 100.0, start, end
        )
        if not segments:
            return
        overlay = self._get_scratch_surface(area.size)
        for segment in segments:
            local = [(x - area.x, y - area.y) for x, y in segment]
            polygon = local + [(local[-1][0], area.height), (local[0][0], area.height)]
            pygame.draw.polygon(overlay, (*C.THROTTLE, 18), polygon)
        surface.blit(overlay, area.topleft)

    def _draw_brake_band(self, surface, area, points, start, end):
        """Solid band along the bottom of the throttle panel while braking,
        instead of a thin on/off line — braking points should be obvious
        at a glance, not something you have to trace with your eye."""
        if len(points) < 2:
            return
        band_height = max(4, round(area.height * 0.22))
        overlay = self._get_scratch_surface(area.size)
        span_start = None
        for point in (*points, None):
            active = point is not None and point.brake_active
            if active and span_start is None:
                span_start = point.timestamp
            elif not active and span_start is not None:
                span_end = (
                    point.timestamp if point is not None else points[-1].timestamp
                )
                x0 = self._time_x(span_start, area, start, end) - area.x
                x1 = self._time_x(span_end, area, start, end) - area.x
                pygame.draw.rect(
                    overlay,
                    (*RED, 210),
                    (
                        min(x0, x1),
                        area.height - band_height,
                        max(1, abs(x1 - x0)),
                        band_height,
                    ),
                )
                span_start = None
        surface.blit(overlay, area.topleft)

    # ------------------------------------------------------------------
    # Layer 3a: text labels (header, summary, axis/time labels)
    # ------------------------------------------------------------------
    def _draw_labels(
        self, surface, rect, layout: TrendLayout, frame, view: TrendView, scale
    ):
        self._draw_header(surface, rect, layout.buttons, frame, scale)
        control_label = self.fonts.get(round(10 * scale)).render(
            "THROTTLE / BRAKE  ·  %", True, WHITE
        )
        surface.blit(
            control_label,
            # Deliberately fixed: the throttle plot moves independently below
            # its heading, which remains aligned with the Speed heading.
            (rect.x + round(12 * scale), rect.y + round(106 * scale)),
        )
        self._draw_driver_legend(surface, layout, frame, scale)

    def _draw_header(self, surface, rect, buttons, frame, scale):
        font = self.fonts.get(round(9 * scale))
        title = self.fonts.get(round(11 * scale)).render("SPEED  ·  KM/H", True, WHITE)
        title_rect = title.get_rect(
            topleft=(rect.x + round(12 * scale), rect.y + round(8 * scale))
        )
        surface.blit(title, title_rect)
        if any(point.drs_open is not None for point in frame.trend):
            self._legend(
                surface,
                rect.x + round(105 * scale),
                rect.y + round(10 * scale),
                C.DRS,
                "DRS ACTIVE",
                font,
                scale,
                square=True,
            )

        # Text-only range controls keep the graph header light. The selected
        # range takes the current driver's team colour; inactive ranges recede.
        for (mode, label), button in zip(self.MODES, buttons):
            selected = mode == self.mode
            colour = frame.identity.team_colour if selected else MUTED
            image = font.render(label, True, colour)
            surface.blit(image, image.get_rect(center=button.center))

    def _draw_driver_legend(self, surface, layout: TrendLayout, frame, scale):
        """Identify both lines without repeating live speed values."""
        label_font = self.fonts.get(round(8 * scale))
        x = layout.speed.right + round(8 * scale)
        self._legend(
            surface,
            x,
            layout.speed.y + round(16 * scale),
            frame.identity.team_colour,
            f"{frame.identity.code}",
            label_font,
            scale,
        )
        if frame.comparison_identity is None:
            return
        self._legend(
            surface,
            x,
            layout.speed.y + round(38 * scale),
            C.COMPARISON,
            f"P1 · {frame.comparison_identity.code}",
            label_font,
            scale,
        )

    @staticmethod
    def _legend(surface, x, y, colour, label, font, scale, square=False):
        if square:
            pygame.draw.rect(
                surface,
                colour,
                pygame.Rect(x, y + 1, round(7 * scale), round(7 * scale)),
            )
        else:
            pygame.draw.line(
                surface, colour, (x, y + 4), (x + round(9 * scale), y + 4), 2
            )
        surface.blit(
            font.render(label, True, MUTED),
            (x + round(13 * scale), y - round(3 * scale)),
        )

    # ------------------------------------------------------------------
    # Layer 3b: overlay (interaction hint, selection, cursor, tooltip) —
    # always drawn last so it sits on top of everything else.
    # ------------------------------------------------------------------
    def _draw_overlay(
        self, surface, rect, layout: TrendLayout, frame, view: TrendView, scale
    ):
        self._draw_selection(surface, layout)
        self._draw_cursor_and_readout(surface, rect, layout, frame, view, scale)

    def _draw_selection(self, surface, layout: TrendLayout):
        if (
            self._drag_mode != "select"
            or self._drag_anchor_x is None
            or self._drag_current_x is None
        ):
            return
        left = max(
            layout.speed.x,
            min(self._drag_anchor_x, self._drag_current_x),
        )
        right = min(
            layout.speed.right,
            max(self._drag_anchor_x, self._drag_current_x),
        )
        if right <= left:
            return
        selection = pygame.Rect(
            left,
            layout.speed.y,
            right - left,
            layout.throttle.bottom - layout.speed.y,
        )
        overlay = pygame.Surface(selection.size, pygame.SRCALPHA)
        overlay.fill((*C.ACTIVE_RANGE, 38))
        surface.blit(overlay, selection.topleft)
        pygame.draw.rect(surface, C.ACTIVE_RANGE, selection, 1)

    def _draw_cursor_and_readout(
        self, surface, rect, layout: TrendLayout, frame, view: TrendView, scale
    ):
        plots = layout.plots
        mouse = pygame.mouse.get_pos()
        hovering = plots.collidepoint(mouse)
        timestamp = (
            view.start
            + (view.end - view.start)
            * (mouse[0] - layout.speed.x)
            / max(1, layout.speed.width)
            if hovering
            else min(frame.elapsed_seconds, view.end)
        )
        x = self._time_x(timestamp, layout.speed, view.start, view.end)
        pygame.draw.line(
            surface,
            WHITE if hovering else (90, 98, 107),
            (x, layout.speed.y),
            (x, layout.throttle.bottom),
            1,
        )
        if not hovering or not view.selected:
            return

        nearest = self._nearest(view.selected, view.selected_timestamps, timestamp)
        leader = (
            self._nearest(view.comparison, view.comparison_timestamps, timestamp)
            if view.comparison
            else None
        )

        speed_text = (
            "--" if nearest.speed_kmh is None else f"{nearest.speed_kmh:.0f} KM/H"
        )
        throttle_text = (
            "--"
            if nearest.throttle_percent is None
            else f"{nearest.throttle_percent:.0f}%"
        )
        brake_text = "ON" if nearest.brake_active else "—"

        rows = [("SPD", speed_text), ("THR", throttle_text), ("BRK", brake_text)]
        if leader is not None and leader.speed_kmh is not None:
            rows.append(("P1", f"{leader.speed_kmh:.0f} KM/H"))

        font = self.fonts.get(round(8 * scale))
        parts = [
            f"{self._clock(nearest.timestamp)}  ·  LAP {nearest.lap_number or '--'}",
            *(f"{label} {value}" for label, value in rows),
        ]
        readout = font.render("   |   ".join(parts), True, WHITE)
        help_text = self.fonts.get(round(7 * scale)).render(
            "SCROLL TO ZOOM   ·   SHIFT + DRAG TO PAN   ·   DRAG TO SELECT   ·   DOUBLE-CLICK TO RESET",
            True,
            MUTED,
        )
        readout_rect, help_rect = self._hover_readout_rects(
            rect,
            layout,
            readout.get_size(),
            help_text.get_size(),
            scale,
        )
        surface.blit(readout, readout_rect)
        surface.blit(help_text, help_rect)

    @staticmethod
    def _hover_readout_rects(
        rect, layout: TrendLayout, readout_size, help_size, scale
    ) -> tuple[pygame.Rect, pygame.Rect]:
        """Stack hover information below the throttle plot with equal gaps."""
        readout = pygame.Rect((0, 0), readout_size)
        help_rect = pygame.Rect((0, 0), help_size)
        available_gap = (
            rect.bottom - layout.throttle.bottom - readout.height - help_rect.height
        ) // 2
        gap = max(1, min(round(6 * scale), available_gap))
        readout.midtop = (layout.plots.centerx, layout.throttle.bottom + gap)
        help_rect.midtop = (layout.plots.centerx, readout.bottom + gap)
        return readout, help_rect

    # ------------------------------------------------------------------
    # Data helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _window(points, start, end):
        return tuple(point for point in points if start <= point.timestamp <= end)

    @staticmethod
    def _downsample(points, pixel_width):
        """Min/max bucket downsampling.

        We don't need more data points than we have horizontal pixels to
        draw them into, and a full session's telemetry can be orders of
        magnitude larger than that. Naively skipping points (``points[::step]``)
        would risk skipping straight over a sharp braking or acceleration
        spike; keeping the min *and* max speed sample within each bucket
        preserves those peaks instead of averaging or skipping past them.

        Known limitation: buckets are chosen using the speed channel only
        (it's the dominant signal on this chart), so throttle/brake share
        whichever points speed downsampling happened to keep rather than
        being downsampled against their own extremes. Fine for the current
        chart density; if throttle/brake ever need independent fidelity,
        downsample them separately instead of reusing `selected`.
        """
        max_points = max(2, round(pixel_width * 2))
        if len(points) <= max_points:
            return points
        bucket_size = len(points) / max_points
        downsampled = [points[0]]
        for index in range(max_points):
            lo = int(index * bucket_size)
            hi = max(lo + 1, int((index + 1) * bucket_size))
            bucket = points[lo:hi]
            if not bucket:
                continue
            lo_point = min(
                bucket, key=lambda p: p.speed_kmh if p.speed_kmh is not None else 0.0
            )
            hi_point = max(
                bucket, key=lambda p: p.speed_kmh if p.speed_kmh is not None else 0.0
            )
            ordered = (
                (lo_point, hi_point)
                if lo_point.timestamp <= hi_point.timestamp
                else (hi_point, lo_point)
            )
            downsampled.extend(ordered)
        downsampled.append(points[-1])
        # Buckets can select the same sample more than once. Sorting and
        # de-duplicating keeps the polyline monotonic while guaranteeing the
        # exact live endpoint survives downsampling.
        unique = {point.timestamp: point for point in downsampled}
        return tuple(unique[timestamp] for timestamp in sorted(unique))

    @staticmethod
    def _speed_ticks(selected, comparison):
        values = [
            float(point.speed_kmh)
            for point in (*selected, *comparison)
            if point.speed_kmh is not None
        ]
        if not values:
            return (0.0, 100.0, 200.0, 300.0)
        low, high = min(values), max(values)
        span = max(40.0, high - low)
        padded_low = max(0.0, low - span * 0.08)
        padded_high = high + span * 0.08
        rough_step = max(1.0, (padded_high - padded_low) / 4.0)
        magnitude = 10 ** floor(log10(rough_step))
        fraction = rough_step / magnitude
        nice_fraction = (
            1
            if fraction < 1.5
            else 2
            if fraction < 3.5
            else 5
            if fraction < 7.5
            else 10
        )
        step = nice_fraction * magnitude
        axis_low = max(0.0, floor(padded_low / step) * step)
        axis_high = ceil(padded_high / step) * step
        return tuple(
            axis_low + index * step
            for index in range(round((axis_high - axis_low) / step) + 1)
        )

    @staticmethod
    def _last_value(points, field):
        return next(
            (
                getattr(point, field)
                for point in reversed(points)
                if getattr(point, field) is not None
            ),
            None,
        )

    @staticmethod
    def _nearest(points, timestamps, timestamp):
        """`timestamps` is the pre-built parallel list from TrendView —
        callers no longer rebuild it on every call (this used to run a
        full list comprehension on every frame while hovering)."""
        index = bisect_left(timestamps, timestamp)
        candidates = points[max(0, index - 1) : min(len(points), index + 1)]
        return min(candidates, key=lambda point: abs(point.timestamp - timestamp))

    @staticmethod
    def _time_x(timestamp, area, start, end):
        ratio = (timestamp - start) / max(0.001, end - start)
        return area.x + round(area.width * max(0.0, min(ratio, 1.0)))

    @staticmethod
    def _clock(seconds):
        minutes, secs = divmod(max(0, int(seconds)), 60)
        return f"{minutes:02}:{secs:02}"

    def _get_scratch_surface(self, size: tuple[int, int]) -> pygame.Surface:
        """Reused SRCALPHA surface for a given pixel size, cleared on each
        use instead of being reallocated. There are only ever a couple of
        distinct sizes requested per frame (speed area, throttle area), so
        this cache stays small for the component's lifetime."""
        surface = self._scratch_surfaces.get(size)
        if surface is None:
            surface = pygame.Surface(size, pygame.SRCALPHA)
            self._scratch_surfaces[size] = surface
        else:
            surface.fill((0, 0, 0, 0))
        return surface
