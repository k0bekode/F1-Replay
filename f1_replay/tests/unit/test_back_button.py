import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.ui.components.back_button import BackButton


@pytest.fixture
def button() -> BackButton:
    pygame.init()
    pygame.display.set_mode((1, 1))
    button = BackButton(pygame.font.get_default_font())
    yield button
    pygame.quit()


def test_back_button_renders(button: BackButton) -> None:
    surface = pygame.Surface((800, 400), pygame.SRCALPHA)

    button.draw(surface, 1.0, 0, 0)

    assert surface.get_size() == (800, 400)


def test_back_button_renders_at_different_scales(button: BackButton) -> None:
    surface = pygame.Surface((800, 400), pygame.SRCALPHA)

    button.draw(surface, 0.5, 10, 10)
    button.draw(surface, 1.0, 0, 0)

    assert surface.get_size() == (800, 400)


def test_back_button_rejects_empty_label() -> None:
    with pytest.raises(ValueError, match="label"):
        BackButton(pygame.font.get_default_font(), label="")


def test_back_button_draws_hovered_and_normal(button: BackButton) -> None:
    surface = pygame.Surface((800, 400), pygame.SRCALPHA)

    button.hovered = True
    button.draw(surface, 1.0, 0, 0)
    button.hovered = False
    button.draw(surface, 1.0, 0, 0)

    assert surface.get_size() == (800, 400)
