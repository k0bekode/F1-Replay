import os
from datetime import date
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.start_menu import (
    StartMenuAction,
    StartMenuScreen,
    StartMenuSection,
)


class FakeCatalog:
    def __init__(self, races: list[RaceSummary]) -> None:
        self.races = races
        self.requested_seasons: list[int] = []

    def races_for_season(self, season: int) -> list[RaceSummary]:
        self.requested_seasons.append(season)
        return self.races


@pytest.fixture
def races() -> list[RaceSummary]:
    return [
        RaceSummary(
            season=2024,
            round_number=1,
            event_name="Bahrain Grand Prix",
            event_date=date(2024, 3, 2),
            country="Bahrain",
            location="Sakhir",
        ),
        RaceSummary(
            season=2024,
            round_number=2,
            event_name="Saudi Arabian Grand Prix",
            event_date=date(2024, 3, 9),
            country="Saudi Arabia",
            location="Jeddah",
        ),
    ]


@pytest.fixture
def screen(races: list[RaceSummary]):
    pygame.init()
    pygame.display.set_mode((1, 1))
    start_menu = StartMenuScreen(
        app_settings=AppSettings(video_background=False),
        catalog=FakeCatalog(races),
    )
    yield start_menu
    start_menu.close()
    pygame.quit()


def test_escape_returns_back(screen: StartMenuScreen) -> None:
    action = screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        (1280, 720),
    )

    assert action == StartMenuAction.BACK


def test_sidebar_keyboard_navigation_wraps(screen: StartMenuScreen) -> None:
    size = (1280, 720)

    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP), size)
    assert screen.selected_section == StartMenuSection.RECENT

    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN), size)
    assert screen.selected_section == StartMenuSection.SEARCH


def test_search_loads_and_selects_a_race(screen: StartMenuScreen) -> None:
    screen._begin_load()
    assert screen._load_future is not None
    screen._load_future.result(timeout=2)
    screen.update(0.016)

    assert len(screen.races) == 2
    action = screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
        (1280, 720),
    )

    assert action == StartMenuAction.RACE_SELECTED
    assert screen.selected_race == screen.races[0]


def test_results_are_grouped_into_three_cards(screen: StartMenuScreen) -> None:
    assert screen.MAX_RESULTS == 3


def test_random_section_creates_featured_race_and_alternatives(
    screen: StartMenuScreen,
) -> None:
    template = screen.catalog.races[0]
    screen.races = [
        RaceSummary(
            season=template.season,
            round_number=round_number,
            event_name=f"Race {round_number}",
            event_date=template.event_date,
            country=template.country,
            location=template.location,
        )
        for round_number in range(1, 7)
    ]

    screen._choose_random()

    assert screen.selected_race is not None
    assert screen.random_featured_index == screen.result_index
    assert len(screen.random_alternative_indices) == 3
    assert len(set(screen.random_alternative_indices)) == 3
    assert screen.random_featured_index not in screen.random_alternative_indices


def test_random_alternative_is_promoted_without_reshuffling_other_rows(
    screen: StartMenuScreen,
) -> None:
    screen.selected_section = StartMenuSection.RANDOM
    screen.races = list(screen.catalog.races)
    screen._choose_random()
    original_race = screen.selected_race
    original_featured_index = screen.random_featured_index
    original_alternatives = list(screen.random_alternative_indices)
    alternative = screen.random_alternative_indices[0]

    alternative_action = screen._activate(f"random_alternative:{alternative}")

    assert alternative_action is None
    assert screen.selected_race == screen.races[alternative]
    assert screen.random_featured_index == alternative
    assert screen.random_alternative_indices[0] == original_featured_index
    assert screen.random_alternative_indices[1:] == original_alternatives[1:]
    assert original_race == screen.races[original_featured_index]


def test_random_select_opens_the_featured_race(screen: StartMenuScreen) -> None:
    screen.selected_section = StartMenuSection.RANDOM
    screen.races = list(screen.catalog.races)
    screen._choose_random()
    featured = screen.selected_race

    action = screen._activate("random_select")

    assert action is StartMenuAction.RACE_SELECTED
    assert screen.selected_race == featured


def test_random_controls_have_distinct_click_targets(screen: StartMenuScreen) -> None:
    screen.selected_section = StartMenuSection.RANDOM
    screen.races = list(screen.catalog.races)
    screen._choose_random()
    alternative = screen.random_alternative_indices[0]

    assert screen._control_at(
        screen._RANDOM_PICK_RECT.center,
        screen.DESIGN_SIZE,
    ) == "random_pick"
    assert screen._control_at(
        screen._RANDOM_SELECT_RECT.center,
        screen.DESIGN_SIZE,
    ) == "random_select"
    assert screen._control_at(
        screen._RANDOM_ALT_RECTS[0].center,
        screen.DESIGN_SIZE,
    ) == f"random_alternative:{alternative}"


