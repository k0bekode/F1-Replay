#podium.py
from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_completion import ReplayResultFrame, ResultEntry
from f1_replay.timing.race_timing import format_race_time
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.replay_results.image_cache import ImageCache
from f1_replay.ui.components.replay_results.trophy_layer import TrophyLayer
from f1_replay.ui.replay_theme import BORDER, PRIMARY_TEXT, FontBook


# 
# - replay_results.py ("from f1_replay.ui.components.replay_results.podium import ResultPodium")


# Design-unit constants (multiplied by `scale` at draw time, same convention
# as the rest of the codebase). Tweak these to restyle the podium.
TROPHY_SIZE = {1: (128, 180), 2: (98, 138), 3: (98, 138)}
CARD_HEIGHT = 190
RISER_HEIGHT = {1: 150, 2: 95, 3: 75}
CARD_RADIUS = 10
COLUMN_GAP = 22


class ResultPodium:
    def __init__(self, fonts: FontBook, trophies: TrophyLayer, images: ImageCache) -> None:
        self.fonts = fonts
        self.trophies = trophies
        self.images = images
        self.position_fonts: dict[int, pygame.font.Font] = {}
        self.position_path = resolve_asset(Path("fonts") / "Position.ttf")

    def draw(self, surface, rect, frame: ReplayResultFrame, scale: float) -> None:
        entries = frame.entries[:3]
        if not entries:
            return

        gap = round(COLUMN_GAP * scale)
        col_width = round((rect.width - gap * 2) * 0.32)
        total_width = col_width * 3 + gap * 2
        start_x = rect.centerx - total_width // 2
        column_x = {
            2: start_x,
            1: start_x + col_width + gap,
            3: start_x + 2 * (col_width + gap),
        }
        # Draw back-to-front so the taller centre column can visually sit
        # in front of the shorter side columns, matching a real podium.
        for position in (2, 3, 1):
            if len(entries) >= position:
                self._column(
                    surface, rect, column_x[position], col_width,
                    entries[position - 1], position, frame.qualifying, scale,
                )

    def _column(self, surface, rect, x, width, entry: ResultEntry, position: int, qualifying: bool, scale: float) -> None:
        trophy_w, trophy_h = (round(v * scale) for v in TROPHY_SIZE[position])
        card_h = round(CARD_HEIGHT * scale)
        riser_h = round(RISER_HEIGHT[position] * scale)
        total_h = trophy_h + card_h + riser_h

        col_bottom = rect.bottom
        col_top = col_bottom - total_h
        centre_x = x + width // 2

        trophy_rect = pygame.Rect(centre_x - trophy_w // 2, col_top, trophy_w, trophy_h)
        card_rect = pygame.Rect(x, trophy_rect.bottom, width, card_h)
        riser_rect = pygame.Rect(x, card_rect.bottom, width, riser_h)

        self._riser(surface, riser_rect, position, entry.team_colour, scale)
        self._card(surface, card_rect, entry, position, qualifying, scale)
        self.trophies.draw(surface, trophy_rect, position, scale)

    def _riser(self, surface, rect, position: int, team_colour, scale: float) -> None:
        base = (14, 19, 26)
        mixed = tuple(round(base[i] * 0.55 + team_colour[i] * 0.45) for i in range(3))
        pygame.draw.rect(surface, mixed, rect)
        pygame.draw.rect(surface, team_colour, (rect.x, rect.y, rect.width, max(2, round(3 * scale))))
        pygame.draw.rect(surface, BORDER, rect, max(1, round(scale)))
        number = self._position_font(round(58 * scale)).render(str(position), True, PRIMARY_TEXT)
        surface.blit(number, number.get_rect(center=rect.center))

    def _card(self, surface, rect, entry: ResultEntry, position: int, qualifying: bool, scale: float) -> None:
        radius = round(CARD_RADIUS * scale)
        shadow = rect.move(0, round(3 * scale))
        pygame.draw.rect(surface, (0, 0, 0, 60), shadow, border_radius=radius)
        pygame.draw.rect(surface, (11, 16, 23), rect, border_radius=radius)
        pygame.draw.rect(surface, entry.team_colour, rect, max(1, round(scale)), border_radius=radius)
        pygame.draw.rect(
            surface, entry.team_colour,
            (rect.x + radius, rect.y, rect.width - radius * 2, max(2, round(3 * scale))),
        )

        centre = rect.centerx
        pad = round((16 if position == 1 else 12) * scale)
        cursor = rect.y + pad

        if position == 1 and qualifying:
            pole = self.fonts.get(round(12 * scale)).render("POLE POSITION", True, entry.team_colour)
            surface.blit(pole, pole.get_rect(midtop=(centre, cursor)))
            cursor += pole.get_height() + round(4 * scale)

        name = self.fonts.get(round((21 if position == 1 else 17) * scale)).render(
            entry.driver_name.upper(), True, PRIMARY_TEXT
        )
        surface.blit(name, name.get_rect(midtop=(centre, cursor)))
        cursor += name.get_height() + round(8 * scale)

        logo_h = round((30 if position == 1 else 24) * scale)
        logo = self.images.team_logo(entry.team_name, round(rect.width * 0.6), logo_h)
        if logo is not None:
            surface.blit(logo, logo.get_rect(midtop=(centre, cursor)))
            cursor += logo.get_height() + round(10 * scale)
        else:
            team = self.fonts.get(round((16 if position == 1 else 14) * scale)).render(
                entry.team_name.upper(), True, entry.team_colour
            )
            surface.blit(team, team.get_rect(midtop=(centre, cursor)))
            cursor += team.get_height() + round(10 * scale)

        value = entry.status or format_race_time(entry.full_time_seconds)
        timing = self.fonts.get(round((18 if position == 1 else 15) * scale)).render(
            value, True, PRIMARY_TEXT
        )
        surface.blit(timing, timing.get_rect(midbottom=(centre, rect.bottom - round(12 * scale))))

    def _position_font(self, size: int):
        if size not in self.position_fonts:
            self.position_fonts[size] = pygame.font.Font(str(self.position_path), size)
        return self.position_fonts[size]
