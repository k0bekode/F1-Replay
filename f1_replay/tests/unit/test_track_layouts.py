import os
from datetime import date

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.ui.screens.start_menu import StartMenuScreen
from f1_replay.ui.track_layouts import TrackLayouts, parse_season_ranges


class FakeCatalog:
    def __init__(self, races: list[RaceSummary]) -> None:
        self.races = races

    def races_for_season(self, season: int) -> list[RaceSummary]:
        return self.races


@pytest.fixture
def screen() -> StartMenuScreen:
    pygame.init()
    pygame.display.set_mode((1, 1))
    start_menu = StartMenuScreen(
        catalog=FakeCatalog([]),
    )
    yield start_menu
    start_menu.close()
    pygame.quit()


def test_parse_season_ranges_handles_ranges_and_singles() -> None:
    assert parse_season_ranges("2004-2009, 2011-2025") == [
        (2004, 2009),
        (2011, 2025),
    ]
    assert parse_season_ranges("1985") == [(1985, 1985)]
    assert parse_season_ranges("1955, 1957, 1959, 1961-1962") == [
        (1955, 1955),
        (1957, 1957),
        (1959, 1959),
        (1961, 1962),
    ]


def test_parse_season_ranges_ignores_whitespace() -> None:
    assert parse_season_ranges("  1975 , 1977-1981  ") == [
        (1975, 1975),
        (1977, 1981),
    ]


def test_layout_generation_resolves_modern_seasons() -> None:
    assert TrackLayouts.layout_generation("silverstone", 2005) == 7
    assert TrackLayouts.layout_generation("silverstone", 2012) == 8
    assert TrackLayouts.layout_generation("silverstone", 1995) == 5
    assert TrackLayouts.layout_generation("silverstone", 1996) == 6
    assert TrackLayouts.layout_generation("monza", 1965) == 3
    assert TrackLayouts.layout_generation("monza", 2005) == 7
    assert TrackLayouts.layout_generation("bahrain", 2010) == 2
    assert TrackLayouts.layout_generation("bahrain", 2020) == 1
    assert TrackLayouts.layout_generation("bahrain", 2024) == 1
    assert TrackLayouts.layout_generation("melbourne", 2019) == 1
    assert TrackLayouts.layout_generation("melbourne", 2023) == 2
    assert TrackLayouts.layout_generation("interlagos", 1975) == 1
    assert TrackLayouts.layout_generation("interlagos", 2015) == 2
    assert TrackLayouts.layout_generation("suzuka", 2003) == 2
    assert TrackLayouts.layout_generation("spielberg", 1970) == 1
    assert TrackLayouts.layout_generation("spielberg", 2014) == 3


def test_layout_generation_returns_none_for_unknown_season_or_slug() -> None:
    assert TrackLayouts.layout_generation("silverstone", 2040) is None
    assert TrackLayouts.layout_generation("not-a-circuit", 2024) is None


def test_sakhir_2020_uses_outer_layout_override() -> None:
    assert (
        TrackLayouts.layout_generation_for_race(
            "bahrain",
            2020,
            "Sakhir Grand Prix",
        )
        == 3
    )
    assert (
        TrackLayouts.layout_generation_for_race(
            "bahrain",
            2020,
            "Bahrain Grand Prix",
        )
        == 1
    )
    assert (
        TrackLayouts.layout_generation_for_race("silverstone", 2020, "British Grand Prix")
        == 8
    )


@pytest.mark.parametrize(
    ("location", "slug"),
    [
        ("Sao Paulo", "interlagos"),
        ("Monte Carlo", "monaco"),
        ("Barcelona", "catalunya"),
        ("Le Castellet", "paul-ricard"),
        ("Kuala Lumpur", "sepang"),
        ("Budapest", "hungaroring"),
        ("Hockenheim", "hockenheimring"),
    ],
)
def test_slug_for_location_resolves_aliases(
    location: str,
    slug: str,
) -> None:
    assert TrackLayouts.slug_for_location(location) == slug


def test_slug_for_location_normalises_input() -> None:
    assert TrackLayouts.slug_for_location("  sakhir ") == "bahrain"
    assert TrackLayouts.slug_for_location("Nowhere") is None


@pytest.mark.parametrize(
    ("location", "filename"),
    [
        ("Silverstone", "Silverstone.avif"),
        ("Monte Carlo", "monaco.webp"),
        ("Melbourne", "Melborne.avif"),
        ("Jeddah", "Saudi.avif"),
        ("Yas Marina", "Yas Island.avif"),
    ],
)
def test_detailed_asset_for_location_resolves_filename(
    location: str,
    filename: str,
) -> None:
    asset = TrackLayouts.detailed_asset_for_location(location)

    assert asset is not None
    assert asset.name == filename


def test_detailed_asset_for_location_returns_none_when_unavailable() -> None:
    assert TrackLayouts.detailed_asset_for_location("Hockenheim") is None


def test_small_track_map_uses_seasonal_white_layout(screen: StartMenuScreen) -> None:
    race = RaceSummary(
        season=2005,
        round_number=9,
        event_name="British Grand Prix",
        event_date=date(2005, 7, 10),
        country="United Kingdom",
        location="Silverstone",
    )

    image = screen._small_track_map(race, (62, 52))

    assert image is not None
    assert ("Tracks/white/silverstone-7.svg", (62, 52), "contain") in (
        screen._scaled_assets
    )


def test_small_track_map_uses_2010_bahrain_endurance_layout(
    screen: StartMenuScreen,
) -> None:
    race = RaceSummary(
        season=2010,
        round_number=1,
        event_name="Bahrain Grand Prix",
        event_date=date(2010, 3, 14),
        country="Bahrain",
        location="Sakhir",
    )

    screen._small_track_map(race, (62, 52))

    assert ("Tracks/white/bahrain-2.svg", (62, 52), "contain") in screen._scaled_assets


def test_small_track_map_uses_2020_sakhir_outer_layout(
    screen: StartMenuScreen,
) -> None:
    race = RaceSummary(
        season=2020,
        round_number=16,
        event_name="Sakhir Grand Prix",
        event_date=date(2020, 12, 6),
        country="Bahrain",
        location="Sakhir",
    )

    screen._small_track_map(race, (62, 52))

    assert ("Tracks/white/bahrain-3.svg", (62, 52), "contain") in screen._scaled_assets


def test_small_track_map_falls_back_when_no_layout_exists(
    screen: StartMenuScreen,
) -> None:
    race = RaceSummary(
        season=2024,
        round_number=1,
        event_name="Unknown Grand Prix",
        event_date=date(2024, 1, 1),
        country="Nowhere",
        location="Nowhere",
    )

    assert screen._small_track_map(race, (62, 52)) is None
