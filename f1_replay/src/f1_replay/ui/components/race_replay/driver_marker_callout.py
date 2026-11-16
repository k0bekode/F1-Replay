"""Manual-selection callout attached to a driver marker on the track map."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from f1_replay.ui.replay_theme import PRIMARY_TEXT, FontBook


# 
# - track_viewport.py ("from f1_replay.ui.components.race_replay.driver_marker_callout import (")


CALLOUT_FILL = (3, 7, 12)
SELECTED_HALO_INNER_RADIUS = 20
SELECTED_HALO_OUTER_RADIUS = 50
SELECTED_HALO_OUTER_ALPHA = 160
SELECTED_HALO_RING_WIDTH = 28
SELECTED_HALO_RING_COUNT = 3
SELECTED_HALO_PULSE_SPEED = 0.42


@dataclass(frozen=True)
class DriverMarkerCalloutLayout:
    """Resolved geometry for a callout, exposed to keep layout testable."""

    label_rect: pygame.Rect
    leader_points: tuple[tuple[int, int], ...]


class DriverMarkerCallout:
    """Draw a compact code label for a manually selected driver only."""

    def __init__(self, fonts: FontBook, *, marker_radius: int = 7) -> None:
        self._fonts = fonts
        self.marker_radius = marker_radius

    def layout(
        self,
        anchor: tuple[int, int],
        driver_code: str,
        bounds: pygame.Rect,
    ) -> DriverMarkerCalloutLayout:
        """Place the label near ``anchor``, flipping and clamping at the edges."""
        code = driver_code.strip().upper()[:3]
        font = self._fonts.get(max(12, round(bounds.height * 0.034)))
        text_width, text_height = font.size(code)
        label_width = max(52, text_width + 22)
        label_height = max(27, text_height + 10)
        diagonal = max(20, round(min(bounds.width, bounds.height) * 0.06))
        horizontal = max(10, round(diagonal * 0.42))
        inset = max(4, self.marker_radius + 3)

        room_on_right = bounds.right - anchor[0]
        goes_right = room_on_right >= label_width + diagonal + horizontal + inset
        direction = 1 if goes_right else -1

        start = (anchor[0] + direction * inset, anchor[1] - inset)
        elbow = (anchor[0] + direction * diagonal, anchor[1] - diagonal)
        label_top = elbow[1] - label_height // 2
        if goes_right:
            label_left = elbow[0] + horizontal
            join = (label_left, elbow[1])
        else:
            label_left = elbow[0] - horizontal - label_width
            join = (label_left + label_width, elbow[1])

        label_rect = pygame.Rect(label_left, label_top, label_width, label_height)
        label_rect.clamp_ip(bounds.inflate(-8, -8))
        join = (
            label_rect.left if goes_right else label_rect.right,
            min(max(elbow[1], label_rect.top + 4), label_rect.bottom - 4),
        )
        return DriverMarkerCalloutLayout(label_rect, (start, elbow, join))

    def draw(
        self,
        surface: pygame.Surface,
        anchor: tuple[int, int],
        driver_code: str,
        colour: tuple[int, int, int],
        bounds: pygame.Rect,
        *,
        animation_seconds: float = 0.0,
    ) -> DriverMarkerCalloutLayout:
        """Draw the selected marker ring, leader, and code-only label."""
        layout = self.layout(anchor, driver_code, bounds)
        line_width = max(2, round(min(bounds.width, bounds.height) * 0.004))
        self._draw_selected_halo(surface, anchor, colour, animation_seconds)
        pygame.draw.circle(surface, (255, 255, 255), anchor, self.marker_radius + 5, 2)
        pygame.draw.lines(
            surface,
            colour,
            False,
            layout.leader_points,
            width=line_width,
        )

        chamfer = min(7, layout.label_rect.height // 3)
        left = layout.label_rect.left
        right = layout.label_rect.right
        top = layout.label_rect.top
        bottom = layout.label_rect.bottom
        panel_points = (
            (left + chamfer, top),
            (right - chamfer, top),
            (right, top + chamfer),
            (right - chamfer, bottom),
            (left, bottom),
            (left, top + chamfer),
        )
        pygame.draw.polygon(surface, CALLOUT_FILL, panel_points)
        pygame.draw.lines(
            surface,
            colour,
            True,
            panel_points,
            width=max(1, line_width),
        )
        code = driver_code.strip().upper()[:3]
        font = self._fonts.get(max(12, round(bounds.height * 0.034)))
        label = font.render(code, True, PRIMARY_TEXT)
        surface.blit(label, label.get_rect(center=layout.label_rect.center))
        return layout

    @staticmethod
    def selected_halo_rings(
        animation_seconds: float,
        scale: float = 1.0,
    ) -> tuple[tuple[int, int, int], ...]:
        """Return the prototype's repeating radar-band radius, alpha, and width."""
        rings: list[tuple[int, int, int]] = []
        for ring_index in range(SELECTED_HALO_RING_COUNT):
            phase = (
                animation_seconds * SELECTED_HALO_PULSE_SPEED
                + ring_index / SELECTED_HALO_RING_COUNT
            ) % 1.0
            radius = round(
                SELECTED_HALO_INNER_RADIUS
                + (SELECTED_HALO_OUTER_RADIUS - SELECTED_HALO_INNER_RADIUS) * phase
            )
            alpha = round(SELECTED_HALO_OUTER_ALPHA * ((1.0 - phase) ** 1.45))
            rings.append(
                (
                    max(1, round(radius * scale)),
                    alpha,
                    max(1, round(SELECTED_HALO_RING_WIDTH * scale)),
                )
            )
        return tuple(rings)

    def _draw_selected_halo(
        self,
        surface: pygame.Surface,
        anchor: tuple[int, int],
        colour: tuple[int, int, int],
        animation_seconds: float,
        scale: float = 1.0,
    ) -> None:
        maximum_radius = round(
            (SELECTED_HALO_OUTER_RADIUS + SELECTED_HALO_RING_WIDTH) * scale
        )
        halo_size = maximum_radius * 2 + 4
        halo = pygame.Surface((halo_size, halo_size), pygame.SRCALPHA)
        centre = (halo_size // 2, halo_size // 2)
        for radius, alpha, width in sorted(
            self.selected_halo_rings(animation_seconds, scale),
            reverse=True,
        ):
            pygame.draw.circle(halo, (*colour, alpha), centre, radius, width)
        surface.blit(halo, (anchor[0] - centre[0], anchor[1] - centre[1]))

    def draw_selected_halo(
        self,
        surface: pygame.Surface,
        anchor: tuple[int, int],
        colour: tuple[int, int, int],
        animation_seconds: float,
        scale: float = 1.0,
    ) -> None:
        """Draw the prototype radar pulse without its leader or code label."""

        self._draw_selected_halo(surface, anchor, colour, animation_seconds, scale)
