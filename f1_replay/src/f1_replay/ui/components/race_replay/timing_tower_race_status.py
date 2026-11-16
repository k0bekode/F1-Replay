"""Global race-status panel visually attached beneath the timing tower."""

from __future__ import annotations

import pygame

from f1_replay.models.replay_page import RaceFlagPresentationFrame, RaceFlagState
from f1_replay.ui.replay_theme import FontBook


_BACKGROUND = (8, 12, 18)
_TEXT = (245, 245, 245)
_COLOURS = {
    RaceFlagState.YELLOW: (255, 214, 10),
    RaceFlagState.SAFETY_CAR: (255, 214, 10),
    RaceFlagState.VIRTUAL_SAFETY_CAR: (255, 164, 28),
    RaceFlagState.VSC_ENDING: (255, 164, 28),
    RaceFlagState.RED_FLAG: (255, 42, 42),
    RaceFlagState.CHEQUERED: (245, 245, 245),
}


class TimingTowerRaceStatus:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self._fonts = fonts or FontBook()

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: RaceFlagPresentationFrame,
    ) -> None:
        if not frame.show_status_panel or rect.width < 1 or rect.height < 1:
            return
        colour = _COLOURS.get(frame.state, (220, 224, 230))
        radius = max(4, round(rect.width * 0.022))
        pygame.draw.rect(surface, _BACKGROUND, rect, border_radius=radius)
        pygame.draw.rect(
            surface, colour, rect, width=max(2, rect.width // 120), border_radius=radius
        )
        accent = pygame.Rect(
            rect.x + 1, rect.y + 1, max(4, rect.width // 40), rect.height - 2
        )
        pygame.draw.rect(surface, colour, accent, border_radius=max(2, radius - 1))
        font = self._fonts.get(
            max(11, min(rect.height // 3, round(rect.width * 0.065)))
        )
        label = font.render(frame.label, True, _TEXT)
        surface.blit(label, label.get_rect(midleft=(accent.right + 10, rect.centery)))
