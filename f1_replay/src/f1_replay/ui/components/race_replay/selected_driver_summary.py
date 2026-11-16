"""Broadcast-style selected-driver strip displayed above the replay track."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_page import SelectedDriverFrame
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.race_replay.selected_driver_summary import (")
# - race_replay.py ("from f1_replay.ui.components.race_replay.selected_driver_summary import (")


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
    "williams": "Williams",
    "williams racing": "Williams",
}

_TYRE_ASSET_PATHS = {
    "SOFT": Path("tyres") / "soft.png",
    "MEDIUM": Path("tyres") / "medium.png",
    "HARD": Path("tyres") / "hard.png",
    "INTERMEDIATE": Path("tyres") / "intermediate.png",
    "WET": Path("tyres") / "full wet.png",
}


def _fit_text(font: pygame.font.Font, text: str, maximum_width: int) -> str:
    if maximum_width <= 0:
        return ""
    if font.size(text)[0] <= maximum_width:
        return text
    ellipsis = "..."
    if font.size(ellipsis)[0] > maximum_width:
        return ""
    low = 0
    high = len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if font.size(text[:middle] + ellipsis)[0] <= maximum_width:
            low = middle
        else:
            high = middle - 1
    return text[:low] + ellipsis


class SelectedDriverSummary:
    """Render the focused driver's identity and immediate telemetry in one strip."""

    def __init__(self, font_book: FontBook | None = None) -> None:
        self._fonts = font_book or FontBook()
        self._source_images: dict[Path, pygame.Surface] = {}
        self._scaled_images: dict[tuple[Path, int, int], pygame.Surface] = {}

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SelectedDriverFrame,
        scale: float = 1.0,
        *,
        detail: bool = False,
        final_metrics_alpha: int = 255,
    ) -> None:
        """Draw the strip without exposing automatic/manual selection state."""
        if rect.width <= 0 or rect.height <= 0:
            return
        scale = max(0.25, float(scale))
        previous_clip = surface.get_clip()
        surface.set_clip(previous_clip.clip(rect))
        try:
            self._draw_panel(
                surface,
                rect,
                frame,
                scale,
                detail=detail,
                final_metrics_alpha=final_metrics_alpha,
            )
        finally:
            surface.set_clip(previous_clip)

    def _draw_panel(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SelectedDriverFrame,
        scale: float,
        *,
        detail: bool,
        final_metrics_alpha: int,
    ) -> None:
        radius = max(5, round(8 * scale))
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (3, 8, 13, 232), panel.get_rect(), border_radius=radius)
        surface.blit(panel, rect)
        pygame.draw.rect(
            surface,
            (47, 55, 64),
            rect,
            width=max(1, round(scale)),
            border_radius=radius,
        )
        accent_width = max(3, round(4 * scale))
        pygame.draw.rect(
            surface,
            frame.team_colour,
            pygame.Rect(
                rect.x, rect.y + radius, accent_width, rect.height - radius * 2
            ),
            border_radius=max(1, accent_width // 2),
        )

        padding = max(8, round(14 * scale))
        content = rect.inflate(-padding * 2, -max(8, round(14 * scale)))
        content.x += accent_width
        content.width -= accent_width
        if content.width <= 0 or content.height <= 0:
            return

        widths = self._column_widths(content.width)
        columns: list[pygame.Rect] = []
        x = content.x
        for index, width in enumerate(widths):
            actual_width = content.right - x if index == len(widths) - 1 else width
            columns.append(
                pygame.Rect(x, content.y, max(1, actual_width), content.height)
            )
            x += width

        self._draw_driver_number(surface, columns[0], frame, scale)
        self._draw_identity(surface, columns[1], frame, scale)
        self._draw_metric(
            surface,
            columns[2],
            "POSITION",
            "N/A" if frame.position is None else str(frame.position),
            scale,
        )
        if frame.qualifying_phase:
            self._draw_metric(
                surface,
                columns[3],
                "PHASE",
                frame.qualifying_phase,
                scale,
            )
        else:
            lap_value = (
                f"{frame.current_lap if frame.current_lap is not None else 'N/A'}"
                f"/{frame.total_laps if frame.total_laps is not None else 'N/A'}"
            )
            self._draw_metric(surface, columns[3], "LAP", lap_value, scale)
        for column in columns[1:]:
            pygame.draw.line(
                surface,
                (40, 47, 55),
                (column.x, content.y + max(2, round(5 * scale))),
                (column.x, content.bottom - max(2, round(5 * scale))),
                width=max(1, round(scale)),
            )

        metric_layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        metric_columns = tuple(column.move(-rect.x, -rect.y) for column in columns)
        if detail:
            self._draw_metric(
                metric_layer,
                metric_columns[4],
                "BEST LAP",
                self._lap_time(frame.best_lap_seconds),
                scale,
            )
            if frame.qualifying_phase:
                gap = frame.qualifying_gap_to_p1_seconds
                gap_text = (
                    "—" if gap is None else "POLE" if gap < 0.0005 else f"+{gap:.3f}"
                )
                self._draw_metric(
                    metric_layer,
                    metric_columns[5],
                    "GAP TO P1",
                    gap_text,
                    scale,
                )
            else:
                self._draw_metric(
                    metric_layer,
                    metric_columns[5],
                    "CURRENT LAP",
                    self._lap_time(frame.current_lap_seconds),
                    scale,
                )
        else:
            self._draw_speed(
                metric_layer,
                metric_columns[4],
                frame.speed_kmh,
                scale,
            )
            self._draw_tyre_compound(
                metric_layer,
                metric_columns[5],
                frame.tyre_compound,
                scale,
            )
        metric_layer.set_alpha(max(0, min(int(final_metrics_alpha), 255)))
        surface.blit(metric_layer, rect.topleft)

    @staticmethod
    def _column_widths(total_width: int) -> tuple[int, ...]:
        ratios = (0.075, 0.34, 0.105, 0.12, 0.15)
        fixed = tuple(round(total_width * ratio) for ratio in ratios)
        return (*fixed, max(1, total_width - sum(fixed)))

    def _draw_driver_number(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SelectedDriverFrame,
        scale: float,
    ) -> None:
        font = self._fonts.get(round(30 * scale))
        text = font.render(
            frame.driver_number or "—",
            True,
            (247, 248, 250),
        )
        surface.blit(text, text.get_rect(center=rect.center))

    @staticmethod
    def _lap_time(seconds: float | None) -> str:
        if seconds is None:
            return "—"
        minutes, remainder = divmod(max(0.0, seconds), 60.0)
        return f"{int(minutes)}:{remainder:06.3f}"

    def _draw_identity(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: SelectedDriverFrame,
        scale: float,
    ) -> None:
        padding = max(7, round(12 * scale))
        code_font = self._fonts.get(round(18 * scale))
        name_font = self._fonts.get(round(17 * scale))
        team_font = self._fonts.get(round(13 * scale))
        row_gap = max(2, round(5 * scale))
        identity_height = code_font.get_height() + team_font.get_height() + row_gap
        top = rect.centery - identity_height // 2
        code = code_font.render(frame.driver_code.upper(), True, frame.team_colour)
        surface.blit(code, (rect.x + padding, top))
        name_x = rect.x + padding + code.get_width() + max(7, round(10 * scale))
        name = name_font.render(
            _fit_text(
                name_font, frame.driver_name, max(0, rect.right - padding - name_x)
            ),
            True,
            (247, 248, 250),
        )
        surface.blit(name, (name_x, top))

        team_y = top + max(code.get_height(), name.get_height()) + row_gap
        logo = self._load_team_logo(
            frame.team_name,
            max(18, round(28 * scale)),
            max(12, round(18 * scale)),
        )
        team_x = rect.x + padding
        if logo is not None:
            surface.blit(
                logo,
                logo.get_rect(midleft=(team_x, team_y + team_font.get_height() // 2)),
            )
            team_x += logo.get_width() + max(5, round(7 * scale))
        else:
            mark_radius = max(3, round(5 * scale))
            pygame.draw.circle(
                surface,
                frame.team_colour,
                (team_x + mark_radius, team_y + team_font.get_height() // 2),
                mark_radius,
            )
            team_x += mark_radius * 2 + max(5, round(7 * scale))
        team = team_font.render(
            _fit_text(
                team_font, frame.team_name, max(0, rect.right - padding - team_x)
            ),
            True,
            (190, 195, 203),
        )
        surface.blit(team, (team_x, team_y))

    def _draw_metric(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label_text: str,
        value_text: str,
        scale: float,
    ) -> None:
        label_font = self._fonts.get(round(10 * scale))
        value_font = self._fonts.get(round(21 * scale))
        padding = max(4, round(7 * scale))
        label = label_font.render(
            _fit_text(label_font, label_text, rect.width - padding * 2),
            True,
            (158, 163, 173),
        )
        value = value_font.render(
            _fit_text(value_font, value_text, rect.width - padding * 2),
            True,
            (247, 248, 250),
        )
        gap = max(2, round(5 * scale))
        top = rect.centery - (label.get_height() + value.get_height() + gap) // 2
        surface.blit(label, label.get_rect(midtop=(rect.centerx, top)))
        surface.blit(
            value,
            value.get_rect(midtop=(rect.centerx, top + label.get_height() + gap)),
        )

    def _draw_speed(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        speed_kmh: float | None,
        scale: float,
    ) -> None:
        label_font = self._fonts.get(round(10 * scale))
        value_font = self._fonts.get(round(21 * scale))
        unit_font = self._fonts.get(round(9 * scale))
        label = label_font.render("SPEED", True, (158, 163, 173))
        value_text = "N/A" if speed_kmh is None else str(round(speed_kmh))
        value = value_font.render(value_text, True, (247, 248, 250))
        unit = unit_font.render("KM/H", True, (158, 163, 173))
        gap = max(2, round(5 * scale))
        top = rect.centery - (label.get_height() + value.get_height() + gap) // 2
        surface.blit(label, label.get_rect(midtop=(rect.centerx, top)))
        value_row_width = (
            value.get_width() + max(4, round(5 * scale)) + unit.get_width()
        )
        value_x = rect.centerx - value_row_width // 2
        value_y = top + label.get_height() + gap
        surface.blit(value, (value_x, value_y))
        surface.blit(
            unit,
            (
                value_x + value.get_width() + max(4, round(5 * scale)),
                value_y + value.get_height() - unit.get_height(),
            ),
        )

    def _draw_tyre_compound(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        compound: str,
        scale: float,
    ) -> None:
        label_font = self._fonts.get(round(10 * scale))
        value_font = self._fonts.get(round(13 * scale))
        padding = max(4, round(7 * scale))
        label = label_font.render(
            _fit_text(label_font, "TYRE COMPOUND", rect.width - padding * 2),
            True,
            (158, 163, 173),
        )
        normalised = compound.strip().upper()
        tyre = self._load_tyre_image(normalised, max(20, round(42 * scale)))
        value_text = normalised if tyre is not None else "UNAVAILABLE"
        value = value_font.render(
            _fit_text(value_font, value_text, rect.width - padding * 2),
            True,
            (247, 248, 250) if tyre is not None else (158, 163, 173),
        )
        label_gap = max(2, round(4 * scale))
        item_gap = max(4, round(7 * scale))
        row_height = max(value.get_height(), tyre.get_height() if tyre else 0)
        total_height = label.get_height() + label_gap + row_height
        top = rect.centery - total_height // 2
        surface.blit(label, label.get_rect(midtop=(rect.centerx, top)))
        row_y = top + label.get_height() + label_gap
        if tyre is None:
            surface.blit(value, value.get_rect(midtop=(rect.centerx, row_y)))
            return
        row_width = tyre.get_width() + item_gap + value.get_width()
        row_x = rect.centerx - row_width // 2
        surface.blit(tyre, tyre.get_rect(midleft=(row_x, row_y + row_height // 2)))
        surface.blit(
            value,
            value.get_rect(
                midleft=(row_x + tyre.get_width() + item_gap, row_y + row_height // 2)
            ),
        )

    def _load_tyre_image(
        self, compound: str, maximum_size: int
    ) -> pygame.Surface | None:
        relative_path = _TYRE_ASSET_PATHS.get(compound)
        if relative_path is None:
            return None
        try:
            path = resolve_asset(relative_path)
        except FileNotFoundError:
            return None
        return self._load_scaled_image(path, maximum_size, maximum_size)

    def _load_team_logo(
        self,
        team_name: str,
        maximum_width: int,
        maximum_height: int,
    ) -> pygame.Surface | None:
        asset_name = _TEAM_ASSET_NAMES.get(team_name.casefold().strip())
        if not asset_name:
            return None
        try:
            path = resolve_asset(
                Path("Logos") / "Teams" / asset_name / f"{asset_name} Logo.png"
            )
        except FileNotFoundError:
            return None
        return self._load_scaled_image(path, maximum_width, maximum_height)

    def _load_scaled_image(
        self,
        path: Path,
        maximum_width: int,
        maximum_height: int,
    ) -> pygame.Surface | None:
        key = (path, maximum_width, maximum_height)
        if key in self._scaled_images:
            return self._scaled_images[key]
        try:
            source = self._source_images.get(path)
            if source is None:
                source = pygame.image.load(str(path)).convert_alpha()
                bounds = source.get_bounding_rect(min_alpha=10)
                if bounds.width and bounds.height:
                    source = source.subsurface(bounds).copy()
                self._source_images[path] = source
            ratio = min(
                maximum_width / source.get_width(),
                maximum_height / source.get_height(),
            )
            size = (
                max(1, round(source.get_width() * ratio)),
                max(1, round(source.get_height() * ratio)),
            )
            result = pygame.transform.smoothscale(source, size)
        except (FileNotFoundError, pygame.error):
            return None
        self._scaled_images[key] = result
        return result
