"""Temporary hand-off screen proving that replay data loaded successfully."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

import pygame

from f1_replay.models.replay_loading import LoadedWeekendReplay
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.button import Button, ButtonState


class ReplayReadyAction(str, Enum):
    BACK = "back"


class ReplayReadyScreen:
    """Keep unapproved replay designs out while exposing a verified hand-off."""

    DESIGN_SIZE = (1672, 941)
    BACK_RECT = pygame.Rect(702, 812, 268, 62)

    def __init__(
        self,
        replay: LoadedWeekendReplay,
        *,
        font_path: str | Path | None = None,
    ) -> None:
        self.replay = replay
        self.font_path = resolve_asset(
            Path("fonts") / "Formula1 Display-Regular.ttf"
            if font_path is None
            else font_path
        )
        self._fonts: dict[int, pygame.font.Font] = {}
        self._back_button = Button(
            "back", "BACK TO RACE DETAILS", tuple(self.BACK_RECT)
        )
        self._pressed = False

    def update(self, elapsed_seconds: float) -> None:
        self._back_button.update(elapsed_seconds)

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> ReplayReadyAction | None:
        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_ESCAPE,
            pygame.K_BACKSPACE,
        ):
            return ReplayReadyAction.BACK
        rect = self._button_rect(window_size)
        if event.type == pygame.MOUSEMOTION:
            self._back_button.set_state(
                ButtonState.HOVERED
                if rect.collidepoint(event.pos)
                else ButtonState.NORMAL
            )
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._pressed = rect.collidepoint(event.pos)
            if self._pressed:
                self._back_button.set_state(ButtonState.PRESSED)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            selected = self._pressed and rect.collidepoint(event.pos)
            self._pressed = False
            self._back_button.set_state(ButtonState.NORMAL)
            if selected:
                return ReplayReadyAction.BACK
        return None

    def render(self, surface: pygame.Surface) -> None:
        surface.fill((2, 5, 9))
        scale, offset_x, offset_y = self._layout(surface.get_size())
        sessions = " + ".join(
            session.scheduled_session.display_name for session in self.replay.sessions
        )
        drivers = max(
            (len(session.drivers) for session in self.replay.sessions), default=0
        )
        samples = sum(session.sample_count for session in self.replay.sessions)
        self._text(
            surface,
            "REPLAY DATA READY",
            56,
            196,
            (248, 249, 251),
            scale,
            offset_x,
            offset_y,
        )
        self._text(
            surface,
            self.replay.plan.event_name.upper(),
            35,
            292,
            (255, 35, 43),
            scale,
            offset_x,
            offset_y,
        )
        self._text(
            surface, sessions, 28, 350, (205, 209, 217), scale, offset_x, offset_y
        )
        self._text(
            surface,
            f"{drivers} drivers",
            26,
            488,
            (241, 242, 245),
            scale,
            offset_x,
            offset_y,
        )
        self._text(
            surface,
            f"{samples:,} normalised position samples",
            26,
            535,
            (241, 242, 245),
            scale,
            offset_x,
            offset_y,
        )
        self._text(
            surface,
            "Race, Driver and Pause visuals remain at their design approval gates.",
            21,
            650,
            (154, 159, 170),
            scale,
            offset_x,
            offset_y,
        )
        rect = self._back_button.transformed_rect(scale, offset_x, offset_y)
        self._back_button.draw(surface, rect, self._font(max(12, round(20 * scale))))

    def _text(self, surface, text, size, y, colour, scale, offset_x, offset_y):
        rendered = self._font(max(10, round(size * scale))).render(text, True, colour)
        surface.blit(
            rendered,
            rendered.get_rect(
                center=(round(offset_x + 836 * scale), round(offset_y + y * scale))
            ),
        )

    def _font(self, size: int) -> pygame.font.Font:
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(str(self.font_path), size)
        return self._fonts[size]

    def _button_rect(self, size: tuple[int, int]) -> pygame.Rect:
        scale, x, y = self._layout(size)
        return self._back_button.transformed_rect(scale, x, y)

    @classmethod
    def _layout(cls, size: tuple[int, int]) -> tuple[float, int, int]:
        scale = min(size[0] / cls.DESIGN_SIZE[0], size[1] / cls.DESIGN_SIZE[1])
        return (
            scale,
            round((size[0] - cls.DESIGN_SIZE[0] * scale) / 2),
            round((size[1] - cls.DESIGN_SIZE[1] * scale) / 2),
        )
