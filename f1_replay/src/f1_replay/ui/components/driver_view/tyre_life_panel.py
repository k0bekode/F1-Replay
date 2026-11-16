"""Per-wheel tyre-set life panel for Driver View."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.driver_view import TyreState
from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE, panel, value
from f1_replay.ui.replay_theme import FontBook


# 
# - session_rail.py ("from f1_replay.ui.components.driver_view.tyre_life_panel import TyreLifePanel")


class TyreLifePanel:
    BORDERED = False

    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self._images: dict[Path, pygame.Surface] = {}
        self._scaled: dict[tuple[Path, tuple[int, int]], pygame.Surface] = {}

    def draw(self, surface, rect, tyre: TyreState, scale=1.0) -> None:
        panel(surface, rect, border=self.BORDERED)
        heading = f"TYRE SET LIFE · STINT {value(tyre.stint_number)}"
        surface.blit(
            self.fonts.get(round(10 * scale)).render(heading, True, MUTED),
            (rect.x + 12, rect.y + 9),
        )
        labels = ("FL", "FR", "RL", "RR")
        content_top = rect.y + round(31 * scale)
        content_bottom = rect.bottom - round(13 * scale)
        cell_width = rect.width / 2
        cell_height = max(1, (content_bottom - content_top) / 2)
        for index, (label, path) in enumerate(zip(labels, tyre.wheel_images)):
            cell = pygame.Rect(
                round(rect.x + (index % 2) * cell_width),
                round(content_top + (index // 2) * cell_height),
                round(cell_width),
                round(cell_height),
            )
            target = pygame.Rect(0, 0, round(55 * scale), round(55 * scale))
            target.midleft = (cell.x + round(8 * scale), cell.centery)
            image = self._scaled_image(path, target.size)
            if image is None:
                pygame.draw.circle(surface, MUTED, target.center, round(22 * scale), 2)
            else:
                surface.blit(image, target)
            text_x = target.right + round(7 * scale)
            label_image = self.fonts.get(round(12 * scale)).render(label, True, WHITE)
            surface.blit(
                label_image,
                label_image.get_rect(bottomleft=(text_x, cell.centery - round(scale))),
            )
            age = "--" if tyre.tyre_laps is None else f"{tyre.tyre_laps} LAPS"
            surface.blit(
                self.fonts.get(round(11 * scale)).render(age, True, MUTED),
                (text_x, cell.centery + round(3 * scale)),
            )

    def _load(self, path: Path | None) -> pygame.Surface | None:
        if path is None:
            return None
        try:
            if path not in self._images:
                self._images[path] = pygame.image.load(str(path))
            return self._images[path]
        except (OSError, pygame.error):
            return None

    def _scaled_image(
        self, path: Path | None, size: tuple[int, int]
    ) -> pygame.Surface | None:
        source = self._load(path)
        if source is None or path is None:
            return None
        key = (path, size)
        if key not in self._scaled:
            self._scaled[key] = pygame.transform.smoothscale(source, size)
        return self._scaled[key]
