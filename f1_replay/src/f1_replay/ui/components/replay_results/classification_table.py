#classification_table.py
from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_completion import ReplayResultFrame
from f1_replay.timing.race_timing import format_race_time
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.replay_results.image_cache import ImageCache
from f1_replay.ui.replay_theme import BORDER, PRIMARY_TEXT, SECONDARY_TEXT, FontBook


# 
# - replay_results.py ("from f1_replay.ui.components.replay_results.classification_table import ClassificationTable")


class ClassificationTable:
    def __init__(self, fonts: FontBook, images: ImageCache) -> None:
        self.fonts = fonts
        self.images = images
        self._position_fonts = {}
        self._position_path = resolve_asset(Path("fonts") / "Position.ttf")
        self.scroll_offset = 0

    def scroll(self, amount: int, frame: ReplayResultFrame, visible_rows: int) -> None:
        maximum = max(0, len(frame.entries[3:]) - visible_rows)
        self.scroll_offset = max(0, min(maximum, self.scroll_offset + amount))

    def draw(self, surface, rect, frame: ReplayResultFrame, scale: float) -> None:
        header_font = self.fonts.get(round(13 * scale))
        headers = (("POS", 0.02), ("DRIVER", 0.10), ("TEAM", 0.52), ("LAPS", 0.76), (("BEST LAP" if frame.qualifying else "FULL TIME"), 0.98))
        for text, fraction in headers:
            image = header_font.render(text, True, SECONDARY_TEXT)
            anchor = rect.x + round(rect.width * fraction)
            surface.blit(image, image.get_rect(right=anchor, top=rect.y) if fraction > 0.9 else (anchor, rect.y))
        line_y = rect.y + round(24 * scale)
        pygame.draw.line(surface, BORDER, (rect.x, line_y), (rect.right, line_y))
        row_height = max(31, round(38 * scale))
        visible = max(1, (rect.height - round(28 * scale)) // row_height)
        entries = frame.entries[3:]
        self.scroll_offset = min(self.scroll_offset, max(0, len(entries) - visible))
        logo_size = round(row_height * 0.62)
        for row, entry in enumerate(entries[self.scroll_offset : self.scroll_offset + visible]):
            y = line_y + row * row_height
            pygame.draw.line(surface, (37, 42, 50), (rect.x, y + row_height), (rect.right, y + row_height))
            pos = self._position_font(round(20 * scale)).render(str(entry.position), True, PRIMARY_TEXT)
            name = self.fonts.get(round(15 * scale)).render(entry.driver_name, True, PRIMARY_TEXT)
            laps = self.fonts.get(round(15 * scale)).render(str(entry.completed_laps), True, PRIMARY_TEXT)
            result = self.fonts.get(round(15 * scale)).render(entry.status or format_race_time(entry.full_time_seconds), True, PRIMARY_TEXT)
            centre_y = y + row_height // 2
            surface.blit(pos, pos.get_rect(center=(rect.x + round(rect.width * 0.045), centre_y)))
            surface.blit(name, name.get_rect(midleft=(rect.x + round(rect.width * 0.10), centre_y)))
            logo = self.images.team_logo(entry.team_name, logo_size, logo_size)
            team_x = rect.x + round(rect.width * 0.52)
            if logo is not None:
                surface.blit(logo, logo.get_rect(midleft=(team_x, centre_y)))
            else:
                team = self.fonts.get(round(14 * scale)).render(entry.team_name.upper(), True, SECONDARY_TEXT)
                surface.blit(team, team.get_rect(midleft=(team_x, centre_y)))
            surface.blit(laps, laps.get_rect(center=(rect.x + round(rect.width * 0.78), centre_y)))
            surface.blit(result, result.get_rect(midright=(rect.right - round(4 * scale), centre_y)))

    def _position_font(self, size):
        if size not in self._position_fonts:
            self._position_fonts[size] = pygame.font.Font(str(self._position_path), size)
        return self._position_fonts[size]
