"""Broadcast-style Timing Tower shared by preview and Race Replay."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_page import (
    DriverBadgeKind,
    TimingTowerFrame,
    TimingTowerRowFrame,
)
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.race_replay.qualifying_timing_tower import (
    QualifyingTimingTower,
)
from f1_replay.ui.components.race_replay.race_timing_tower import RaceTimingTower
from f1_replay.ui.components.race_replay.sector_progress_pills import (
    SectorProgressPills,
)
from f1_replay.ui.components.race_replay.sprint_timing_tower import SprintTimingTower
from f1_replay.ui.components.race_replay.timing_tower_driver_badge import (
    TimingTowerBadgeAnimator,
    TimingTowerDriverBadge,
)
from f1_replay.ui.components.race_replay.timing_tower_mode import status_or_interval
from f1_replay.ui.components.race_replay.timing_tower_position_marker import (
    TimingTowerPositionMarker,
)
from f1_replay.ui.replay_theme import FontBook


# 
# - race_replay.py ("from f1_replay.ui.components.race_replay.timing_tower import TimingTower")
# - timing_tower_preview.py ("from f1_replay.ui.components.race_replay.timing_tower import TimingTower")


_DESIGN_WIDTH = 273.0
_BACKGROUND = (8, 12, 18)
_BORDER = (220, 224, 230)
_TEXT = (245, 245, 245)
_TIMING_TEXT = (218, 220, 224)
_FASTEST_LAP_TEXT = (200, 97, 255)
_MUTED = (127, 133, 143)
_SELECTED_BLUE = (25, 99, 210)

_TEAM_ASSET_NAMES = {
    "alpine": "Alpine",
    "aston martin": "Aston Martin",
    "aston martin aramco": "Aston Martin",
    "audi": "Audi",
    "cadillac": "Cadillac",
    "ferrari": "Ferrari",
    "haas": "Haas",
    "haas f1 team": "Haas",
    "mclaren": "McLaren",
    "mercedes": "Mercedes",
    "mercedes-amg petronas": "Mercedes",
    "racing bulls": "Racing Bulls",
    "red bull": "Red Bull",
    "red bull racing": "Red Bull",
    "stake": "Stake",
    "sauber": "Stake",
    "kick sauber": "Stake",
    "williams": "Williams",
    "williams racing": "Williams",
}
_TEAM_LOGO_SIZES = {
    "Alpine": (31, 22),
    "Aston Martin": (36, 18),
    "Audi": (32, 18),
    "Cadillac": (31, 18),
    "Ferrari": (16, 22),
    "Haas": (28, 24),
    "McLaren": (29, 18),
    "Mercedes": (22, 22),
    "Racing Bulls": (28, 23),
    "Red Bull": (36, 18),
    "Stake": (17, 20),
    "Williams": (26, 20),
}
_TYRE_CODES = {
    "S": ("S", (176, 0, 0)),
    "SOFT": ("S", (176, 0, 0)),
    "M": ("M", (255, 219, 92)),
    "MEDIUM": ("M", (255, 219, 92)),
    "H": ("H", (230, 230, 230)),
    "HARD": ("H", (230, 230, 230)),
    "I": ("I", (40, 198, 90)),
    "INTER": ("I", (40, 198, 90)),
    "INTERMEDIATE": ("I", (40, 198, 90)),
    "W": ("W", (47, 125, 255)),
    "WET": ("W", (47, 125, 255)),
    "FULL WET": ("W", (47, 125, 255)),
}
_INFO_ICON_NAMES = {
    "P": "Pit - timeing_tower.png",
    "PIT": "Pit - timeing_tower.png",
    "FASTEST": "Fastest Lap - timeing_tower.png",
    "FASTEST LAP": "Fastest Lap - timeing_tower.png",
    "FLAG": "Flag - timing_tower_old.png",
    "FINISHED": "Flag - timing_tower_old.png",
    "CHEQUERED": "Flag - timing_tower_old.png",
    "INVESTIGATION": "Investigation - timeing_tower.png",
}
_SECTOR_COLOURS = {
    "OVERALL_BEST": (191, 82, 255),
    "PURPLE": (191, 82, 255),
    "PERSONAL_BEST": (38, 202, 101),
    "GREEN": (38, 202, 101),
    "NORMAL": (255, 216, 77),
    "YELLOW": (255, 216, 77),
    "MATCHED": (238, 238, 238),
    "WHITE": (238, 238, 238),
    "RED": (236, 22, 31),
    "NOT_SET": (42, 48, 57),
    "DARK": (42, 48, 57),
}
_LEGACY_BADGES = {
    "P": DriverBadgeKind.PIT,
    "PIT": DriverBadgeKind.PIT,
    "FASTEST": DriverBadgeKind.FASTEST_LAP,
    "FASTEST LAP": DriverBadgeKind.FASTEST_LAP,
    "FLAG": DriverBadgeKind.FINISHED,
    "FINISHED": DriverBadgeKind.FINISHED,
    "CHEQUERED": DriverBadgeKind.FINISHED,
    "INVESTIGATION": DriverBadgeKind.INVESTIGATION,
    "PENALTY": DriverBadgeKind.PENALTY,
}


def _fit_text(font: pygame.font.Font, text: str, maximum_width: int) -> str:
    if maximum_width <= 0:
        return ""
    if font.size(text)[0] <= maximum_width:
        return text
    ellipsis = "..."
    if font.size(ellipsis)[0] > maximum_width:
        return ""
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if font.size(text[:middle] + ellipsis)[0] <= maximum_width:
            low = middle
        else:
            high = middle - 1
    return text[:low] + ellipsis


def tyre_display(value: str) -> tuple[str, tuple[int, int, int]] | None:
    """Return the coloured one-letter broadcast representation of a compound."""
    return _TYRE_CODES.get(value.strip().upper())


def row_timing_text(row: TimingTowerRowFrame) -> str:
    """Return the value for the fixed, right-aligned timing column."""
    return status_or_interval(row)


class TimingTower:
    """Draw semantic timing frames without owning replay or database state."""

    def __init__(self, font_book: FontBook | None = None) -> None:
        self._fonts = font_book or FontBook()
        self._resolved_assets: dict[Path, Path | None] = {}
        self._logical_scaled_images: dict[
            tuple[Path, int, int, bool], pygame.Surface | None
        ] = {}
        self._source_images: dict[tuple[Path, bool], pygame.Surface] = {}
        self._scaled_images: dict[tuple[Path, int, int, bool], pygame.Surface] = {}
        self._readable_brand_images: dict[tuple[int, int], pygame.Surface] = {}
        self._modes = {
            "qualifying": QualifyingTimingTower(),
            "sprint": SprintTimingTower(),
            "race": RaceTimingTower(),
        }
        self._mode = self._modes["race"]
        self._qualifying = self._mode.qualifying
        self._position_marker = TimingTowerPositionMarker(self._fonts)
        self._driver_badge = TimingTowerDriverBadge(self._fonts)
        self._badge_animator = TimingTowerBadgeAnimator()
        self._sector_pills = SectorProgressPills()
        self._completion_tokens: dict[str, str] = {}
        self._pulse_remaining: dict[str, float] = {}

    def sync(self, frame: TimingTowerFrame) -> None:
        """Adopt a seek/reset snapshot without inventing completion flashes."""
        self._select_mode(frame)
        self._completion_tokens = {
            row.driver_code: row.sector_timing.latest_completion_token
            for row in frame.rows
        }
        self._pulse_remaining.clear()

    def update(self, frame: TimingTowerFrame, elapsed_seconds: float) -> None:
        self._select_mode(frame)
        for code in tuple(self._pulse_remaining):
            remaining = self._pulse_remaining[code] - max(0.0, elapsed_seconds)
            if remaining <= 0:
                self._pulse_remaining.pop(code, None)
            else:
                self._pulse_remaining[code] = remaining
        for row in frame.rows:
            token = row.sector_timing.latest_completion_token
            if not token:
                self._pulse_remaining.pop(row.driver_code, None)
            previous = self._completion_tokens.get(row.driver_code)
            if previous is not None and token and token != previous:
                self._pulse_remaining[row.driver_code] = 1.0
            self._completion_tokens[row.driver_code] = token

    @staticmethod
    def logo_rect(rect: pygame.Rect) -> pygame.Rect:
        """Return the stable click target used by the preview and replay screen."""
        logo_height = max(32, round(rect.height * 0.125))
        return pygame.Rect(rect.x + 4, rect.y + 2, max(1, rect.width - 8), logo_height)

    @classmethod
    def hit_test_logo(cls, point: tuple[int, int], rect: pygame.Rect) -> bool:
        """Return whether ``point`` activates the GAP/INTERVAL logo control."""
        return cls.logo_rect(rect).collidepoint(point)

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: TimingTowerFrame,
        scale: float = 1.0,
    ) -> None:
        """Draw the tower and its attached outside gutter, restoring caller clip."""
        if rect.width <= 0 or rect.height <= 0:
            return
        previous_clip = surface.get_clip()
        try:
            self._draw_panel(surface, rect, frame, max(0.25, float(scale)))
        finally:
            surface.set_clip(previous_clip)

    def _draw_panel(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: TimingTowerFrame,
        scale: float,
    ) -> None:
        self._select_mode(frame)
        width_scale = rect.width / _DESIGN_WIDTH
        radius = max(5, round(8 * width_scale))
        pygame.draw.rect(surface, _BACKGROUND, rect, border_radius=radius)
        pygame.draw.rect(
            surface,
            frame.race_flag.tower_border_colour,
            rect,
            width=max(2, round(2 * width_scale)),
            border_radius=radius,
        )
        logo_height = max(32, round(rect.height * 0.125))
        meta_height = max(18, round(rect.height * 0.038))
        logo_area = pygame.Rect(rect.x, rect.y + 4, rect.width, logo_height)
        meta_area = pygame.Rect(rect.x, logo_area.bottom - 2, rect.width, meta_height)
        self._draw_brand(surface, logo_area)
        self._draw_session_header(surface, meta_area, frame, scale)

        rows_top = meta_area.bottom + 2
        rows_height = max(1, rect.bottom - rows_top - max(3, round(4 * scale)))
        selected_code = (
            frame.selected_driver_code.strip().upper()
            if frame.selected_driver_code
            else None
        )
        for index, row in enumerate(frame.rows):
            top = rows_top + round(rows_height * index / len(frame.rows))
            bottom = rows_top + round(rows_height * (index + 1) / len(frame.rows))
            if row.previous_position is not None and row.movement_progress < 1:
                row_height = rows_height / len(frame.rows)
                top += round(
                    (row.previous_position - row.position)
                    * row_height
                    * (1.0 - row.movement_progress)
                )
                bottom += round(
                    (row.previous_position - row.position)
                    * row_height
                    * (1.0 - row.movement_progress)
                )
            row_rect = pygame.Rect(rect.x, top, rect.width, max(1, bottom - top))
            selected = bool(
                selected_code and row.driver_code.strip().upper() == selected_code
            )
            self._draw_row(surface, row_rect, row, scale, selected)

    def _draw_brand(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        width_scale = rect.width / _DESIGN_WIDTH
        logo = self._load_scaled_asset(
            Path("Logos") / "F1-REPLAY-Logo.png",
            max(1, round(250 * width_scale)),
            max(1, rect.height),
            trim=False,
        )
        if logo is not None:
            logo = self._readable_brand(logo)
            surface.blit(logo, logo.get_rect(center=rect.center))
            return
        fallback = self._fonts.get(max(9, round(18 * width_scale))).render(
            "F1 REPLAY", True, _TEXT
        )
        surface.blit(fallback, fallback.get_rect(center=rect.center))

    def _draw_session_header(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: TimingTowerFrame,
        scale: float,
    ) -> None:
        self._select_mode(frame)
        width_scale = rect.width / _DESIGN_WIDTH
        font = self._fonts.get(max(12, round(22 * width_scale)))
        if self._mode.qualifying:
            part = (frame.qualifying_part or "Q1").strip().upper()
            remaining = frame.qualifying_time_remaining_seconds
            seconds = 0 if remaining is None else max(0, round(remaining))
            countdown = f"{seconds // 60}:{seconds % 60:02d}"
            padding = round(20 * width_scale)
            left = font.render(part, True, _TEXT)
            right = font.render(countdown, True, _TEXT)
            surface.blit(left, left.get_rect(midleft=(rect.x + padding, rect.centery)))
            surface.blit(
                right, right.get_rect(midright=(rect.right - padding, rect.centery))
            )
            return
        current = "--" if frame.current_lap is None else str(frame.current_lap)
        total = "--" if frame.total_laps is None else str(frame.total_laps)
        value = font.render(f"LAP {current} / {total}", True, _TEXT)
        surface.blit(value, value.get_rect(center=rect.center))

    def _draw_row(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        row: TimingTowerRowFrame,
        scale: float,
        selected: bool,
    ) -> None:
        width_scale = rect.width / _DESIGN_WIDTH
        timing_text = self._live_timing_text(row)
        is_out = timing_text.upper() in {"OUT", "RETIRED", "DNS", "STOPPED"}
        if selected:
            accent = pygame.Surface(
                (max(1, rect.width - 8), rect.height), pygame.SRCALPHA
            )
            accent.fill((*_SELECTED_BLUE, 30))
            surface.blit(accent, (rect.x + 4, rect.y))
        content_y = rect.centery - (
            max(1, round(3 * width_scale)) if self._qualifying else 0
        )
        # rect is already scaled by the screen; multiplying by scale again
        # made every value too small on smaller windows.
        font_size = max(10, min(round(17 * width_scale), rect.height - 2))
        row_font = self._fonts.get(font_size)
        position_x = rect.x + round(19 * width_scale)
        logo_x = rect.x + round(51 * width_scale)
        driver_x = rect.x + round(72 * width_scale)
        timing_right = rect.x + round(238 * width_scale)
        tyre_x = rect.x + round(258 * width_scale)
        timing_width = round(128 * width_scale)

        self._draw_position(surface, row, position_x, content_y, rect, width_scale)
        self._draw_team_logo(surface, row, logo_x, content_y, width_scale, muted=is_out)
        code = self._render_driver_code(
            row.driver_code.strip().upper(),
            max(1, timing_right - timing_width - round(width_scale) - driver_x),
            max(11, round(16 * width_scale)),
            _MUTED if is_out else _TEXT,
        )
        surface.blit(code, code.get_rect(midleft=(driver_x, content_y)))
        timing_y = content_y
        second_line = ""
        timing_colour = _MUTED if is_out else _TIMING_TEXT
        if row.fastest_lap_time_text and not is_out:
            timing_text = row.fastest_lap_time_text
            timing_colour = _FASTEST_LAP_TEXT
            # An in-row label remains visible even if the tiny outside icon
            # cannot load or is clipped by an embedding view.
            label = self._fonts.get(max(8, round(11 * width_scale))).render(
                "FL", True, _FASTEST_LAP_TEXT
            )
            surface.blit(
                label,
                label.get_rect(midleft=(timing_right - timing_width, content_y)),
            )
            timing_width -= round(24 * width_scale)
        elif row.position_estimated:
            second_line = "EST. POS"
        if second_line:
            font_size = min(font_size, max(8, rect.height // 2 - 1))
            timing_y = rect.centery - rect.height // 5
        timing = self._render_fitted_text(
            timing_text,
            timing_width,
            font_size,
            timing_colour,
        )
        surface.blit(timing, timing.get_rect(midright=(timing_right, timing_y)))
        if second_line:
            detail = self._render_fitted_text(
                second_line,
                timing_width,
                max(8, min(font_size - 3, rect.height // 2 - 2)),
                _MUTED,
            )
            surface.blit(
                detail,
                detail.get_rect(
                    midright=(timing_right, rect.centery + rect.height // 4)
                ),
            )
        tyre = tyre_display(row.tyre_text)
        if tyre is not None:
            tyre_code, colour = tyre
            tyre_image = row_font.render(tyre_code, True, colour)
            surface.blit(tyre_image, tyre_image.get_rect(center=(tyre_x, content_y)))
        self._draw_sector_bars(surface, rect, row, width_scale)
        self._draw_driver_badges(surface, rect, row, width_scale)

    def _draw_position(
        self,
        surface: pygame.Surface,
        row: TimingTowerRowFrame,
        x: int,
        y: int,
        rect: pygame.Rect,
        width_scale: float,
    ) -> None:
        relative = self._position_marker._relative_asset(row)
        if relative is not None and relative not in self._resolved_assets:
            try:
                self._resolved_assets[relative] = resolve_asset(relative)
            except FileNotFoundError:
                self._resolved_assets[relative] = None
        self._position_marker.draw(surface, row, (x, y), rect, width_scale)

    def _draw_team_logo(
        self,
        surface: pygame.Surface,
        row: TimingTowerRowFrame,
        x: int,
        y: int,
        width_scale: float,
        *,
        muted: bool = False,
    ) -> None:
        asset_name = _TEAM_ASSET_NAMES.get(row.team_name.casefold().strip())
        if asset_name is not None:
            width, height = _TEAM_LOGO_SIZES.get(asset_name, (22, 19))
            logo = self._load_scaled_asset(
                Path("Logos") / "Teams" / asset_name / f"{asset_name} Logo.png",
                max(1, round(width * width_scale)),
                max(1, round(height * width_scale)),
            )
            if logo is not None:
                if muted:
                    logo = logo.copy()
                    logo.set_alpha(90)
                surface.blit(logo, logo.get_rect(center=(x, y)))
                return
        radius_x = max(4, round(8 * width_scale))
        radius_y = max(3, round(4 * width_scale))
        pygame.draw.ellipse(
            surface,
            tuple(
                round(channel * (0.38 if muted else 1.0)) for channel in row.team_colour
            ),
            pygame.Rect(x - radius_x, y - radius_y, radius_x * 2, radius_y * 2),
        )

    def _draw_sector_bars(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        row: TimingTowerRowFrame,
        width_scale: float,
    ) -> None:
        if not self._mode.show_sector_progress:
            return
        left = rect.x + round(42 * width_scale)
        right = rect.x + round(262 * width_scale)
        height = max(2, round(4 * width_scale))
        y = rect.bottom - max(3, round(5 * width_scale))
        pulse_remaining = self._pulse_remaining.get(row.driver_code, 0.0)
        pulse = (0.5 + 0.5 * abs(__import__("math").sin(pulse_remaining * 18.0))) if pulse_remaining else 0.0
        self._sector_pills.draw(
            surface,
            pygame.Rect(left, y, right - left, height),
            row.sector_timing,
            pulse,
        )

    def _live_timing_text(self, row: TimingTowerRowFrame) -> str:
        return self._mode.timing_text(
            row, self._pulse_remaining.get(row.driver_code, 0.0)
        )

    def _select_mode(self, frame: TimingTowerFrame) -> None:
        mode = frame.session_mode.strip().casefold()
        self._mode = self._modes.get(mode, self._modes["race"])
        self._qualifying = self._mode.qualifying

    @property
    def active_mode(self) -> str:
        """Expose the concrete tower selected for the latest frame."""

        return self._mode.name

    def _draw_driver_badges(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        row: TimingTowerRowFrame,
        width_scale: float,
    ) -> None:
        badges = list(row.driver_badges)
        if not badges and row.driver_badge is not None:
            badges.append(row.driver_badge)
        for status in row.outside_statuses:
            badge = _LEGACY_BADGES.get(status.strip().upper())
            if badge is not None and badge not in badges:
                badges.append(badge)
        badges = [
            badge
            for badge in badges
            if badge
            not in {
                DriverBadgeKind.OUT,
                DriverBadgeKind.STOPPED,
                DriverBadgeKind.NO_DATA,
            }
        ][:1]
        target = badges[0] if badges else None
        animated = self._badge_animator.resolve(
            row.driver_code,
            target,
            pygame.time.get_ticks() / 1000.0,
        )
        if animated.badge is None:
            return
        badge_width = max(12, round(20 * width_scale))
        gap = max(2, round(2 * width_scale))
        badge_rect = pygame.Rect(
            rect.right + gap,
            rect.y + max(1, round(2 * width_scale)),
            badge_width,
            max(1, rect.height - max(2, round(4 * width_scale))),
        )
        self._driver_badge.draw(
            surface,
            badge_rect,
            animated.badge,
            reveal=animated.reveal,
            edge_x=rect.right,
        )

    def _draw_outside_statuses(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        row: TimingTowerRowFrame,
        width_scale: float,
    ) -> None:
        """Compatibility entry point for previews using the old method name."""
        self._draw_driver_badges(surface, rect, row, width_scale)

    def _status_icon(self, status: str, maximum_size: int) -> pygame.Surface | None:
        filename = _INFO_ICON_NAMES.get(status.strip().upper())
        if filename is None:
            return None
        return self._load_scaled_asset(
            Path("Logos") / "Info" / filename,
            max(1, round(maximum_size * 1.45)),
            max(1, maximum_size),
        )

    def _render_fitted_text(
        self,
        text: str,
        maximum_width: int,
        preferred_size: int,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        """Fit complete timing strings without truncating finishing times."""
        font_size = preferred_size
        font = self._fonts.get(font_size)
        while font_size > 8 and font.size(text)[0] > maximum_width:
            font_size -= 1
            font = self._fonts.get(font_size)
        return font.render(_fit_text(font, text, maximum_width), True, colour)

    def _render_driver_code(
        self,
        text: str,
        maximum_width: int,
        preferred_size: int,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        """Keep three-letter driver codes complete while using the largest fit."""
        font_size = preferred_size
        font = self._fonts.get(font_size)
        while font_size > 8 and font.size(text)[0] > maximum_width:
            font_size -= 1
            font = self._fonts.get(font_size)
        return font.render(_fit_text(font, text, maximum_width), True, colour)

    def _readable_brand(self, logo: pygame.Surface) -> pygame.Surface:
        """Make the supplied logo's black wordmark legible on the dark tower."""
        key = logo.get_size()
        cached = self._readable_brand_images.get(key)
        if cached is not None:
            return cached
        readable = logo.copy()
        for x in range(readable.get_width()):
            for y in range(readable.get_height()):
                colour = readable.get_at((x, y))
                if colour.a > 25 and max(colour.r, colour.g, colour.b) < 70:
                    readable.set_at((x, y), (235, 235, 235, colour.a))
        self._readable_brand_images[key] = readable
        return readable

    def _load_scaled_asset(
        self,
        relative_path: Path,
        maximum_width: int,
        maximum_height: int,
        *,
        trim: bool = True,
    ) -> pygame.Surface | None:
        relative_path = Path(relative_path)
        maximum_width = max(1, maximum_width)
        maximum_height = max(1, maximum_height)
        logical_key = (relative_path, maximum_width, maximum_height, trim)
        if logical_key in self._logical_scaled_images:
            return self._logical_scaled_images[logical_key]
        if relative_path in self._resolved_assets:
            path = self._resolved_assets[relative_path]
        else:
            try:
                path = resolve_asset(relative_path)
            except FileNotFoundError:
                path = None
            self._resolved_assets[relative_path] = path
        if path is None:
            self._logical_scaled_images[logical_key] = None
            return None
        key = (path, maximum_width, maximum_height, trim)
        if key in self._scaled_images:
            result = self._scaled_images[key]
            self._logical_scaled_images[logical_key] = result
            return result
        try:
            source_key = (path, trim)
            source = self._source_images.get(source_key)
            if source is None:
                source = pygame.image.load(str(path)).convert_alpha()
                if trim:
                    bounds = source.get_bounding_rect(min_alpha=10)
                    if bounds.width and bounds.height:
                        source = source.subsurface(bounds).copy()
                self._source_images[source_key] = source
            ratio = min(
                maximum_width / source.get_width(), maximum_height / source.get_height()
            )
            result = pygame.transform.smoothscale(
                source,
                (
                    max(1, round(source.get_width() * ratio)),
                    max(1, round(source.get_height() * ratio)),
                ),
            )
        except pygame.error:
            self._logical_scaled_images[logical_key] = None
            return None
        self._scaled_images[key] = result
        self._logical_scaled_images[logical_key] = result
        return result
