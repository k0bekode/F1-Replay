"""Position-number and movement-icon renderer for the timing tower."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.models.replay_page import (
    PositionMovementDirection,
    TimingTowerRowFrame,
)
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.replay_theme import FontBook


# 
# - timing_tower.py ("from f1_replay.ui.components.race_replay.timing_tower_position_marker import (")


class TimingTowerPositionMarker:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self._fonts = fonts or FontBook()
        self._sources: dict[Path, pygame.Surface | None] = {}
        self._scaled: dict[tuple[Path, int, int], pygame.Surface | None] = {}

    def draw(
        self,
        surface: pygame.Surface,
        row: TimingTowerRowFrame,
        centre: tuple[int, int],
        bounds: pygame.Rect,
        width_scale: float,
    ) -> None:
        relative = self._relative_asset(row)
        # The supplied files are already square artwork. Render the complete
        # image into one identical box; cropping glyphs made 2–9 and the
        # movement arrows much larger than P1.
        icon_size = 27
        if relative is not None:
            target_size = max(
                1,
                min(
                    round(icon_size * width_scale),
                    bounds.height - max(2, round(2 * width_scale)),
                ),
            )
            image = self._load(
                relative,
                target_size,
                target_size,
            )
            if image is not None:
                surface.blit(image, image.get_rect(center=centre))
                return
        text = row.display_position or str(row.position)
        font = self._fonts.get(max(8, min(round(14 * width_scale), bounds.height - 4)))
        label = font.render(text, True, (245, 245, 245))
        surface.blit(label, label.get_rect(center=centre))

    @staticmethod
    def _relative_asset(row: TimingTowerRowFrame) -> Path | None:
        if row.movement_direction is PositionMovementDirection.UP:
            return Path("positions") / "moved_up.png"
        if row.movement_direction is PositionMovementDirection.DOWN:
            return Path("positions") / "move_down.png"
        return Path("positions") / f"{row.display_position or row.position}.png"

    def _load(
        self,
        relative: Path,
        maximum_width: int,
        maximum_height: int,
    ) -> pygame.Surface | None:
        key = (relative, maximum_width, maximum_height)
        if key in self._scaled:
            return self._scaled[key]
        if relative not in self._sources:
            try:
                source = pygame.image.load(str(resolve_asset(relative))).convert_alpha()
            except (FileNotFoundError, OSError, pygame.error):
                source = None
            self._sources[relative] = source
        source = self._sources[relative]
        if source is None:
            self._scaled[key] = None
            return None
        image = pygame.transform.smoothscale(
            source,
            (maximum_width, maximum_height),
        )
        self._scaled[key] = image
        return image
