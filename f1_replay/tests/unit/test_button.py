import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.ui.components.button import Button, ButtonState


def test_hover_fill_animates_forwards_and_backwards() -> None:
    button = Button("start", "START", (0, 0, 300, 60), animation_duration=0.2)
    button.set_state(ButtonState.HOVERED)

    assert button.update(0.1)
    assert button.fill_progress == pytest.approx(0.5)

    button.update(0.1)
    assert button.fill_progress == 1.0

    button.set_state(ButtonState.NORMAL)
    button.update(0.1)
    assert button.fill_progress == pytest.approx(0.5)


def test_focused_button_has_no_hover_fill() -> None:
    button = Button("settings", "SETTINGS", (0, 0, 300, 60))
    button.set_state(ButtonState.FOCUSED)

    button.update(1.0)

    assert button.fill_progress == 0.0


def test_disabled_button_forces_disabled_state() -> None:
    button = Button("exit", "EXIT", (0, 0, 300, 60), enabled=False)

    button.set_state(ButtonState.HOVERED)

    assert button.state == ButtonState.DISABLED


def test_button_draws_each_state() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((320, 80), pygame.SRCALPHA)
    font = pygame.font.Font(None, 28)
    button = Button("start", "START", (0, 0, 300, 60), show_chevron=True)

    for state in ButtonState:
        button.enabled = state != ButtonState.DISABLED
        button.set_state(state)
        button.update(0.2)
        button.draw(surface, pygame.Rect(10, 10, 300, 60), font)

    pygame.quit()


@pytest.mark.parametrize("elapsed", [-1.0, float("nan"), float("inf")])
def test_button_rejects_invalid_elapsed_time(elapsed: float) -> None:
    button = Button("start", "START", (0, 0, 300, 60))

    with pytest.raises(ValueError, match="elapsed_seconds"):
        button.update(elapsed)
