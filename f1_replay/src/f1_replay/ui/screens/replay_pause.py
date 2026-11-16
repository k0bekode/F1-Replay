"""Prototype-faithful pause screen shared by driver and track replay views."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite
from pathlib import Path
from typing import ClassVar

import pygame

from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.replay_pause.hero import ReplayPauseHero
from f1_replay.ui.components.replay_pause.menu import (
    PauseMenuAction,
    ReplayPauseMenu,
)
from f1_replay.ui.country_flags import CountryFlags
from f1_replay.ui.replay_theme import FontBook
from f1_replay.ui.svg_images import load_compatible_svg


# 
# - app.py ("from f1_replay.ui.screens.replay_pause import (")
# - replay_pause_context.py ("from f1_replay.ui.screens.replay_pause import (")


class ReplayPauseOrigin(str, Enum):
    DRIVER = "driver"
    TRACK = "track"


class ReplayPauseAction(str, Enum):
    CONTINUE = "continue"
    RESTART = "restart"
    EXIT_MAIN_MENU = "exit_main_menu"


@dataclass(frozen=True)
class ReplayPauseContext:
    """Display-only pause data; no replay controller is owned by this screen."""

    origin: ReplayPauseOrigin
    event_name: str
    circuit_name: str
    current_lap: int
    total_laps: int
    air_temperature_c: float | None = None
    weather_summary: str = "Unavailable"
    track_temperature_c: float | None = None
    track_condition: str = "Unavailable"
    humidity_percent: float | None = None
    wind_speed_kmh: float | None = None
    session_type: str = "Unavailable"
    race_time_seconds: float = 0.0
    date_time_text: str = "Date / time unavailable"
    hero_image_path: Path | None = None
    team_name: str | None = None
    season: int | None = None
    country_name: str = "Not available"
    track_points: tuple[tuple[float, float], ...] = ()
    accent_colour: tuple[int, int, int] = (244, 21, 29)
    driver_code: str = ""

    def __post_init__(self) -> None:
        if not self.event_name.strip() or not self.circuit_name.strip():
            raise ValueError("event_name and circuit_name must not be empty")
        if (
            not isinstance(self.current_lap, int)
            or isinstance(self.current_lap, bool)
            or self.current_lap < 0
        ):
            raise ValueError("current_lap must be a non-negative integer")
        if (
            not isinstance(self.total_laps, int)
            or isinstance(self.total_laps, bool)
            or self.total_laps < 1
        ):
            raise ValueError("total_laps must be a positive integer")
        if self.current_lap > self.total_laps:
            raise ValueError("current_lap must not exceed total_laps")
        for value in (
            self.air_temperature_c,
            self.track_temperature_c,
            self.humidity_percent,
            self.wind_speed_kmh,
        ):
            if value is not None and (isinstance(value, bool) or not isfinite(value)):
                raise ValueError("weather values must be finite numbers or None")
        if (
            isinstance(self.race_time_seconds, bool)
            or not isfinite(self.race_time_seconds)
            or self.race_time_seconds < 0
        ):
            raise ValueError("race_time_seconds must be a finite non-negative number")
        if self.season is not None and (
            not isinstance(self.season, int) or isinstance(self.season, bool)
        ):
            raise ValueError("season must be an integer or None")
        if len(self.accent_colour) != 3 or any(
            not isinstance(channel, int) or not 0 <= channel <= 255
            for channel in self.accent_colour
        ):
            raise ValueError("accent_colour must contain three RGB channels")


@dataclass(frozen=True)
class ReplayPauseResult:
    """Intent returned to the application, tagged with the paused view origin."""

    action: ReplayPauseAction
    origin: ReplayPauseOrigin


class ReplayPauseScreen:
    """Render and operate a pause shell without mutating replay state directly."""

    DESIGN_SIZE = (1672, 941)
    MAIN_PANEL_RECT = pygame.Rect(493, 145, 1150, 577)
    HERO_RECT = pygame.Rect(500, 224, 1135, 495)
    SESSION_STRIP_RECT = pygame.Rect(28, 736, 1615, 154)
    WEATHER_ITEM_SECONDS = 3.5
    WEATHER_FADE_SECONDS = 0.45

    _COPY: ClassVar[dict[PauseMenuAction, tuple[str, str]]] = {
        PauseMenuAction.CONTINUE: (
            "CONTINUE REPLAY",
            "Resume watching the on-going session replay.",
        ),
        PauseMenuAction.RESTART: (
            "RESTART REPLAY",
            "Restart the current replay session from the beginning.",
        ),
        PauseMenuAction.EXIT_MAIN_MENU: (
            "EXIT TO MAIN MENU",
            "Leave the current replay and return to the main menu.",
        ),
    }
    _TEAM_CARS: ClassVar[dict[str, str]] = {
        "alpine": "Alpine A526.png",
        "aston martin": "Aston Martin AMR26.png",
        "audi": "Audi R26.png",
        "cadillac": "Cadillac MAC-26.png",
        "ferrari": "Ferrari SF-26.png",
        "haas": "HAAS VF-26.png",
        "mclaren": "McLaren MCL40.png",
        "mercedes": "Mercedes-AMG F1 W17.png",
        "racing bulls": "Racing Bulls VCARB03.png",
        "red bull": "Red Bull RB22.png",
        "williams": "Williams FW48.png",
    }

    def __init__(self, context: ReplayPauseContext) -> None:
        self.context = context
        self.fonts = FontBook()
        self.menu = ReplayPauseMenu(self.fonts, context.accent_colour)
        self.hero = ReplayPauseHero(self.fonts)
        self._logo = self._load_image("Logos/F1-REPLAY-Logo-White.png")
        self._country_flag = self._load_country_flag(context.country_name)
        self._detail_icons = {
            "race_time": self._load_image("icons/recent.png"),
            "session": self._load_image("icons/trophy.png"),
            "status": self._load_image("icons/flag.png"),
            "date_time": self._load_image("icons/calendar.png"),
            "air": self._load_image("track condition/air temp.png"),
            "track": self._load_image("track condition/track temp.png"),
            "humidity": self._load_image("track condition/humidity.png"),
            "wind": self._load_image("track condition/wind speed.png"),
        }
        self._scaled_detail_icons: dict[tuple[str, int], pygame.Surface] = {}
        self._weather_elapsed = self.WEATHER_FADE_SECONDS

    def update(self, elapsed_seconds: float) -> None:
        self.menu.update(elapsed_seconds)
        self._weather_elapsed += max(0.0, elapsed_seconds)

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> ReplayPauseResult | None:
        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_ESCAPE,
            pygame.K_SPACE,
            pygame.K_p,
        ):
            return ReplayPauseResult(ReplayPauseAction.CONTINUE, self.context.origin)

        scale, offset_x, offset_y = self._layout(window_size)
        action = self.menu.handle_event(event, scale, offset_x, offset_y)
        if action is None:
            return None
        return ReplayPauseResult(ReplayPauseAction(action.value), self.context.origin)

    def render(self, surface: pygame.Surface) -> None:
        surface.fill((1, 4, 8))
        scale, offset_x, offset_y = self._layout(surface.get_size())
        self._draw_brand(surface, scale, offset_x, offset_y)
        self.menu.draw(surface, scale, offset_x, offset_y)
        self._draw_main_panel(surface, scale, offset_x, offset_y)
        self._draw_session_strip(surface, scale, offset_x, offset_y)

    @classmethod
    def component_rects(cls, window_size: tuple[int, int]) -> dict[str, pygame.Rect]:
        scale, offset_x, offset_y = cls._layout(window_size)
        transformed = lambda rect: cls._transform_rect(rect, scale, offset_x, offset_y)
        return {
            "action_rail": transformed(pygame.Rect(34, 195, 432, 434)),
            "main_panel": transformed(cls.MAIN_PANEL_RECT),
            "hero": transformed(cls.HERO_RECT),
            "session_strip": transformed(cls.SESSION_STRIP_RECT),
        }

    def _draw_brand(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        logo_rect = self._transform_rect(
            pygame.Rect(100, 22, 300, 108), scale, offset_x, offset_y
        )
        if self._logo is not None:
            self._blit_contained(surface, self._logo, logo_rect)
        else:
            fallback = self.fonts.get(round(25 * scale)).render(
                "F1 REPLAY", True, (244, 21, 29)
            )
            surface.blit(fallback, fallback.get_rect(center=logo_rect.center))

    def _draw_main_panel(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        panel = self._transform_rect(self.MAIN_PANEL_RECT, scale, offset_x, offset_y)
        title_text, description_text = self._COPY[self.menu.focused_action]
        title = self.fonts.get(round(35 * scale)).render(
            title_text, True, (246, 247, 249)
        )
        description = self.fonts.get(round(19 * scale)).render(
            description_text, True, (217, 214, 211)
        )
        surface.blit(
            title,
            (panel.x + round(35 * scale), panel.y + round(5 * scale)),
        )
        surface.blit(
            description,
            (panel.x + round(35 * scale), panel.y + round(58 * scale)),
        )
        origin_text = self._origin_label()
        if origin_text:
            origin_label = self.fonts.get(round(13 * scale)).render(
                origin_text, True, self.context.accent_colour
            )
            surface.blit(
                origin_label,
                origin_label.get_rect(
                    top=panel.y + round(12 * scale),
                    right=panel.right - round(28 * scale),
                ),
            )
        hero_rect = self._transform_rect(self.HERO_RECT, scale, offset_x, offset_y)
        self.hero.draw(
            surface,
            hero_rect,
            image_path=self._resolved_hero_path(),
            is_driver=self.context.origin is ReplayPauseOrigin.DRIVER,
            track_points=self.context.track_points,
            accent_colour=self.context.accent_colour,
            scale=scale,
        )

    def _draw_session_strip(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        strip = self._transform_rect(self.SESSION_STRIP_RECT, scale, offset_x, offset_y)
        widths = (340, 380, 260, 240, 395)
        x = strip.left
        for width in widths[:-1]:
            x += round(width * scale)
            pygame.draw.line(
                surface,
                (34, 38, 44),
                (x, strip.y + round(28 * scale)),
                (x, strip.bottom - round(28 * scale)),
                max(1, round(scale)),
            )
        self._draw_event_cell(surface, strip, scale)
        location_label, location_value, location_icon, alpha = self._location_display()
        self._draw_text_cell(
            surface,
            strip.x + round(370 * scale),
            strip.y,
            location_label,
            location_value,
            scale,
            icon=location_icon,
            icon_size=42,
            alpha=alpha,
        )
        _, alpha = self._rotation_state()
        self._draw_text_cell(
            surface,
            strip.x + round(750 * scale),
            strip.y,
            "RACE TIME · LEADER",
            self._duration(self.context.race_time_seconds),
            scale,
            icon="race_time",
            icon_size=42,
            alpha=alpha,
        )
        session_label, session_value, session_icon, alpha = self._session_display()
        self._draw_text_cell(
            surface,
            strip.x + round(1010 * scale),
            strip.y,
            session_label,
            session_value,
            scale,
            icon=session_icon,
            icon_size=42,
            alpha=alpha,
        )
        self._draw_weather_cell(surface, strip.x + round(1250 * scale), strip.y, scale)

    def _draw_event_cell(
        self,
        surface: pygame.Surface,
        strip: pygame.Rect,
        scale: float,
    ) -> None:
        flag = pygame.Rect(
            strip.x + round(34 * scale),
            strip.y + round(47 * scale),
            round(84 * scale),
            round(64 * scale),
        )
        if self._country_flag is not None:
            self._blit_contained(surface, self._country_flag, flag)
        else:
            pygame.draw.rect(
                surface, (21, 27, 34), flag, border_radius=max(1, round(3 * scale))
            )
            pygame.draw.rect(
                surface,
                (71, 78, 86),
                flag,
                width=max(1, round(scale)),
                border_radius=max(1, round(3 * scale)),
            )
        event_lines = self._event_lines(self.context.event_name)
        for index, line in enumerate(event_lines):
            name = self.fonts.get(round(23 * scale)).render(line, True, (224, 218, 211))
            surface.blit(
                name,
                (
                    flag.right + round(18 * scale),
                    flag.y + round((4 + index * 30) * scale),
                ),
            )

    def _draw_text_cell(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        label: str,
        value: str,
        scale: float,
        *,
        icon: str | None = None,
        icon_size: int = 30,
        alpha: int = 255,
    ) -> None:
        heading = self.fonts.get(round(15 * scale)).render(label, True, (193, 180, 169))
        text = self.fonts.get(round(21 * scale)).render(value, True, (239, 235, 231))
        heading.set_alpha(alpha)
        text.set_alpha(alpha)
        surface.blit(heading, (x, y + round(31 * scale)))
        text_x = x
        if icon is not None:
            image = self._detail_icon(icon, max(20, round(icon_size * scale)))
            if image is not None:
                image = image.copy()
                image.set_alpha(alpha)
                surface.blit(
                    image,
                    image.get_rect(midleft=(x, y + round(83 * scale))),
                )
                text_x += round((icon_size + 12) * scale)
        surface.blit(text, (text_x, y + round(70 * scale)))

    def _draw_weather_cell(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        scale: float,
    ) -> None:
        key, label, value, alpha = self._weather_display()
        self._draw_text_cell(
            surface,
            x,
            y,
            f"WEATHER · {label}",
            value,
            scale,
            icon=key,
            icon_size=46,
            alpha=alpha,
        )

    def _weather_display(self) -> tuple[str, str, str, int]:
        states = (
            ("air", "AIR", self._temperature(self.context.air_temperature_c)),
            ("track", "TRACK", self._temperature(self.context.track_temperature_c)),
            (
                "humidity",
                "HUMIDITY",
                self._measurement(self.context.humidity_percent, "%"),
            ),
            (
                "wind",
                "WIND",
                self._measurement(self.context.wind_speed_kmh, " KM/H"),
            ),
        )
        index, alpha = self._rotation_state()
        return (*states[index], alpha)

    def _location_display(self) -> tuple[str, str, str | None, int]:
        index, alpha = self._rotation_state()
        if index % 2:
            return (
                "DATE · TIME",
                self.context.date_time_text.upper(),
                "date_time",
                alpha,
            )
        return "LOCATION", self.context.circuit_name.upper(), None, alpha

    def _session_display(self) -> tuple[str, str, str, int]:
        index, alpha = self._rotation_state()
        if index % 2:
            return "STATUS", self.context.track_condition.upper(), "status", alpha
        return "SESSION", self.context.session_type.upper(), "session", alpha

    def _rotation_state(self) -> tuple[int, int]:
        phase = self._weather_elapsed % self.WEATHER_ITEM_SECONDS
        index = int(self._weather_elapsed / self.WEATHER_ITEM_SECONDS) % 4
        fade = self.WEATHER_FADE_SECONDS
        alpha = min(1.0, phase / fade, (self.WEATHER_ITEM_SECONDS - phase) / fade)
        return index, round(255 * max(0.0, alpha))

    def _detail_icon(self, name: str, size: int) -> pygame.Surface | None:
        source = self._detail_icons.get(name)
        if source is None:
            return None
        key = (name, size)
        if key in self._scaled_detail_icons:
            return self._scaled_detail_icons[key]
        scaled = pygame.transform.smoothscale(source, (size, size))
        tinted = pygame.Surface((size, size), pygame.SRCALPHA)
        tinted.fill((239, 235, 231, 255))
        pygame.surfarray.pixels_alpha(tinted)[:] = pygame.surfarray.array_alpha(scaled)
        self._scaled_detail_icons[key] = tinted
        return tinted

    def _resolved_hero_path(self) -> Path | None:
        if self.context.hero_image_path is not None:
            return Path(self.context.hero_image_path)
        if (
            self.context.origin is ReplayPauseOrigin.DRIVER
            and self.context.team_name
            and self.context.season is not None
            and self.context.season >= 2026
        ):
            team = self.context.team_name.casefold()
            for fragment, filename in self._TEAM_CARS.items():
                if fragment in team:
                    try:
                        return resolve_asset(Path("cars") / filename)
                    except FileNotFoundError:
                        return None
        return None

    def _origin_label(self) -> str:
        if self.context.origin is ReplayPauseOrigin.DRIVER:
            suffix = (
                f" · {self.context.driver_code}" if self.context.driver_code else ""
            )
            return f"DRIVER VIEW{suffix}"
        return ""

    @staticmethod
    def _load_country_flag(country_name: str) -> pygame.Surface | None:
        flag_path = CountryFlags.asset_for(country_name)
        if flag_path is None:
            return None
        try:
            return load_compatible_svg(flag_path)
        except (OSError, pygame.error):
            return None

    @staticmethod
    def _temperature(value: float | None) -> str:
        return "--\u00b0C" if value is None else f"{round(value)}\u00b0C"

    @staticmethod
    def _measurement(value: float | None, unit: str) -> str:
        return f"--{unit}" if value is None else f"{round(value)}{unit}"

    @staticmethod
    def _duration(value: float) -> str:
        total_seconds = max(0, round(value))
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    @staticmethod
    def _event_lines(name: str) -> tuple[str, ...]:
        suffix = " Grand Prix"
        if name.endswith(suffix) and len(name) > len(suffix):
            return name[: -len(suffix)], "Grand Prix"
        words = name.split()
        midpoint = max(1, len(words) // 2)
        return (" ".join(words[:midpoint]), " ".join(words[midpoint:]))

    @staticmethod
    def _load_image(relative_path: str) -> pygame.Surface | None:
        try:
            # Keep loading independent of an active display mode so pause
            # assets can be prepared and tested before the window is created.
            return pygame.image.load(str(resolve_asset(relative_path)))
        except (FileNotFoundError, pygame.error):
            return None

    @staticmethod
    def _blit_contained(
        surface: pygame.Surface,
        image: pygame.Surface,
        rect: pygame.Rect,
    ) -> None:
        bounds = image.get_bounding_rect(min_alpha=80)
        if bounds.width and bounds.height:
            image = image.subsurface(bounds)
        factor = min(rect.width / image.get_width(), rect.height / image.get_height())
        size = (
            max(1, round(image.get_width() * factor)),
            max(1, round(image.get_height() * factor)),
        )
        scaled = pygame.transform.smoothscale(image, size)
        surface.blit(scaled, scaled.get_rect(center=rect.center))

    @classmethod
    def _layout(cls, size: tuple[int, int]) -> tuple[float, int, int]:
        scale = min(size[0] / cls.DESIGN_SIZE[0], size[1] / cls.DESIGN_SIZE[1])
        return (
            scale,
            round((size[0] - cls.DESIGN_SIZE[0] * scale) / 2),
            round((size[1] - cls.DESIGN_SIZE[1] * scale) / 2),
        )

    @staticmethod
    def _transform_rect(
        rect: pygame.Rect,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> pygame.Rect:
        return pygame.Rect(
            round(offset_x + rect.x * scale),
            round(offset_y + rect.y * scale),
            max(1, round(rect.width * scale)),
            max(1, round(rect.height * scale)),
        )
