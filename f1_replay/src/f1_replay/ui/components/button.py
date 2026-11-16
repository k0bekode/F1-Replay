"""Reusable animated button component."""

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite

import pygame


# 
# - __init__.py ("from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle")
# - main_menu.py ("from f1_replay.ui.components.button import Button, ButtonState")
# - menu.py ("from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle")
# - replay_loading.py ("from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle")
# - replay_ready.py ("from f1_replay.ui.components.button import Button, ButtonState")
# - start_race_popup.py ("from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle")


class ButtonState(str, Enum):
    NORMAL = "normal"
    HOVERED = "hovered"
    FOCUSED = "focused"
    PRESSED = "pressed"
    DISABLED = "disabled"


@dataclass(frozen=True)
class ButtonStyle:
    normal_background: tuple[int, int, int] = (7, 8, 11)
    normal_border: tuple[int, int, int] = (57, 59, 65)
    normal_text: tuple[int, int, int] = (188, 190, 195)
    active_border: tuple[int, int, int] = (255, 28, 28)
    active_text: tuple[int, int, int] = (255, 255, 255)
    animated_fill: tuple[int, int, int] = (112, 0, 8)
    pressed_fill: tuple[int, int, int] = (145, 0, 8)
    disabled_background: tuple[int, int, int] = (17, 18, 21)
    disabled_border: tuple[int, int, int] = (43, 44, 48)
    disabled_text: tuple[int, int, int] = (93, 95, 100)
    corner_radius_ratio: float = 0.10
    border_width_ratio: float = 0.025


@dataclass
class Button:
    """A scalable button with independent state and hover-fill animation."""

    button_id: str
    label: str
    design_rect: tuple[int, int, int, int]
    style: ButtonStyle = field(default_factory=ButtonStyle)
    state: ButtonState = ButtonState.NORMAL
    enabled: bool = True
    show_chevron: bool = False
    animation_duration: float = 0.18
    fill_progress: float = 0.0

    def __post_init__(self) -> None:
        if not self.button_id:
            raise ValueError("button_id must not be empty")
        if not self.label:
            raise ValueError("label must not be empty")
        if (
            isinstance(self.animation_duration, bool)
            or not isinstance(self.animation_duration, (int, float))
            or not isfinite(float(self.animation_duration))
            or self.animation_duration <= 0
        ):
            raise ValueError("animation_duration must be finite and greater than 0")

    def set_state(self, state: ButtonState) -> None:
        if not isinstance(state, ButtonState):
            raise TypeError("state must be a ButtonState")
        self.state = ButtonState.DISABLED if not self.enabled else state

    def update(self, elapsed_seconds: float) -> bool:
        """Advance the hover animation and report whether its visual changed."""
        if isinstance(elapsed_seconds, bool) or not isinstance(
            elapsed_seconds,
            (int, float),
        ):
            raise TypeError("elapsed_seconds must be numeric and not Boolean")
        elapsed_seconds = float(elapsed_seconds)
        if not isfinite(elapsed_seconds) or elapsed_seconds < 0:
            raise ValueError("elapsed_seconds must be finite and at least 0")

        target = (
            1.0 if self.state in (ButtonState.HOVERED, ButtonState.PRESSED) else 0.0
        )
        previous = self.fill_progress
        step = elapsed_seconds / self.animation_duration
        if self.fill_progress < target:
            self.fill_progress = min(target, self.fill_progress + step)
        elif self.fill_progress > target:
            self.fill_progress = max(target, self.fill_progress - step)
        return self.fill_progress != previous

    def transformed_rect(
        self,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> pygame.Rect:
        x, y, width, height = self.design_rect
        return pygame.Rect(
            round(offset_x + x * scale),
            round(offset_y + y * scale),
            max(1, round(width * scale)),
            max(1, round(height * scale)),
        )

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        font: pygame.font.Font,
    ) -> None:
        """Draw the current state without allocating an external glow surface."""
        style = self.style
        disabled = self.state == ButtonState.DISABLED or not self.enabled
        active = self.state in (
            ButtonState.HOVERED,
            ButtonState.FOCUSED,
            ButtonState.PRESSED,
        )
        background = style.disabled_background if disabled else style.normal_background
        border = (
            style.disabled_border
            if disabled
            else style.active_border
            if active
            else style.normal_border
        )
        text_colour = (
            style.disabled_text
            if disabled
            else style.active_text
            if active
            else style.normal_text
        )
        corner_radius = max(6, round(rect.height * style.corner_radius_ratio))
        border_width = max(1, round(rect.height * style.border_width_ratio))

        pygame.draw.rect(
            surface,
            background,
            rect,
            border_radius=corner_radius,
        )
        if not disabled and self.fill_progress > 0:
            previous_clip = surface.get_clip()
            fill_width = max(1, round(rect.width * self.fill_progress))
            surface.set_clip(
                previous_clip.clip(
                    pygame.Rect(rect.x, rect.y, fill_width, rect.height),
                )
            )
            pygame.draw.rect(
                surface,
                (
                    style.pressed_fill
                    if self.state == ButtonState.PRESSED
                    else style.animated_fill
                ),
                rect,
                border_radius=corner_radius,
            )
            surface.set_clip(previous_clip)

        pygame.draw.rect(
            surface,
            border,
            rect,
            width=border_width,
            border_radius=corner_radius,
        )

        label = font.render(self.label, True, text_colour)
        label_rect = label.get_rect(center=rect.center)
        if self.state == ButtonState.PRESSED:
            label_rect.move_ip(0, max(1, round(rect.height * 0.025)))
        surface.blit(label, label_rect)

        if self.show_chevron and active and not disabled:
            chevron_x = rect.right - round(rect.height * 0.30)
            chevron_y = rect.centery
            chevron_size = max(6, round(rect.height * 0.11))
            pygame.draw.lines(
                surface,
                (255, 235, 235) if self.fill_progress > 0.65 else style.active_border,
                False,
                [
                    (chevron_x - chevron_size, chevron_y - chevron_size),
                    (chevron_x, chevron_y),
                    (chevron_x - chevron_size, chevron_y + chevron_size),
                ],
                width=max(2, round(rect.height * 0.035)),
            )
