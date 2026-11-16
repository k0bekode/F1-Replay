import os
from datetime import UTC, datetime

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.models.replay_session import (
    ReplayOptionAvailability,
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayAvailability,
)
from f1_replay.ui.components.button import Button
from f1_replay.ui.screens.start_race_popup import (
    StartRacePopup,
    StartRacePopupAction,
    StartRacePopupResult,
)


@pytest.fixture(autouse=True)
def pygame_display() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


def _availability(*, sprint_available: bool) -> WeekendReplayAvailability:
    race = ReplaySession(
        ReplaySessionType.RACE,
        5,
        datetime(2026, 7, 5, 14, 0, tzinfo=UTC),
    )
    sprint = ReplaySession(
        ReplaySessionType.SPRINT,
        3,
        datetime(2026, 7, 4, 14, 0, tzinfo=UTC),
    )
    return WeekendReplayAvailability(
        2026,
        12,
        "British Grand Prix",
        (
            ReplayOptionAvailability(
                ReplayScope.RACE_ONLY,
                True,
                (race,),
            ),
            ReplayOptionAvailability(
                ReplayScope.SPRINT_ONLY,
                sprint_available,
                (sprint,) if sprint_available else (),
                None if sprint_available else "No Sprint at this event.",
            ),
            ReplayOptionAvailability(
                ReplayScope.FULL,
                True,
                (sprint, race) if sprint_available else (race,),
            ),
        ),
    )


def test_full_race_is_selected_by_default() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))

    assert popup.selected_scope is ReplayScope.FULL


def test_popup_uses_complete_svg_artwork_and_vertical_card_column() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))

    assert all(
        definition.image_name.endswith(".svg")
        for definition in popup._CARD_DEFINITIONS
    )
    assert all(image.get_size() == (1672, 941) for image in popup._images.values())
    assert all(rect.width > 0 for rect in popup.card_rects().values())


def test_footer_uses_supplied_arrow_icon_assets() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))

    assert set(popup._button_icons) == {"cancel", "start"}
    assert all(icon.get_bounding_rect().width > 0 for icon in popup._button_icons.values())
    assert isinstance(popup._cancel_button, Button)
    assert isinstance(popup._start_button, Button)


def test_card_artwork_has_no_red_diagonal_separator() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))
    card = popup._card_surface(ReplayScope.RACE_ONLY, (900, 190))

    # This point sat on the previous diagonal red separator.
    assert card.get_at((486, 95)).r < 50





def test_keyboard_navigation_skips_unavailable_sprint() -> None:
    popup = StartRacePopup(_availability(sprint_available=False))

    popup.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP),
        popup.DESIGN_SIZE,
    )

    assert popup.selected_scope is ReplayScope.RACE_ONLY


def test_enter_opens_save_choice_before_starting_selected_replay() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))

    result = popup.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
        popup.DESIGN_SIZE,
    )

    assert result is None
    assert popup._save_popup is not None
    result = popup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_n), popup.DESIGN_SIZE)
    assert result == StartRacePopupResult(
        StartRacePopupAction.START_REPLAY,
        ReplayScope.FULL,
    )


def test_save_choice_authorises_saving_and_keeps_selected_scope():
    popup = StartRacePopup(_availability(sprint_available=True))
    popup.selected_scope = ReplayScope.SPRINT_ONLY
    popup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), popup.DESIGN_SIZE)
    result = popup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_y), popup.DESIGN_SIZE)
    assert result == StartRacePopupResult(StartRacePopupAction.START_REPLAY, ReplayScope.SPRINT_ONLY, True)


def test_cancel_save_choice_returns_to_selection_without_loading():
    popup = StartRacePopup(_availability(sprint_available=True))
    popup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), popup.DESIGN_SIZE)
    assert popup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), popup.DESIGN_SIZE) is None
    assert popup._save_popup is None
    assert popup.selected_scope is ReplayScope.FULL


@pytest.mark.parametrize("size", [(1672, 941), (1280, 720), (900, 900)])
def test_save_modal_scaled_mouse_hitboxes_and_render(size):
    from f1_replay.ui.screens.replay_save_popup import ReplaySavePopup, ReplaySaveChoice
    popup = StartRacePopup(_availability(sprint_available=True))
    popup.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), size)
    popup.render(pygame.Surface(size))
    modal = popup._save_popup
    rect = next(rect for choice, _, rect in ReplaySavePopup.BUTTONS if choice is ReplaySaveChoice.SAVE)
    pos = modal._rect(rect, modal._layout(size)).center
    popup.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos), size)
    result = popup.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos), size)
    assert result.save_requested is True


def test_escape_cancels_without_a_scope() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))

    result = popup.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        popup.DESIGN_SIZE,
    )

    assert result == StartRacePopupResult(StartRacePopupAction.CANCEL)


def test_mouse_click_selects_an_available_card() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))
    position = popup.card_rects()[ReplayScope.SPRINT_ONLY].center

    popup.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position),
        popup.DESIGN_SIZE,
    )
    result = popup.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position),
        popup.DESIGN_SIZE,
    )

    assert result is None
    assert popup.selected_scope is ReplayScope.SPRINT_ONLY


def test_mouse_click_cannot_select_an_unavailable_card() -> None:
    popup = StartRacePopup(_availability(sprint_available=False))
    card_map = popup.card_rects()
    if ReplayScope.SPRINT_ONLY in card_map:
        position = card_map[ReplayScope.SPRINT_ONLY].center
        popup.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position),
            popup.DESIGN_SIZE,
        )
        popup.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position),
            popup.DESIGN_SIZE,
        )
        assert popup.selected_scope is not ReplayScope.SPRINT_ONLY


def test_render_supports_design_and_smaller_window_sizes() -> None:
    popup = StartRacePopup(_availability(sprint_available=True))

    design_surface = pygame.Surface(popup.DESIGN_SIZE)
    small_surface = pygame.Surface((1280, 720))
    popup.render(design_surface)
    popup.render(small_surface)

    assert design_surface.get_at((836, 70)) != pygame.Color(0, 0, 0, 255)
    assert small_surface.get_bounding_rect().size == small_surface.get_size()


def test_result_rejects_invalid_action_scope_combinations() -> None:
    with pytest.raises(ValueError, match="requires"):
        StartRacePopupResult(StartRacePopupAction.START_REPLAY)

    with pytest.raises(ValueError, match="cannot include"):
        StartRacePopupResult(
            StartRacePopupAction.CANCEL,
            ReplayScope.RACE_ONLY,
        )
