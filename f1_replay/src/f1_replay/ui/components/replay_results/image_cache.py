#image_cache.py
from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.ui.assets import resolve_asset


# 
# - classification_table.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - header.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - podium.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - replay_results.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - replay_transition.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - result_actions.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - result_statistics.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")
# - trophy_layer.py ("from f1_replay.ui.components.replay_results.image_cache import ImageCache")


class ImageCache:
    def __init__(self) -> None:
        self._sources: dict[Path, pygame.Surface | None] = {}
        self._scaled: dict[tuple[Path, int, int], pygame.Surface | None] = {}
        self._tinted: dict[tuple[Path, int, int, tuple[int, int, int]], pygame.Surface | None] = {}

    def get(self, relative: str | Path, width: int, height: int):
        relative = Path(relative)
        key = (relative, max(1, width), max(1, height))
        if key in self._scaled:
            return self._scaled[key]
        if relative not in self._sources:
            try:
                self._sources[relative] = pygame.image.load(
                    str(resolve_asset(relative))
                ).convert_alpha()
            except (FileNotFoundError, pygame.error):
                self._sources[relative] = None
        source = self._sources[relative]
        if source is None:
            self._scaled[key] = None
            return None
        ratio = min(width / source.get_width(), height / source.get_height())
        size = (
            max(1, round(source.get_width() * ratio)),
            max(1, round(source.get_height() * ratio)),
        )
        image = pygame.transform.smoothscale(source, size)
        self._scaled[key] = image
        return image

    def get_tinted(self, relative: str | Path, width: int, height: int, colour: tuple[int, int, int]):
        """Like get(), but overwrites the icon's RGB channels with `colour` while
        keeping its original alpha (i.e. its shape/edges) untouched.

        Fixes icons that were exported with a near-black fill on a transparent
        background — those are effectively invisible on a dark UI. This makes
        them render in whatever colour you want regardless of the source fill.
        """
        relative = Path(relative)
        key = (relative, max(1, width), max(1, height), tuple(colour))
        if key in self._tinted:
            return self._tinted[key]
        base = self.get(relative, width, height)
        if base is None:
            self._tinted[key] = None
            return None
        tinted = base.copy()
        pixels = pygame.surfarray.pixels3d(tinted)
        pixels[:, :, 0] = colour[0]
        pixels[:, :, 1] = colour[1]
        pixels[:, :, 2] = colour[2]
        del pixels  # release the surface lock
        self._tinted[key] = tinted
        return tinted

    def team_logo(self, team_name: str, width: int, height: int):
        """Resolve a team's logo from assets/Logos/Teams/{team}/{team} Logo.png,
        where {team} is used verbatim as both the folder name and file prefix
        (matches your existing asset layout, e.g. .../Teams/Audi/Audi Logo.png).
        """
        team = team_name.strip()
        relative = Path("Logos") / "Teams" / team / f"{team} Logo.png"
        return self.get(relative, width, height)
