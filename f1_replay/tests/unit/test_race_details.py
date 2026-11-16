import os
from datetime import date

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.importers.race_details import RaceSessionDetails
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.race_details import (
    RaceDetailsAction,
    RaceDetailsScreen,
)


class FakeDetailsProvider:
    def __init__(self, details: RaceSessionDetails | None = None) -> None:
        self.details = details or RaceSessionDetails(52, "Dry, 21°C")

    def details_for(self, selected_race: RaceSummary) -> RaceSessionDetails:
        return self.details


def race(
    location: str = "Silverstone",
    country: str = "Great Britain",
) -> RaceSummary:
    return RaceSummary(
        season=2024,
        round_number=12,
        event_name="British Grand Prix",
        event_date=date(2024, 7, 7),
        country=country,
        location=location,
    )


@pytest.fixture
def screen() -> RaceDetailsScreen:
    pygame.init()
    pygame.display.set_mode((1, 1))
    details = RaceDetailsScreen(
        race(),
        app_settings=AppSettings(video_background=False),
        details_provider=FakeDetailsProvider(),
    )
    yield details
    details.close()
    pygame.quit()


def test_detailed_track_is_ready_for_layout(screen: RaceDetailsScreen) -> None:
    assert screen.track_asset_path is not None
    assert screen.track_asset_path.name == "Silverstone.avif"
    assert screen.track_surface is not None


def test_track_scaling_contains_image_without_cropping(
    screen: RaceDetailsScreen,
) -> None:
    scaled = screen.scaled_track_for((500, 300))

    assert scaled is not None
    assert scaled.get_size() == (500, 300)


def test_missing_detailed_asset_uses_white_svg_fallback() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    details = RaceDetailsScreen(
        RaceSummary(
            season=2019,
            round_number=11,
            event_name="German Grand Prix",
            event_date=date(2019, 7, 28),
            country="Germany",
            location="Hockenheim",
        ),
        app_settings=AppSettings(video_background=False),
        details_provider=FakeDetailsProvider(),
    )
    try:
        assert details.track_asset_path is not None
        assert details.track_asset_path.name == "hockenheimring-4.svg"
        assert details.track_surface is not None
    finally:
        details.close()
        pygame.quit()


def test_escape_returns_to_start_menu(screen: RaceDetailsScreen) -> None:
    action = screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        (1280, 720),
    )

    assert action == RaceDetailsAction.BACK


def test_enter_returns_start_race_action(screen: RaceDetailsScreen) -> None:
    action = screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN),
        (1672, 941),
    )

    assert action == RaceDetailsAction.START_RACE


def test_start_button_requires_press_and_release(
    screen: RaceDetailsScreen,
) -> None:
    position = screen._START_RECT.center

    pressed = screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=position),
        screen.DESIGN_SIZE,
    )
    released = screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position),
        screen.DESIGN_SIZE,
    )

    assert pressed is None
    assert released == RaceDetailsAction.START_RACE


def test_known_circuit_metadata_is_available(screen: RaceDetailsScreen) -> None:
    assert screen.circuit.circuit_name == "Silverstone Circuit"
    assert screen.circuit.length_km == pytest.approx(5.891)
    assert screen.circuit.first_grand_prix == 1950


def test_fastf1_uk_country_loads_british_flag() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    details = RaceDetailsScreen(
        race(country="UK"),
        app_settings=AppSettings(video_background=False),
        details_provider=FakeDetailsProvider(),
    )
    try:
        assert details._flag is not None
    finally:
        details.close()
        pygame.quit()


def test_loaded_laps_and_weather_are_displayed(
    screen: RaceDetailsScreen,
) -> None:
    assert screen._laps_label() == "52"
    assert screen._weather_label() == "Dry, 21°C"


def test_photo_and_details_panel_use_a_hard_split(
    screen: RaceDetailsScreen,
) -> None:
    surface = pygame.Surface(screen.DESIGN_SIZE)
    surface.fill((255, 0, 255))

    screen._draw_photo_and_details_panel(surface, 1.0, 0, 0)

    assert screen._PHOTO_RECT.right == screen._DETAILS_PANEL_RECT.left
    assert surface.get_at((screen._DETAILS_PANEL_RECT.left, 500))[:3] == (0, 0, 0)


@pytest.mark.parametrize("size", [(1672, 941), (1280, 720), (1024, 768)])
def test_scaffold_renders_at_supported_sizes(
    screen: RaceDetailsScreen,
    size: tuple[int, int],
) -> None:
    surface = pygame.Surface(size)

    screen.render(surface)

    assert surface.get_size() == size

