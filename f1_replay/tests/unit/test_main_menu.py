import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.ui.components.button import ButtonState
from f1_replay.ui.screens.main_menu import MainMenuAction, MainMenuScreen


@pytest.fixture(scope="module")
def shared_menu() -> MainMenuScreen:
    pygame.init()
    pygame.display.set_mode((1, 1))
    screen = MainMenuScreen(enable_video=False)
    yield screen
    pygame.quit()


@pytest.fixture
def menu(shared_menu: MainMenuScreen) -> MainMenuScreen:
    shared_menu.selected_index = 0
    shared_menu.hovered_index = None
    shared_menu.pressed_index = None
    for button in shared_menu.buttons:
        button.fill_progress = 0.0
    shared_menu._synchronise_button_states()
    return shared_menu


def test_main_menu_defaults_to_start(menu: MainMenuScreen) -> None:
    assert menu.selected_action == MainMenuAction.START


def test_keyboard_navigation_wraps_and_activates(menu: MainMenuScreen) -> None:
    size = (1280, 720)

    menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP), size)
    assert menu.selected_action == MainMenuAction.EXIT

    menu.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN), size)
    assert menu.selected_action == MainMenuAction.START

    action = menu.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
        size,
    )
    assert action == MainMenuAction.START


def test_escape_returns_exit(menu: MainMenuScreen) -> None:
    action = menu.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        (1280, 720),
    )

    assert action == MainMenuAction.EXIT


def test_mouse_hover_and_click_settings(menu: MainMenuScreen) -> None:
    size = (1672, 941)
    settings_position = (800, 695)

    menu.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=settings_position),
        size,
    )
    assert menu.selected_action == MainMenuAction.SETTINGS
    assert menu.buttons[1].state == ButtonState.HOVERED

    pressed_action = menu.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            pos=settings_position,
            button=1,
        ),
        size,
    )
    assert pressed_action is None
    assert menu.buttons[1].state == ButtonState.PRESSED

    action = menu.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=settings_position,
            button=1,
        ),
        size,
    )
    assert action == MainMenuAction.SETTINGS


@pytest.mark.parametrize("size", [(1672, 941), (1280, 720), (1024, 768)])
def test_main_menu_renders_at_supported_window_sizes(
    menu: MainMenuScreen,
    size: tuple[int, int],
) -> None:
    surface = pygame.Surface(size)

    menu.render(surface)

    assert surface.get_size() == size


def test_layout_rejects_non_positive_dimensions() -> None:
    with pytest.raises(ValueError, match="positive dimensions"):
        MainMenuScreen._layout((0, 720))
