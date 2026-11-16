"""Explicit, keyboard-accessible PostgreSQL save permission for a replay."""

from enum import Enum
from pathlib import Path

import pygame


# 
# - start_race_popup.py ("from f1_replay.ui.screens.replay_save_popup import ReplaySaveChoice, ReplaySavePopup")


class ReplaySaveChoice(str, Enum):
    WATCH = "watch"
    SAVE = "save"
    CANCEL = "cancel"


class ReplaySavePopup:
    DESIGN_SIZE = (1672, 941)
    BUTTONS = (
        (ReplaySaveChoice.WATCH, "WATCH WITHOUT SAVING", pygame.Rect(426, 402, 820, 74)),
        (ReplaySaveChoice.SAVE, "SAVE AND WATCH", pygame.Rect(426, 494, 820, 74)),
        (ReplaySaveChoice.CANCEL, "CANCEL", pygame.Rect(426, 586, 820, 64)),
    )

    def __init__(self, session_label: str, font_path: str | Path) -> None:
        self.session_label = session_label
        self.font_path = font_path
        self.focused = ReplaySaveChoice.WATCH
        self._pressed = None
        self._fonts = {}

    @classmethod
    def _layout(cls, size):
        scale = min(size[0] / cls.DESIGN_SIZE[0], size[1] / cls.DESIGN_SIZE[1])
        return scale, (size[0] - cls.DESIGN_SIZE[0] * scale) / 2, (size[1] - cls.DESIGN_SIZE[1] * scale) / 2

    @staticmethod
    def _rect(rect, layout):
        scale, x, y = layout
        return pygame.Rect(round(x + rect.x * scale), round(y + rect.y * scale),
                           round(rect.width * scale), round(rect.height * scale))

    def _at(self, pos, size):
        return next((choice for choice, _, rect in self.BUTTONS
                     if self._rect(rect, self._layout(size)).collidepoint(pos)), None)

    def handle_event(self, event, window_size) -> ReplaySaveChoice | None:
        if event.type == pygame.KEYDOWN:
            if getattr(event, "repeat", False):
                return None
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return ReplaySaveChoice.CANCEL
            if event.key in (pygame.K_y, pygame.K_n):
                return ReplaySaveChoice.SAVE if event.key == pygame.K_y else ReplaySaveChoice.WATCH
            if event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_TAB):
                choices = [row[0] for row in self.BUTTONS]
                backwards = event.key == pygame.K_UP or (
                    event.key == pygame.K_TAB and getattr(event, "mod", 0) & pygame.KMOD_SHIFT)
                self.focused = choices[(choices.index(self.focused) + (-1 if backwards else 1)) % len(choices)]
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.focused
        elif event.type == pygame.MOUSEMOTION:
            self.focused = self._at(event.pos, window_size) or self.focused
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._pressed = self._at(event.pos, window_size)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            choice = self._at(event.pos, window_size)
            activated = choice if choice == self._pressed else None
            self._pressed = None
            return activated
        return None

    def render(self, surface):
        layout = self._layout(surface.get_size())
        scale, ox, oy = layout
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 205))
        surface.blit(shade, (0, 0))
        panel = self._rect(pygame.Rect(336, 222, 1000, 540), layout)
        pygame.draw.rect(surface, (9, 13, 18), panel, border_radius=12)
        pygame.draw.rect(surface, (211, 14, 27), panel, width=2, border_radius=12)

        def text(label, y, size, colour=(237, 237, 239)):
            pixels = max(10, round(size * scale))
            if pixels not in self._fonts:
                self._fonts[pixels] = pygame.font.Font(str(self.font_path), pixels)
            rendered = self._fonts[pixels].render(label, True, colour)
            if rendered.get_width() > panel.width - 32:
                ratio = (panel.width - 32) / rendered.get_width()
                rendered = pygame.transform.smoothscale(rendered,
                    (round(rendered.get_width() * ratio), max(1, round(rendered.get_height() * ratio))))
            surface.blit(rendered, rendered.get_rect(center=(round(ox + 836 * scale), round(oy + y * scale))))

        text("SAVE THIS REPLAY TO DATABASE?", 277, 31)
        text(self.session_label, 326, 23)
        text("Reuse saved sessions; fetch any missing sessions.", 365, 20, (180, 187, 198))
        for choice, label, rect in self.BUTTONS:
            target = self._rect(rect, layout)
            active = self.focused == choice
            pygame.draw.rect(surface, (49, 16, 24) if active else (17, 22, 29), target, border_radius=5)
            pygame.draw.rect(surface, (255, 25, 39) if active else (74, 82, 92), target, width=2, border_radius=5)
            text(label, rect.centery, 24)
        text("Only Save and watch adds missing replays to Database.", 691, 19, (180, 187, 198))
