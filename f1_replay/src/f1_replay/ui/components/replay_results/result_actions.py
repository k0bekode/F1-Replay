from __future__ import annotations

from enum import Enum
from pathlib import Path

import pygame

from f1_replay.ui.components.replay_results.image_cache import ImageCache
from f1_replay.ui.replay_theme import ACCENT_RED, BORDER, PANEL_ALT, PRIMARY_TEXT, FontBook


# 
# - replay_results.py ("from f1_replay.ui.components.replay_results.result_actions import ResultAction, ResultActions")


class ResultAction(str, Enum):
    WATCH_AGAIN = "watch_again"
    MAIN_MENU = "main_menu"


class ResultActions:
    def __init__(self, fonts: FontBook, images: ImageCache) -> None:
        self.fonts = fonts
        self.images = images
        self.pointer = None

    def rects(self, rect, scale):
        width = round(250 * scale)
        gap = round(28 * scale)
        left = rect.centerx - width - gap // 2
        return {
            ResultAction.WATCH_AGAIN: pygame.Rect(left, rect.y, width, rect.height),
            ResultAction.MAIN_MENU: pygame.Rect(left + width + gap, rect.y, width, rect.height),
        }

    def handle_event(self, event, rect, scale):
        if hasattr(event, "pos"):
            self.pointer = event.pos
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return ResultAction.WATCH_AGAIN
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return ResultAction.MAIN_MENU
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            for action, target in self.rects(rect, scale).items():
                if target.collidepoint(event.pos):
                    return action
        return None

    def draw(self, surface, rect, scale):
        config = {
            ResultAction.WATCH_AGAIN: ("WATCH AGAIN", Path("icons") / "replay.png"),
            ResultAction.MAIN_MENU: ("MAIN MENU", Path("icons") / "log-out.png"),
        }
        for action, target in self.rects(rect, scale).items():
            hovered = self.pointer is not None and target.collidepoint(self.pointer)
            pygame.draw.rect(surface, PANEL_ALT, target, border_radius=round(7 * scale))
            pygame.draw.rect(surface, ACCENT_RED if hovered else BORDER, target, max(1, round(scale)), border_radius=round(7 * scale))
            label, icon_path = config[action]
            icon = self.images.get(icon_path, round(27 * scale), round(27 * scale))
            text = self.fonts.get(round(15 * scale)).render(label, True, PRIMARY_TEXT)
            total = text.get_width() + (icon.get_width() + round(10 * scale) if icon else 0)
            x = target.centerx - total // 2
            if icon:
                surface.blit(icon, icon.get_rect(midleft=(x, target.centery)))
                x += icon.get_width() + round(10 * scale)
            surface.blit(text, text.get_rect(midleft=(x, target.centery)))
