"""Reference-style details page for the selected Formula 1 race."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Protocol

import pygame
from PIL import Image

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.importers.race_details import (
    HandmadeRaceDetailsProvider,
    RaceDetailsLoadError,
    RaceSessionDetails,
)
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.back_button import BackButton
from f1_replay.ui.components.video_background import LoopingVideoBackground
from f1_replay.ui.country_flags import CountryFlags
from f1_replay.ui.race_details_data import CircuitPresentation, RaceDetailsData
from f1_replay.ui.svg_images import load_compatible_svg
from f1_replay.ui.track_layouts import TrackLayouts


# 
# - __init__.py ("from f1_replay.ui.screens.race_details import RaceDetailsScreen")
# - app.py ("from f1_replay.ui.screens.race_details import (")


class RaceDetailsAction(str, Enum):
    BACK = "back"
    START_RACE = "start_race"


class RaceDetailsProvider(Protocol):
    def details_for(self, race: RaceSummary) -> RaceSessionDetails: ...


class RaceDetailsScreen:
    """Render race identity, circuit data and replay-entry controls."""

    DESIGN_SIZE = (1672, 941)
    _BACK_RECT = pygame.Rect(39, 815, 190, 58)
    _START_RECT = pygame.Rect(1270, 790, 340, 72)
    _PHOTO_RECT = pygame.Rect(0, 0, 836, 941)
    _DETAILS_PANEL_RECT = pygame.Rect(836, 0, 836, 941)
    _CONTENT_LEFT = 895
    _TRACK_RECT = pygame.Rect(895, 468, 430, 250)

    def __init__(
        self,
        race: RaceSummary,
        *,
        app_settings: AppSettings | None = None,
        background_path: str | Path | None = None,
        font_path: str | Path | None = None,
        logo_path: str | Path | None = None,
        video_path: str | Path | None = None,
        enable_video: bool | None = None,
        details_provider: RaceDetailsProvider | None = None,
    ) -> None:
        self.race = race
        self.circuit: CircuitPresentation = RaceDetailsData.circuit_for(race)
        self.app_settings = app_settings or AppSettings.load()
        self.background_path = self._asset_or_default(background_path, "background.png")
        self.font_path = self._asset_or_default(
            font_path,
            Path("fonts") / "Formula1 Display-Regular.ttf",
        )
        self.logo_path = self._asset_or_default(
            logo_path,
            Path("Logos") / "F1-REPLAY-Logo-White.png",
        )

        self._background = pygame.image.load(str(self.background_path)).convert()
        self._logo = pygame.image.load(str(self.logo_path)).convert_alpha()
        self._photo = self._load_photo()
        self._flag = self._load_flag()
        self.track_asset_path = self._resolve_track_asset()
        self.track_surface = self._load_image_surface(self.track_asset_path)
        self._back_button = BackButton(self.font_path, design_rect=self._BACK_RECT)
        self.start_hovered = False
        self.start_pressed = False
        self.status_message: str | None = None
        self.session_details = RaceSessionDetails(None, None)
        self.details_error: str | None = None

        self.details_provider = details_provider or HandmadeRaceDetailsProvider()
        try:
            self.session_details = self.details_provider.details_for(self.race)
        except RaceDetailsLoadError as error:
            self.details_error = str(error)
        self._closed = False

        self._font_cache: dict[int, pygame.font.Font] = {}
        self._scaled_backgrounds: dict[tuple[int, int], pygame.Surface] = {}
        self._scaled_photo_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._scaled_flag_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._scaled_logo_key: tuple[int, int] | None = None
        self._scaled_logo: pygame.Surface | None = None
        self._scaled_tracks: dict[tuple[int, int], pygame.Surface] = {}
        self._scaled_video_key: tuple[int, tuple[int, int]] | None = None
        self._scaled_video_frame: pygame.Surface | None = None
        self._video: LoopingVideoBackground | None = None
        video_enabled = (
            self.app_settings.video_background if enable_video is None else enable_video
        )
        if video_enabled:
            resolved_video = self._asset_or_default(
                video_path,
                Path("videos") / "Background.mp4",
            )
            self._video = LoopingVideoBackground(resolved_video)

    @staticmethod
    def _asset_or_default(
        supplied: str | Path | None,
        default: str | Path,
    ) -> Path:
        return resolve_asset(default if supplied is None else supplied)

    def update(self, elapsed_seconds: float) -> None:
        if elapsed_seconds < 0:
            raise ValueError("elapsed_seconds must be at least 0")
        if self._video is not None:
            self._video.update(elapsed_seconds)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._video is not None:
            self._video.close()

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> RaceDetailsAction | None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return RaceDetailsAction.BACK
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return RaceDetailsAction.START_RACE

        if event.type == pygame.MOUSEMOTION:
            self._back_button.hovered = self._rect_for(
                self._BACK_RECT, window_size
            ).collidepoint(event.pos)
            self.start_hovered = self._rect_for(
                self._START_RECT, window_size
            ).collidepoint(event.pos)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.start_pressed = self._rect_for(
                self._START_RECT, window_size
            ).collidepoint(event.pos)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self._rect_for(self._BACK_RECT, window_size).collidepoint(event.pos):
                self.start_pressed = False
                return RaceDetailsAction.BACK
            over_start = self._rect_for(self._START_RECT, window_size).collidepoint(
                event.pos
            )
            activated = over_start and self.start_pressed
            self.start_pressed = False
            if activated:
                return RaceDetailsAction.START_RACE
        return None

    def render(self, surface: pygame.Surface) -> None:
        scale, offset_x, offset_y, viewport_size = self._layout(surface.get_size())
        surface.fill((0, 0, 0))
        background = (
            self._scaled_background(viewport_size)
            if self._video is None
            else self._video_frame(viewport_size)
        )
        surface.blit(background, (offset_x, offset_y))
        self._draw_photo_and_details_panel(surface, scale, offset_x, offset_y)
        self._draw_logo(surface, scale, offset_x, offset_y)
        self._draw_content(surface, scale, offset_x, offset_y)
        self._back_button.draw(surface, scale, offset_x, offset_y)

    def _draw_photo_and_details_panel(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        photo_rect = self._scale_rect(self._PHOTO_RECT, scale, offset_x, offset_y)
        if self._photo is not None:
            surface.blit(self._scaled_photo(photo_rect.size), photo_rect)
        details_rect = self._scale_rect(
            self._DETAILS_PANEL_RECT,
            scale,
            offset_x,
            offset_y,
        )
        pygame.draw.rect(surface, (0, 0, 0), details_rect)

    def _scaled_photo(self, size: tuple[int, int]) -> pygame.Surface:
        if size not in self._scaled_photo_cache:
            if self._photo is None:
                raise RuntimeError("Race photo requested while no photo is loaded")
            self._scaled_photo_cache[size] = self._cover(self._photo, size)
        return self._scaled_photo_cache[size]

    def _draw_content(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        self._draw_header(surface, scale, offset_x, offset_y)
        self._draw_metrics(surface, scale, offset_x, offset_y)
        self._draw_description(surface, scale, offset_x, offset_y)
        self._draw_track_panel(surface, scale, offset_x, offset_y)
        self._draw_metadata(surface, scale, offset_x, offset_y)
        self._draw_start_button(surface, scale, offset_x, offset_y)

    def _draw_header(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        flag_rect = self._scale_rect(pygame.Rect(895, 142, 74, 48), scale, ox, oy)
        if self._flag is not None:
            flag = pygame.transform.smoothscale(self._flag, flag_rect.size)
            surface.blit(self._rounded(flag, max(4, round(8 * scale))), flag_rect)

        title_rect = self._scale_rect(pygame.Rect(994, 130, 620, 58), scale, ox, oy)
        self._draw_fitted_text(
            surface,
            self.race.event_name.upper(),
            title_rect,
            35,
            (248, 248, 250),
            scale,
        )
        self._text(
            surface,
            self.circuit.circuit_name,
            (994, 194),
            19,
            (177, 180, 188),
            scale,
            ox,
            oy,
        )

    def _draw_metrics(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        values = (
            ("ROUND", str(self.race.round_number)),
            ("DATE", self.race.event_date.strftime("%d %b %Y")),
            ("SEASON", str(self.race.season)),
            ("CIRCUIT LENGTH", self._length_label()),
        )
        left = 895
        widths = (145, 205, 145, 205)
        for index, ((label, value), width) in enumerate(
            zip(values, widths, strict=True)
        ):
            x = left + sum(widths[:index])
            self._text(surface, label, (x, 260), 14, (158, 160, 168), scale, ox, oy)
            self._text(surface, value, (x, 290), 18, (243, 243, 246), scale, ox, oy)
            if index < len(values) - 1:
                line_x = round(ox + (x + width - 20) * scale)
                pygame.draw.line(
                    surface,
                    (117, 9, 18),
                    (line_x, round(oy + 258 * scale)),
                    (line_x, round(oy + 320 * scale)),
                    max(1, round(scale)),
                )

    def _draw_description(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        description = (
            f"{self.circuit.circuit_name} hosts the {self.race.event_name} in "
            f"{self.race.location}, {self.race.country}. The circuit map below "
            "shows the available sectors, corner numbers and DRS information."
        )
        rect = self._scale_rect(pygame.Rect(895, 355, 716, 72), scale, ox, oy)
        self._draw_wrapped_text(
            surface, description, rect, 15, (179, 181, 188), scale, 2
        )
        pygame.draw.line(
            surface,
            (34, 35, 40),
            (round(ox + 895 * scale), round(oy + 438 * scale)),
            (round(ox + 1610 * scale), round(oy + 438 * scale)),
            max(1, round(scale)),
        )

    def _draw_track_panel(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        rect = self._scale_rect(self._TRACK_RECT, scale, ox, oy)
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(
            panel,
            (3, 4, 7, 170),
            panel.get_rect(),
            border_radius=max(5, round(10 * scale)),
        )
        surface.blit(panel, rect)
        pygame.draw.rect(
            surface,
            (35, 36, 42),
            rect,
            max(1, round(scale)),
            border_radius=max(5, round(10 * scale)),
        )
        track = self.scaled_track_for(
            (
                max(1, rect.width - round(22 * scale)),
                max(1, rect.height - round(22 * scale)),
            )
        )
        if track is not None:
            surface.blit(track, track.get_rect(center=rect.center))
        else:
            self._draw_centred_text(
                surface, "TRACK MAP UNAVAILABLE", rect, 15, (145, 148, 156), scale
            )

    def _draw_metadata(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        items = (
            ("WEATHER", self._weather_label()),
            ("LOCATION", f"{self.race.location}, {self.race.country}"),
            ("FIRST GRAND PRIX", self._optional_number(self.circuit.first_grand_prix)),
            ("NUMBER OF LAPS", self._laps_label()),
        )
        for index, (label, value) in enumerate(items):
            y = 476 + index * 63
            pygame.draw.circle(
                surface,
                (255, 35, 35),
                (round(ox + 1360 * scale), round(oy + (y + 13) * scale)),
                max(2, round(4 * scale)),
            )
            self._text(surface, label, (1380, y), 13, (158, 160, 168), scale, ox, oy)
            value_rect = self._scale_rect(
                pygame.Rect(1380, y + 23, 225, 30), scale, ox, oy
            )
            self._draw_fitted_text(
                surface, value, value_rect, 15, (222, 223, 228), scale
            )

    def _draw_start_button(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        rect = self._scale_rect(self._START_RECT, scale, ox, oy)
        fill = (42, 2, 7, 225) if self.start_pressed else (17, 5, 9, 210)
        if self.start_hovered:
            fill = (55, 4, 10, 235)
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(
            layer, fill, layer.get_rect(), border_radius=max(5, round(8 * scale))
        )
        surface.blit(layer, rect)
        pygame.draw.rect(
            surface,
            (255, 25, 25),
            rect,
            max(1, round(2 * scale)),
            border_radius=max(5, round(8 * scale)),
        )
        self._draw_centred_text(surface, "START RACE", rect, 20, (248, 248, 250), scale)
        arrow_x = rect.right - round(30 * scale)
        arrow_y = rect.centery
        pygame.draw.lines(
            surface,
            (255, 35, 35),
            False,
            [
                (arrow_x - round(8 * scale), arrow_y - round(9 * scale)),
                (arrow_x, arrow_y),
                (arrow_x - round(8 * scale), arrow_y + round(9 * scale)),
            ],
            max(1, round(2 * scale)),
        )
        if self.status_message:
            status_rect = self._scale_rect(
                pygame.Rect(895, 805, 350, 44), scale, ox, oy
            )
            self._draw_fitted_text(
                surface, self.status_message, status_rect, 13, (196, 198, 205), scale
            )

    def _load_photo(self) -> pygame.Surface | None:
        index = RaceDetailsData.photo_index_for(self.race)
        try:
            return pygame.image.load(
                str(
                    resolve_asset(
                        Path("Tracks") / "Cards - UI" / f"Track Image {index}.png"
                    )
                )
            ).convert()
        except (FileNotFoundError, pygame.error):
            return None

    def _load_flag(self) -> pygame.Surface | None:
        flag_path = CountryFlags.asset_for(self.race.country)
        if flag_path is None:
            return None
        try:
            return load_compatible_svg(flag_path)
        except (OSError, pygame.error):
            return None

    def _resolve_track_asset(self) -> Path | None:
        detailed = TrackLayouts.detailed_asset_for_location(self.race.location)
        if detailed is not None:
            try:
                return resolve_asset(detailed)
            except FileNotFoundError:
                pass
        slug = TrackLayouts.slug_for_location(self.race.location)
        if slug is None:
            return None
        generation = TrackLayouts.layout_generation_for_race(
            slug, self.race.season, self.race.event_name
        )
        if generation is None:
            return None
        try:
            return resolve_asset(Path("Tracks") / "white" / f"{slug}-{generation}.svg")
        except FileNotFoundError:
            return None

    @staticmethod
    def _load_image_surface(path: Path | None) -> pygame.Surface | None:
        if path is None:
            return None
        try:
            if path.suffix.casefold() == ".svg":
                return pygame.image.load(str(path)).convert_alpha()
            with Image.open(path) as image:
                rgba = image.convert("RGBA")
                return pygame.image.frombytes(
                    rgba.tobytes(), rgba.size, "RGBA"
                ).convert_alpha()
        except (OSError, pygame.error):
            return None

    def scaled_track_for(self, target_size: tuple[int, int]) -> pygame.Surface | None:
        """Return the selected circuit scaled to fit without cropping."""
        if self.track_surface is None:
            return None
        if target_size in self._scaled_tracks:
            return self._scaled_tracks[target_size]
        factor = min(
            target_size[0] / self.track_surface.get_width(),
            target_size[1] / self.track_surface.get_height(),
        )
        scaled_size = (
            max(1, round(self.track_surface.get_width() * factor)),
            max(1, round(self.track_surface.get_height() * factor)),
        )
        result = pygame.Surface(target_size, pygame.SRCALPHA)
        scaled = pygame.transform.smoothscale(self.track_surface, scaled_size)
        result.blit(scaled, scaled.get_rect(center=result.get_rect().center))
        self._scaled_tracks[target_size] = result
        return result

    def _draw_logo(
        self, surface: pygame.Surface, scale: float, ox: int, oy: int
    ) -> None:
        logo = self._scaled_logo_for(surface.get_size())
        surface.blit(logo, (round(ox + 77.5 * scale), max(0, round(oy + 12.2 * scale))))

    def _scaled_logo_for(self, surface_size: tuple[int, int]) -> pygame.Surface:
        scale, _, _, _ = self._layout(surface_size)
        target_width = max(120, round(278.7 * scale))
        key = (target_width, surface_size[1])
        if self._scaled_logo_key == key and self._scaled_logo is not None:
            return self._scaled_logo
        ratio = self._logo.get_height() / self._logo.get_width()
        self._scaled_logo = pygame.transform.smoothscale(
            self._logo, (target_width, max(1, round(target_width * ratio)))
        ).convert_alpha()
        self._scaled_logo_key = key
        return self._scaled_logo

    def _scaled_background(self, size: tuple[int, int]) -> pygame.Surface:
        if size == self._background.get_size():
            return self._background
        if size not in self._scaled_backgrounds:
            self._scaled_backgrounds[size] = pygame.transform.smoothscale(
                self._background, size
            ).convert()
        return self._scaled_backgrounds[size]

    def _video_frame(self, size: tuple[int, int]) -> pygame.Surface:
        if self._video is None:
            raise RuntimeError("Video frame requested while video is disabled")
        if self._video.frame.get_size() == size:
            return self._video.frame
        key = (self._video.revision, size)
        if key != self._scaled_video_key:
            self._scaled_video_frame = pygame.transform.smoothscale(
                self._video.frame, size
            ).convert()
            self._scaled_video_key = key
        if self._scaled_video_frame is None:
            raise RuntimeError("Unable to scale the race-details video")
        return self._scaled_video_frame

    def _font(self, size: int) -> pygame.font.Font:
        if size not in self._font_cache:
            self._font_cache[size] = pygame.font.Font(str(self.font_path), size)
        return self._font_cache[size]

    def _text(
        self,
        surface: pygame.Surface,
        text: str,
        position: tuple[int, int],
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
        ox: int,
        oy: int,
    ) -> None:
        font = self._font(max(9, round(design_size * scale)))
        surface.blit(
            font.render(text, True, colour),
            (round(ox + position[0] * scale), round(oy + position[1] * scale)),
        )

    def _draw_fitted_text(
        self,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
    ) -> None:
        size = max(9, round(design_size * scale))
        font = self._font(size)
        while size > 9 and font.size(text)[0] > rect.width:
            size -= 1
            font = self._font(size)
        fitted = text
        while fitted and font.size(fitted)[0] > rect.width:
            fitted = fitted[:-1]
        if fitted != text and len(fitted) > 3:
            fitted = fitted[:-3] + "..."
        rendered = font.render(fitted, True, colour)
        surface.blit(rendered, rendered.get_rect(midleft=(rect.left, rect.centery)))

    def _draw_wrapped_text(
        self,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
        max_lines: int,
    ) -> None:
        font = self._font(max(9, round(design_size * scale)))
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if font.size(candidate)[0] <= rect.width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
                if len(lines) == max_lines:
                    break
        if current and len(lines) < max_lines:
            lines.append(current)
        line_height = font.get_linesize()
        for index, line in enumerate(lines):
            surface.blit(
                font.render(line, True, colour),
                (rect.left, rect.top + index * line_height),
            )

    def _draw_centred_text(
        self,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
    ) -> None:
        rendered = self._font(max(9, round(design_size * scale))).render(
            text, True, colour
        )
        surface.blit(rendered, rendered.get_rect(center=rect.center))

    def _length_label(self) -> str:
        return (
            "Not available"
            if self.circuit.length_km is None
            else f"{self.circuit.length_km:.3f} km"
        )

    def _weather_label(self) -> str:
        if self.session_details.weather_summary is not None:
            return self.session_details.weather_summary
        return "Weather unavailable"

    def _laps_label(self) -> str:
        if self.session_details.total_laps is not None:
            return str(self.session_details.total_laps)
        return "Laps unavailable"

    @staticmethod
    def _optional_number(value: int | None) -> str:
        return "Not available" if value is None else str(value)

    def _uses_detailed_track(self) -> bool:
        return (
            self.track_asset_path is not None
            and self.track_asset_path.parent.name == "detailed"
        )

    @staticmethod
    def _cover(source: pygame.Surface, target_size: tuple[int, int]) -> pygame.Surface:
        key_size = target_size
        factor = max(
            key_size[0] / source.get_width(), key_size[1] / source.get_height()
        )
        scaled = pygame.transform.smoothscale(
            source,
            (
                max(1, round(source.get_width() * factor)),
                max(1, round(source.get_height() * factor)),
            ),
        )
        crop = pygame.Rect(0, 0, *key_size)
        crop.center = scaled.get_rect().center
        return scaled.subsurface(crop).copy()

    @staticmethod
    def _rounded(source: pygame.Surface, radius: int) -> pygame.Surface:
        result = source.copy().convert_alpha()
        mask = pygame.Surface(source.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(
            mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius
        )
        result.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return result

    def _rect_for(self, rect: pygame.Rect, window_size: tuple[int, int]) -> pygame.Rect:
        scale, ox, oy, _ = self._layout(window_size)
        return self._scale_rect(rect, scale, ox, oy)

    @staticmethod
    def _scale_rect(rect: pygame.Rect, scale: float, ox: int, oy: int) -> pygame.Rect:
        return pygame.Rect(
            round(ox + rect.x * scale),
            round(oy + rect.y * scale),
            max(1, round(rect.width * scale)),
            max(1, round(rect.height * scale)),
        )

    @classmethod
    def _layout(
        cls, window_size: tuple[int, int]
    ) -> tuple[float, int, int, tuple[int, int]]:
        width, height = window_size
        if width <= 0 or height <= 0:
            raise ValueError("window_size must contain positive dimensions")
        scale = min(width / cls.DESIGN_SIZE[0], height / cls.DESIGN_SIZE[1])
        viewport = (
            max(1, round(cls.DESIGN_SIZE[0] * scale)),
            max(1, round(cls.DESIGN_SIZE[1] * scale)),
        )
        return scale, (width - viewport[0]) // 2, (height - viewport[1]) // 2, viewport
