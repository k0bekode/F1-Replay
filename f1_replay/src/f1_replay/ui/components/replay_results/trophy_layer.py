from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.ui.components.replay_results.image_cache import ImageCache


# 
# - podium.py ("from f1_replay.ui.components.replay_results.trophy_layer import TrophyLayer")
# - replay_results.py ("from f1_replay.ui.components.replay_results.trophy_layer import TrophyLayer")


class TrophyLayer:
    FILES = {1: "1st.png", 2: "2nd.png", 3: "3rd.png"}

    def __init__(self, images: ImageCache) -> None:
        self.images = images

    def draw(self, surface, rect, position: int, scale: float) -> None:
        filename = self.FILES[position]
        image = self.images.get(
            Path("trophy") / filename,
            rect.width,
            rect.height,
        )
        if image is not None:
            shadow = image.copy()
            shadow.fill((0, 0, 0, 115), special_flags=pygame.BLEND_RGBA_MULT)
            surface.blit(shadow, shadow.get_rect(center=(rect.centerx + 4, rect.centery + 7)))
            surface.blit(image, image.get_rect(center=rect.center))
