"""Race, weather and session-best information for the replay right rail."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_page import SessionInformationFrame
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.replay_theme import (
    BORDER,
    MUTED_TEXT,
    PRIMARY_TEXT,
    SECONDARY_TEXT,
    FontBook,
)


# 
# - race_replay.py ("from f1_replay.ui.components.race_replay.session_information import (")


_WEATHER_ASSETS = {
    "AIR": Path("track condition") / "air temp.png",
    "TRACK": Path("track condition") / "track temp.png",
    "HUMIDITY": Path("track condition") / "humidity.png",
    "WIND": Path("track condition") / "wind speed.png",
}
_SECTOR_LABEL_COLOURS = ((236, 22, 31), (45, 146, 255), (255, 218, 0))
_FASTEST_LAP_COLOUR = (200, 97, 255)


class SessionInformation:
    """Render useful session data without duplicating the replay controls."""

    def __init__(self, fonts: FontBook | None = None) -> None:
        self._fonts = fonts or FontBook()
        self._source_icons: dict[Path, pygame.Surface] = {}
        self._scaled_icons: dict[tuple[Path, int], pygame.Surface] = {}

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SessionInformationFrame,
        scale: float = 1.0,
    ) -> None:
        if rect.width <= 0 or rect.height <= 0:
            return
        scale = max(0.25, float(scale))
        previous_clip = surface.get_clip()
        surface.set_clip(previous_clip.clip(rect))
        try:
            self._draw_content(surface, rect, frame, scale)
        finally:
            surface.set_clip(previous_clip)

    def _draw_content(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SessionInformationFrame,
        scale: float,
    ) -> None:
        padding = max(7, round(13 * scale))
        gap = max(5, round(9 * scale))
        left = rect.x + padding
        right = rect.right - padding
        weather_height = max(112, round(155 * scale))
        minimum_identity_height = 4 * max(32, round(38 * scale))
        maximum_sector_height = max(
            120,
            rect.height
            - padding * 2
            - weather_height
            - gap * 2
            - minimum_identity_height,
        )
        sector_height = min(
            max(154, round(200 * scale)),
            maximum_sector_height,
        )
        identity_space = max(
            0,
            rect.height - padding * 2 - sector_height - weather_height - gap * 2,
        )
        identity_row_height = max(32, identity_space // 4)

        identity_rows = (
            ("RACE", frame.race_name),
            ("CIRCUIT", frame.circuit_name),
            ("DATE / TIME", frame.date_time_text),
            ("SESSION", frame.session_type),
        )
        y = rect.y + padding
        for label, value in identity_rows:
            self._draw_identity_row(
                surface,
                pygame.Rect(left, y, max(1, right - left), identity_row_height),
                label,
                value,
                scale,
            )
            y += identity_row_height

        weather_rect = pygame.Rect(rect.x, y + gap, rect.width, weather_height)
        self._draw_weather(surface, weather_rect, frame, scale)
        sector_rect = pygame.Rect(
            rect.x,
            rect.bottom - sector_height,
            rect.width,
            sector_height,
        )
        self._draw_sector_block(surface, sector_rect, frame, scale)

    def _draw_identity_row(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label_text: str,
        value_text: str,
        scale: float,
    ) -> None:
        label_font = self._fonts.get(max(10, round(12 * scale)))
        value_font = self._fonts.get(max(14, round(18 * scale)))
        label = label_font.render(label_text, True, MUTED_TEXT)
        value = value_font.render(
            self._ellipsize(
                value_font,
                self._available_text(value_text),
                rect.width,
            ),
            True,
            PRIMARY_TEXT,
        )
        row_gap = max(2, round(4 * scale))
        content_height = label.get_height() + value.get_height() + row_gap
        top = rect.centery - content_height // 2
        surface.blit(label, (rect.x, top))
        surface.blit(value, (rect.x, top + label.get_height() + row_gap))
        pygame.draw.line(
            surface, BORDER, (rect.x, rect.bottom - 1), (rect.right, rect.bottom - 1)
        )

    def _draw_weather(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SessionInformationFrame,
        scale: float,
    ) -> None:
        padding = max(7, round(13 * scale))
        title_font = self._fonts.get(max(10, round(12 * scale)))
        label_font = self._fonts.get(max(9, round(11 * scale)))
        value_font = self._fonts.get(max(13, round(16 * scale)))
        surface.blit(
            title_font.render("WEATHER", True, SECONDARY_TEXT),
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
            ("AIR", self._temperature(frame.air_temperature_c)),
            ("TRACK", self._temperature(frame.track_temperature_c)),
            ("HUMIDITY", self._measurement(frame.humidity_percent, "%")),
            ("WIND", self._measurement(frame.wind_speed_kmh, " KM/H")),
        )
        for index, (label_text, value_text) in enumerate(measurements):
            column = index % 2
            row = index // 2
            cell = pygame.Rect(
                grid.x + column * grid.width // 2,
                grid.y + row * grid.height // 2,
                grid.width // 2,
                grid.height // 2,
            )
            icon_size = max(18, round(24 * scale))
            icon = self._load_weather_icon(label_text, icon_size)
            text_x = cell.x
            if icon is not None:
                surface.blit(icon, icon.get_rect(midleft=(cell.x, cell.centery)))
                text_x += icon.get_width() + max(5, round(7 * scale))
            label = label_font.render(label_text, True, MUTED_TEXT)
            value = value_font.render(value_text, True, PRIMARY_TEXT)
            item_gap = max(1, round(2 * scale))
            total_height = label.get_height() + value.get_height() + item_gap
            top = cell.centery - total_height // 2
            surface.blit(label, (text_x, top))
            surface.blit(value, (text_x, top + label.get_height() + item_gap))

    def _draw_sector_block(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SessionInformationFrame,
        scale: float,
    ) -> None:
        radius = max(4, round(7 * scale))
        pygame.draw.rect(
            surface,
            BORDER,
            rect,
            width=max(1, round(scale)),
            border_radius=radius,
        )
        padding = max(8, round(12 * scale))
        heading_font = self._fonts.get(max(11, round(13 * scale)))
        value_font = self._fonts.get(max(13, round(16 * scale)))
        surface.blit(
            heading_font.render("SESSION BEST SECTORS", True, SECONDARY_TEXT),
            (rect.x + padding, rect.y + padding),
        )
        rows = (
            ("S1", frame.sector_1_driver_code, frame.sector_1_seconds, frame.sector_1_driver_colour),
            ("S2", frame.sector_2_driver_code, frame.sector_2_seconds, frame.sector_2_driver_colour),
            ("S3", frame.sector_3_driver_code, frame.sector_3_seconds, frame.sector_3_driver_colour),
        )
        row_height = max(24, round(29 * scale))
        y = rect.y + padding + heading_font.get_height() + max(5, round(7 * scale))
        for index, (label_text, driver_code, value, driver_colour) in enumerate(rows):
            label = value_font.render(label_text, True, _SECTOR_LABEL_COLOURS[index])
            driver = value_font.render(driver_code or "—", True, driver_colour)
            timing = value_font.render(self._format_lap_time(value), True, PRIMARY_TEXT)
            surface.blit(label, (rect.x + padding, y))
            surface.blit(driver, driver.get_rect(centerx=rect.centerx, top=y))
            surface.blit(timing, timing.get_rect(right=rect.right - padding, top=y))
            y += row_height
        pygame.draw.line(
            surface, BORDER, (rect.x + padding, y), (rect.right - padding, y)
        )
        y += max(12, round(15 * scale))
        best_label = value_font.render("FASTEST LAP", True, _FASTEST_LAP_COLOUR)
        best_driver = value_font.render(
            frame.best_lap_driver_code or "—", True, frame.best_lap_driver_colour
        )
        best_time = value_font.render(
            self._format_lap_time(frame.best_lap_seconds), True, PRIMARY_TEXT
        )
        surface.blit(best_label, (rect.x + padding, y))
        surface.blit(best_driver, best_driver.get_rect(centerx=rect.centerx, top=y))
        surface.blit(best_time, best_time.get_rect(right=rect.right - padding, top=y))

    def _load_weather_icon(
        self, measurement: str, maximum_size: int
    ) -> pygame.Surface | None:
        relative_path = _WEATHER_ASSETS.get(measurement)
        if relative_path is None:
            return None
        try:
            path = resolve_asset(relative_path)
        except FileNotFoundError:
            return None
        key = (path, maximum_size)
        if key in self._scaled_icons:
            return self._scaled_icons[key]
        try:
            source = self._source_icons.get(path)
            if source is None:
                loaded = pygame.image.load(str(path)).convert_alpha()
                bounds = loaded.get_bounding_rect(min_alpha=10)
                source = loaded.subsurface(bounds).copy() if bounds.width else loaded
                mask = pygame.mask.from_surface(source)
                source = mask.to_surface(
                    setcolor=(*SECONDARY_TEXT, 255),
                    unsetcolor=(0, 0, 0, 0),
                ).convert_alpha()
                self._source_icons[path] = source
            ratio = min(
                maximum_size / source.get_width(),
                maximum_size / source.get_height(),
            )
            size = (
                max(1, round(source.get_width() * ratio)),
                max(1, round(source.get_height() * ratio)),
            )
            result = pygame.transform.smoothscale(source, size)
        except (FileNotFoundError, pygame.error, ValueError):
            return None
        self._scaled_icons[key] = result
        return result

    @staticmethod
    def _temperature(value: float | None) -> str:
        return "—" if value is None else f"{SessionInformation._number(value)}°C"

    @staticmethod
    def _measurement(value: float | None, suffix: str) -> str:
        return "—" if value is None else f"{SessionInformation._number(value)}{suffix}"

    @staticmethod
    def _number(value: float) -> str:
        return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"

    @staticmethod
    def _format_lap_time(value: float | None) -> str:
        if value is None:
            return "—"
        minutes = int(value // 60)
        seconds = value - minutes * 60
        return f"{minutes}:{seconds:06.3f}" if minutes else f"{seconds:.3f}"

    @staticmethod
    def _ellipsize(font: pygame.font.Font, text: str, maximum_width: int) -> str:
        if font.size(text)[0] <= maximum_width:
            return text
        shortened = text
        while shortened and font.size(f"{shortened}...")[0] > maximum_width:
            shortened = shortened[:-1]
        return f"{shortened}..." if shortened else ""

    @staticmethod
    def _available_text(value: str) -> str:
        stripped = value.strip()
        return stripped if stripped else "Not available"