def test_bahrain_card_assets_load(screen: StartMenuScreen) -> None:
    race = RaceSummary(
        season=2024,
        round_number=1,
        event_name="Bahrain Grand Prix",
        event_date=date(2024, 3, 2),
        country="Bahrain",
        location="Sakhir",
    )

    assert screen._card_photo(race, (280, 240)) is not None
    assert screen._country_flag(race.country, (28, 18)) is not None
    assert screen._small_track_map(race, (62, 52)) is not None
    assert screen._circuit_name(race) == "Bahrain International Circuit"


def test_card_flag_uses_compatible_svg_rendering(
    screen: StartMenuScreen,
) -> None:
    flag = screen._country_flag("Australia", (128, 64))

    assert flag is not None
    assert any(
        all(channel > 240 for channel in flag.get_at((x, y))[:3])
        for x in range(flag.get_width() // 2, flag.get_width())
        for y in range(flag.get_height())
    )


def test_small_track_svg_is_loaded_as_white(screen: StartMenuScreen) -> None:
    source = screen._asset_source(Path("Tracks") / "Cards - small" / "Bahrain.svg")

    assert source is not None
    outline = pygame.mask.from_surface(source).outline()
    assert outline
    assert source.get_at(outline[0])[:3] == (255, 255, 255)


def test_small_track_map_uses_matching_location_filename(
    screen: StartMenuScreen,
) -> None:
    race = RaceSummary(
        season=2024,
        round_number=3,
        event_name="Australian Grand Prix",
        event_date=date(2024, 3, 24),
        country="Australia",
        location="Melbourne",
    )

    assert screen._small_track_map(race, (85, 67)) is not None


def test_search_input_filters_loaded_races(screen: StartMenuScreen) -> None:
    screen._all_races = list(screen.catalog.races)
    screen.races = list(screen._all_races)
    screen.search_focused = True

    for character in "bahrain":
        screen.handle_event(
            pygame.event.Event(
                pygame.KEYDOWN,
                key=ord(character),
                unicode=character,
            ),
            (1672, 941),
        )

    assert screen.search_query == "bahrain"
    assert [race.event_name for race in screen.races] == ["Bahrain Grand Prix"]
    assert screen.status_message == "Found 1 matching races."


def test_round_selector_moves_in_groups_of_three(screen: StartMenuScreen) -> None:
    template = screen.catalog.races[0]
    screen.races = [
        RaceSummary(
            season=template.season,
            round_number=round_number,
            event_name=f"Race {round_number}",
            event_date=template.event_date,
            country=template.country,
            location=template.location,
        )
        for round_number in range(1, 10)
    ]

    screen._change_result_page(1)

    assert screen.result_index == 3
    assert screen._round_range_label() == "Rounds 4-6"


def test_search_icon_and_input_have_separate_mouse_targets(
    screen: StartMenuScreen,
) -> None:
    assert screen._control_at((1500, 275), (1672, 941)) == "search_submit"
    assert screen._control_at((1100, 275), (1672, 941)) == "search_input"


def test_completed_search_is_discarded_after_season_changes(
    screen: StartMenuScreen,
) -> None:
    screen.selected_season = 2024
    screen._begin_load()
    assert screen._load_future is not None
    screen._load_future.result(timeout=2)
    screen.selected_season = 2023

    screen.update(0.016)

    assert screen._all_races == []
    assert screen.races == []
    assert screen.status_message == "Season changed. Search to load its races."


@pytest.mark.parametrize("size", [(1672, 941), (1280, 720), (1024, 768)])
def test_start_menu_renders_at_supported_sizes(
    screen: StartMenuScreen,
    size: tuple[int, int],
) -> None:
    surface = pygame.Surface(size)

    screen.render(surface)

    assert surface.get_size() == size


def test_layout_rejects_non_positive_dimensions() -> None:
    with pytest.raises(ValueError, match="positive dimensions"):
        StartMenuScreen._layout((0, 720))


@pytest.mark.parametrize("size", [(1672, 941), (1280, 720), (900, 900)])
def test_random_promoted_race_mouse_handoff_at_window_sizes(screen, size):
    screen.selected_section = StartMenuSection.RANDOM
    screen.races = list(screen.catalog.races)
    screen._choose_random()
    alternative = screen.random_alternative_indices[0]
    screen._activate(f"random_alternative:{alternative}")
    target = screen.races[alternative]
    position = screen._transform_rect(screen._RANDOM_SELECT_RECT, size).center
    screen.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position), size)
    action = screen.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position), size)
    assert action == StartMenuAction.RACE_SELECTED
    assert screen.selected_race == target


def test_random_keyboard_does_not_silently_change_featured_race(screen):
    screen.selected_section = StartMenuSection.RANDOM
    screen.races = list(screen.catalog.races)
    screen._choose_random()
    target = screen.selected_race
    screen.hovered_control = "random_pick"
    screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT), screen.DESIGN_SIZE)
    action = screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN), screen.DESIGN_SIZE)
    assert action == StartMenuAction.RACE_SELECTED
    assert screen.selected_race == target


def test_clearing_results_prevents_stale_random_selection(screen):
    screen.races = list(screen.catalog.races)
    screen._choose_random()
    screen._clear_results()
    assert screen.selected_race is None
    assert screen._activate("random_select") is None
