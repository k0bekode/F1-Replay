#header.py
from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.ui.components.replay_results.image_cache import ImageCache
from f1_replay.ui.replay_theme import ACCENT_RED, PRIMARY_TEXT, FontBook


# 
# - replay_results.py ("from f1_replay.ui.components.replay_results.header import ResultHeader")


class ResultHeader:
    def __init__(self, fonts: FontBook, images: ImageCache) -> None:
        self.fonts = fonts
        self.images = images

    def draw(self, surface, rect, title: str, scale: float) -> None:
        logo = self.images.get(
            Path("Logos") / "F1-REPLAY-Logo-White.png",
            round(210 * scale),
            round(98 * scale),
        )
        if logo is not None:
            surface.blit(logo, logo.get_rect(midtop=(rect.centerx, rect.y)))
        label = self.fonts.get(round(28 * scale)).render(title, True, PRIMARY_TEXT)
        surface.blit(
            label,
            label.get_rect(center=(rect.centerx, round(rect.bottom - 16 * scale))),
        )
        y = rect.bottom - round(14 * scale)
        gap = round(150 * scale)
        pygame.draw.line(surface, ACCENT_RED, (rect.x, y), (rect.centerx - gap, y), max(1, round(scale)))
        pygame.draw.line(surface, ACCENT_RED, (rect.centerx + gap, y), (rect.right, y), max(1, round(scale)))
