"""Tyre-compound card for Driver View."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.driver_view import TyreState
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE, panel
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.tyre_compound_card import TyreCompoundCard")


COMPOUND_COLOURS = {
    "SOFT": (255, 30, 42),
    "MEDIUM": (255, 218, 0),
    "HARD": (238, 238, 238),
    "INTERMEDIATE": (0, 210, 80),
    "WET": (0, 118, 255),
}
COMPOUND_FILES = {
    "SOFT": "soft.png",
    "MEDIUM": "medium.png",
    "HARD": "hard.png",
    "INTERMEDIATE": "intermediate.png",
    "WET": "full wet.png",
}


class TyreCompoundCard:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self._images: dict[Path, pygame.Surface | None] = {}
        self._scaled: dict[tuple[Path, tuple[int, int]], pygame.Surface] = {}

    def draw(self, surface, rect, tyre: TyreState, scale=1.0) -> None:
        panel(surface, rect, border=False)
        title = self.fonts.get(round(12 * scale)).render("TYRE COMPOUND", True, MUTED)
        surface.blit(title, title.get_rect(midtop=(rect.centerx, rect.y + 14 * scale)))
        compound = tyre.compound.upper() if tyre.compound else None
        colour = COMPOUND_COLOURS.get(compound or "", MUTED)
        tyre_rect = pygame.Rect(
            rect.x + round(64 * scale),
            rect.y + round(45 * scale),
            round(61 * scale),
            round(61 * scale),
        )
        image = self._scaled_compound_image(compound, tyre_rect.size)
        if image is not None:
            surface.blit(image, tyre_rect)
        else:
            radius = round(22 * scale)
            pygame.draw.circle(surface, (8, 8, 10), tyre_rect.center, radius)
            pygame.draw.circle(
                surface, colour, tyre_rect.center, radius, max(2, round(4 * scale))
            )
            text = self.fonts.get(round(15 * scale)).render(
                "--" if not compound else compound[0], True, WHITE
            )
            surface.blit(text, text.get_rect(center=tyre_rect.center))
        surface.blit(
            self.fonts.get(round(21 * scale)).render(
                compound or "UNAVAILABLE", True, colour
            ),
            (rect.x + round(142 * scale), rect.y + round(63 * scale)),
        )

    def _compound_image(self, compound: str | None) -> pygame.Surface | None:
        filename = COMPOUND_FILES.get(compound or "")
        if filename is None:
            return None
        try:
            path = resolve_asset(Path("tyres") / filename)
        except FileNotFoundError:
            return None
        if path not in self._images:
            try:
                self._images[path] = pygame.image.load(str(path))
            except (OSError, pygame.error):
                self._images[path] = None
        return self._images[path]

    def _scaled_compound_image(
        self, compound: str | None, size: tuple[int, int]
    ) -> pygame.Surface | None:
        source = self._compound_image(compound)
        if source is None:
            return None
        filename = COMPOUND_FILES.get(compound or "")
        if filename is None:
            return None
        path = resolve_asset(Path("tyres") / filename)
        key = (path, size)
        if key not in self._scaled:
            self._scaled[key] = pygame.transform.smoothscale(source, size)
        return self._scaled[key]
