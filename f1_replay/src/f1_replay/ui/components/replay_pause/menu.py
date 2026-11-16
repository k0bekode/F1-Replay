"""Keyboard and pointer driven action rail for the replay pause screen."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar

import pygame

from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle
from f1_replay.ui.replay_theme import FontBook


# 
# - replay_pause.py ("from f1_replay.ui.components.replay_pause.menu import (")


class PauseMenuAction(str, Enum):
    CONTINUE = "continue"
    RESTART = "restart"
    EXIT_MAIN_MENU = "exit_main_menu"


@dataclass(frozen=True)
class PauseMenuItem:
    action: PauseMenuAction
    label: str


class ReplayPauseMenu:
    """Own action focus, hover, pressed state, and activation semantics."""

    ICON_FILES: ClassVar[dict[PauseMenuAction, str]] = {
        PauseMenuAction.CONTINUE: "play.png",
        PauseMenuAction.RESTART: "replay.png",
        PauseMenuAction.EXIT_MAIN_MENU: "log-out.png",
    }

    ITEMS = (
        PauseMenuItem(PauseMenuAction.CONTINUE, "CONTINUE REPLAY"),
        PauseMenuItem(PauseMenuAction.RESTART, "RESTART REPLAY"),
        PauseMenuItem(PauseMenuAction.EXIT_MAIN_MENU, "EXIT TO MAIN MENU"),
    )
    DESIGN_RECTS = (
        pygame.Rect(34, 195, 432, 130),
        pygame.Rect(34, 347, 432, 130),
        pygame.Rect(34, 499, 432, 130),
    )

    def __init__(
        self,
        fonts: FontBook,
        accent_colour: tuple[int, int, int] = (244, 21, 29),
    ) -> None:
        self.fonts = fonts
        self.accent_colour = accent_colour
        self.focus_index = 0
        self._pressed_index: int | None = None
        self._icons = {
            action: self._load_icon(filename)
            for action, filename in self.ICON_FILES.items()
        }
        self._scaled_icons: dict[
            tuple[PauseMenuAction, int, tuple[int, int, int]], pygame.Surface
        ] = {}
        style = ButtonStyle(
            normal_background=(4, 8, 13),
            normal_border=(37, 42, 48),
            normal_text=(238, 239, 241),
            active_border=accent_colour,
            active_text=(255, 255, 255),
            animated_fill=(34, 3, 7),
            pressed_fill=(62, 4, 8),
            corner_radius_ratio=0.08,
            border_width_ratio=0.018,
        )
        self.buttons = [
            Button(item.action.value, item.label, tuple(rect), style=style)
            for item, rect in zip(self.ITEMS, self.DESIGN_RECTS, strict=True)
        ]
        self._sync_states(None)

    @property
    def focused_action(self) -> PauseMenuAction:
        return self.ITEMS[self.focus_index].action

    def update(self, elapsed_seconds: float) -> None:
        for button in self.buttons:
            button.update(elapsed_seconds)

    def handle_event(
        self,
        event: pygame.event.Event,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> PauseMenuAction | None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_LEFT):
                self.focus_index = (self.focus_index - 1) % len(self.ITEMS)
                self._sync_states(None)
            elif event.key in (pygame.K_DOWN, pygame.K_RIGHT, pygame.K_TAB):
                direction = -1 if event.mod & pygame.KMOD_SHIFT else 1
                self.focus_index = (self.focus_index + direction) % len(self.ITEMS)
                self._sync_states(None)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return self.focused_action
            return None

        pointer = getattr(event, "pos", None)
        hovered = self._hit_test(pointer, scale, offset_x, offset_y)
        if event.type == pygame.MOUSEMOTION:
            if hovered is not None:
                self.focus_index = hovered
            self._sync_states(hovered)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._pressed_index = hovered
            self._sync_states(hovered, pressed=hovered)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            pressed = self._pressed_index
            self._pressed_index = None
            self._sync_states(hovered)
            if pressed is not None and pressed == hovered:
                self.focus_index = pressed
                return self.ITEMS[pressed].action
        return None

    def draw(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        for index, (item, button) in enumerate(
            zip(self.ITEMS, self.buttons, strict=True)
        ):
            rect = button.transformed_rect(scale, offset_x, offset_y)
            self._draw_button(surface, button, item.label, rect, scale)
            icon_center = (rect.x + round(50 * scale), rect.centery)
            radius = max(12, round(21 * scale))
            colour = (
                self.accent_colour if index == self.focus_index else (235, 236, 239)
            )
            icon = self._icon(item.action, max(24, radius * 2), colour)
            if icon is not None:
                surface.blit(icon, icon.get_rect(center=icon_center))

    def _draw_button(
        self,
        surface: pygame.Surface,
        button: Button,
        label: str,
        rect: pygame.Rect,
        scale: float,
    ) -> None:
        active = button.state in (
            ButtonState.HOVERED,
            ButtonState.FOCUSED,
            ButtonState.PRESSED,
        )
        radius = max(6, round(10 * scale))
        pygame.draw.rect(surface, (4, 8, 13), rect, border_radius=radius)
        if button.fill_progress > 0:
            previous_clip = surface.get_clip()
            surface.set_clip(
                previous_clip.clip(
                    pygame.Rect(
                        rect.x,
                        rect.y,
                        max(1, round(rect.width * button.fill_progress)),
                        rect.height,
                    )
                )
            )
            pygame.draw.rect(surface, (34, 3, 7), rect, border_radius=radius)
            surface.set_clip(previous_clip)
        pygame.draw.rect(
            surface,
            self.accent_colour if active else (37, 42, 48),
            rect,
            width=max(1, round((2 if active else 1) * scale)),
            border_radius=radius,
        )
        text = self.fonts.get(round(22 * scale)).render(
            label,
            True,
            (255, 255, 255) if active else (238, 239, 241),
        )
        surface.blit(
            text,
            text.get_rect(midleft=(rect.x + round(101 * scale), rect.centery)),
        )

    @staticmethod
    def _load_icon(filename: str) -> pygame.Surface | None:
        try:
            return pygame.image.load(str(resolve_asset(Path("icons") / filename)))
        except (FileNotFoundError, pygame.error):
            return None

    def _icon(
        self,
        action: PauseMenuAction,
        size: int,
        colour: tuple[int, int, int],
    ) -> pygame.Surface | None:
        source = self._icons.get(action)
        if source is None:
            return None
        key = (action, size, colour)
        cached = self._scaled_icons.get(key)
        if cached is not None:
            return cached
        fitted = pygame.transform.smoothscale(source, (size, size))
        tinted = pygame.Surface((size, size), pygame.SRCALPHA)
        tinted.fill((*colour, 255))
        alpha = pygame.surfarray.array_alpha(fitted)
        pygame.surfarray.pixels_alpha(tinted)[:] = alpha
        self._scaled_icons[key] = tinted
        return tinted

    def _hit_test(
        self,
        pos: tuple[int, int] | None,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> int | None:
        if pos is None:
            return None
        for index, button in enumerate(self.buttons):
            if button.transformed_rect(scale, offset_x, offset_y).collidepoint(pos):
                return index
        return None

    def _sync_states(
        self,
        hovered: int | None,
        *,
        pressed: int | None = None,
    ) -> None:
        for index, button in enumerate(self.buttons):
            if index == pressed:
                button.set_state(ButtonState.PRESSED)
            elif index == hovered:
                button.set_state(ButtonState.HOVERED)
            elif index == self.focus_index:
                button.set_state(ButtonState.FOCUSED)
            else:
                button.set_state(ButtonState.NORMAL)
