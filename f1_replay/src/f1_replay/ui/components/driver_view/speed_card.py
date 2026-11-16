"""Live speed card for Driver View."""

from __future__ import annotations

import pygame

from f1_replay.models.driver_view import DriverTelemetry
from f1_replay.ui.components.driver_view.primitives import (
    MUTED,
    RED,
    WHITE,
    panel,
    value,
)
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.speed_card import DriverSpeedCard")


class DriverSpeedCard:
    SPEED_WARNING_KMH = 300.0

    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()

    def draw(self, surface, rect, telemetry: DriverTelemetry, scale=1.0) -> None:
        panel(surface, rect, border=False)
        title = self.fonts.get(round(12 * scale)).render("SPEED", True, MUTED)
        surface.blit(
            title, title.get_rect(midtop=(rect.centerx, rect.y + round(14 * scale)))
        )
        kmh = telemetry.speed_kmh
        colour = RED if kmh is not None and kmh > self.SPEED_WARNING_KMH else WHITE
        kmh_image = self.fonts.get(round(47 * scale)).render(
            value(None if kmh is None else round(kmh)), True, colour
        )
        kmh_unit = self.fonts.get(round(13 * scale)).render("KM/H", True, colour)
        divider_x, left_center, right_center, row_center_y = self.layout(rect, scale)
        self._draw_value_with_unit(
            surface,
            kmh_image,
            kmh_unit,
            (left_center, row_center_y),
            scale,
        )
        pygame.draw.line(
            surface,
            WHITE,
            (divider_x, rect.y + round(45 * scale)),
            (divider_x, rect.bottom - round(15 * scale)),
            max(2, round(3 * scale)),
        )
        mph = None if kmh is None else round(kmh * 0.621371)
        mph_image = self.fonts.get(round(29 * scale)).render(value(mph), True, colour)
        mph_unit = self.fonts.get(round(11 * scale)).render("MPH", True, colour)
        self._draw_value_with_unit(
            surface,
            mph_image,
            mph_unit,
            (right_center, row_center_y),
            scale,
        )

    @staticmethod
    def layout(rect: pygame.Rect, scale: float = 1.0) -> tuple[int, int, int, int]:
        divider_x = rect.centerx
        left_center = (rect.left + divider_x) // 2
        right_center = (divider_x + rect.right) // 2
        row_center_y = rect.y + round(74 * scale)
        return divider_x, left_center, right_center, row_center_y

    @staticmethod
    def _draw_value_with_unit(
        surface, number, unit, baseline, scale
    ) -> tuple[pygame.Rect, pygame.Rect]:
        gap = max(4, round(7 * scale))
        row_width = number.get_width() + gap + unit.get_width()
        left = round(baseline[0] - row_width / 2)
        number_rect = number.get_rect(midleft=(left, baseline[1]))
        unit_rect = unit.get_rect(midleft=(number_rect.right + gap, baseline[1]))
        surface.blit(number, number_rect)
        surface.blit(unit, unit_rect)
        return number_rect, unit_rect
