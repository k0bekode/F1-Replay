"""Borderless two-by-two weather panel for Driver View."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.driver_view import SessionState
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE
from f1_replay.ui.replay_theme import FontBook


# 
# - session_rail.py ("from f1_replay.ui.components.driver_view.weather_panel import WeatherPanel")


class WeatherPanel:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self._images: dict[Path, pygame.Surface] = {}
        self._scaled: dict[tuple[Path, int], pygame.Surface] = {}
        self._icons = {
            "AIR": self._asset("track condition/air temp.png"),
            "TRACK": self._asset("track condition/track temp.png"),
            "HUMIDITY": self._asset("track condition/humidity.png"),
            "WIND": self._asset("track condition/wind speed.png"),
        }

    def draw(self, surface, rect, session: SessionState, scale=1.0) -> None:
        padding = max(7, round(13 * scale))
        title_font = self.fonts.get(max(10, round(12 * scale)))
        label_font = self.fonts.get(max(9, round(11 * scale)))
        value_font = self.fonts.get(max(13, round(16 * scale)))
        surface.blit(
            title_font.render("WEATHER", True, MUTED),
            (rect.x + padding, rect.y + padding),
        )
        title_height = title_font.get_height() + max(5, round(8 * scale))
        grid = pygame.Rect(
            rect.x + padding,
            rect.y + padding + title_height,
            max(1, rect.width - padding * 2),
            max(1, rect.height - padding * 2 - title_height),
        )
        measurements = (
            ("AIR", session.air_temperature_c, "°C"),
            ("TRACK", session.track_temperature_c, "°C"),
            ("HUMIDITY", session.humidity_percent, "%"),
            ("WIND", session.wind_speed_kmh, " KM/H"),
        )
        for index, (label, raw, suffix) in enumerate(measurements):
            cell = pygame.Rect(
                grid.x + (index % 2) * grid.width // 2,
                grid.y + (index // 2) * grid.height // 2,
                grid.width // 2,
                grid.height // 2,
            )
            icon = self._icon(self._icons[label], max(18, round(24 * scale)))
            text_x = cell.x
            if icon is not None:
                surface.blit(icon, icon.get_rect(midleft=(cell.x, cell.centery)))
                text_x += icon.get_width() + max(5, round(7 * scale))
            label_image = label_font.render(label, True, MUTED)
            value_image = value_font.render(
                "--" if raw is None else f"{raw:.0f}{suffix}", True, WHITE
            )
            gap = max(1, round(2 * scale))
            top = (
                cell.centery
                - (label_image.get_height() + value_image.get_height() + gap) // 2
            )
            surface.blit(label_image, (text_x, top))
            surface.blit(value_image, (text_x, top + label_image.get_height() + gap))

    @staticmethod
    def _asset(relative_path: str) -> Path | None:
        try:
            return resolve_asset(relative_path)
        except FileNotFoundError:
            return None

    def _icon(self, path: Path | None, size: int) -> pygame.Surface | None:
        if path is None:
            return None
        key = (path, size)
        if key in self._scaled:
            return self._scaled[key]
        try:
            source = self._images.setdefault(path, pygame.image.load(str(path)))
        except (OSError, pygame.error):
            return None
        mask = pygame.mask.from_surface(source)
        icon = pygame.Surface(source.get_size(), pygame.SRCALPHA)
        mask.to_surface(icon, setcolor=WHITE, unsetcolor=(0, 0, 0, 0))
        bounds = icon.get_bounding_rect(min_alpha=10)
        if not bounds.width or not bounds.height:
            return None
        cropped = icon.subsurface(bounds).copy()
        ratio = min(size / cropped.get_width(), size / cropped.get_height())
        result = pygame.transform.smoothscale(
            cropped,
            (
                max(1, round(cropped.get_width() * ratio)),
                max(1, round(cropped.get_height() * ratio)),
            ),
        )
        self._scaled[key] = result
        return result
