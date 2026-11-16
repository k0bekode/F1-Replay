#result_statistics.py
from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_completion import ReplayResultFrame
from f1_replay.timing.race_timing import format_pit_time, format_race_time
from f1_replay.ui.components.replay_results.image_cache import ImageCache
from f1_replay.ui.replay_theme import BORDER, PRIMARY_TEXT, SECONDARY_TEXT, FontBook


# 
# - replay_results.py ("from f1_replay.ui.components.replay_results.result_statistics import ResultStatistics")


class ResultStatistics:
    PURPLE = (200, 97, 255)
    YELLOW = (255, 204, 0)

    def __init__(self, fonts: FontBook, images: ImageCache) -> None:
        self.fonts = fonts
        self.images = images

    def draw(self, surface, rect, frame: ReplayResultFrame, scale: float) -> None:
        pygame.draw.rect(surface, (8, 12, 18), rect, border_radius=round(7 * scale))
        pygame.draw.rect(surface, BORDER, rect, max(1, round(scale)), border_radius=round(7 * scale))
        stats = frame.statistics
        cells = [
            (
                "FASTEST LAP",
                format_pit_time(stats.fastest_lap_seconds),
                f"{stats.fastest_lap_driver} · {stats.fastest_lap_team}",
                self.PURPLE,
                "stopwatch.png",
            ),
        ]
        if not frame.qualifying:
            cells.extend(
                (
                    (
                        "FASTEST PIT",
                        format_pit_time(stats.fastest_pit_seconds),
                        stats.fastest_pit_team or "NOT AVAILABLE",
                        self.YELLOW,
                        "pit.png",
                    ),
                    (
                        "TOTAL LAPS",
                        "—" if stats.total_laps is None else str(stats.total_laps),
                        "",
                        PRIMARY_TEXT,
                        "flag.png",
                    ),
                    (
                        "RACE TIME",
                        format_race_time(stats.race_time_seconds),
                        "",
                        PRIMARY_TEXT,
                        "time.png",
                    ),
                )
            )
        width = rect.width / len(cells)
        for index, (label, value, detail, colour, icon_name) in enumerate(cells):
            cell = pygame.Rect(round(rect.x + index * width), rect.y, round(width), rect.height)
            if index:
                pygame.draw.line(surface, BORDER, cell.topleft, cell.bottomleft)
            title = self.fonts.get(round(11 * scale)).render(label, True, colour)
            timing = self.fonts.get(round(21 * scale)).render(value, True, PRIMARY_TEXT)
            sub = self.fonts.get(round(10 * scale)).render(detail, True, SECONDARY_TEXT)
            # Icons were exported with a near-black fill on a transparent background,
            # so they disappear on this dark panel. get_tinted() keeps the icon's
            # alpha/shape but recolours the RGB to the stat's accent colour instead,
            # so they read clearly regardless of how the source PNG was coloured.
            icon = self.images.get_tinted(
                Path("icons") / icon_name,
                round(20 * scale),
                round(20 * scale),
                colour,
            )
            title_width = title.get_width() + (
                icon.get_width() + round(8 * scale) if icon else 0
            )
            title_x = cell.centerx - title_width // 2
            title_y = cell.y + round(10 * scale)
            if icon:
                surface.blit(icon, icon.get_rect(midleft=(title_x, title_y + title.get_height() // 2)))
                title_x += icon.get_width() + round(8 * scale)
            surface.blit(title, (title_x, title_y))
            surface.blit(timing, timing.get_rect(midtop=(cell.centerx, cell.y + round(39 * scale))))
            if detail:
                surface.blit(sub, sub.get_rect(midtop=(cell.centerx, cell.y + round(72 * scale))))
