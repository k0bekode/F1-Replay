import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from f1_replay.ui.country_flags import CountryFlags
from f1_replay.ui.svg_images import load_compatible_svg


def test_country_flag_uses_countries_asset_folder() -> None:
    flag = CountryFlags.asset_for("Monaco")

    assert flag is not None
    assert flag.parent.name == "countries"
    assert flag.name == "Monaco.svg"


def test_country_flag_resolves_fastf1_alias() -> None:
    flag = CountryFlags.asset_for("Great Britain")

    assert flag is not None
    assert flag.name == "United Kingdom.svg"


def test_country_flag_resolves_fastf1_uk_name() -> None:
    flag = CountryFlags.asset_for("UK")

    assert flag is not None
    assert flag.name == "United Kingdom.svg"


def test_country_flag_returns_none_for_missing_country() -> None:
    assert CountryFlags.asset_for("Unknown Country") is None


def test_country_with_no_valid_svg_returns_none() -> None:
    for country in (
        "United Arab Emirates",
        "UAE",
        "Saudi Arabia",
    ):
        assert CountryFlags.asset_for(country) is None


def test_new_singapore_svg_is_discovered() -> None:
    asset = CountryFlags.asset_for("Singapore")

    assert asset is not None
    assert asset.name == "Singapore.svg"


def test_compatible_svg_loader_renders_australian_stars() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        flag_path = CountryFlags.asset_for("Australia")
        assert flag_path is not None

        flag = load_compatible_svg(flag_path)

        right_half_has_white = any(
            flag.get_at((x, y))[:3] == (255, 255, 255)
            for x in range(flag.get_width() // 2, flag.get_width())
            for y in range(flag.get_height())
        )
        assert right_half_has_white
    finally:
        pygame.quit()


def test_compatible_svg_loader_renders_chinas_smaller_stars() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        flag_path = CountryFlags.asset_for("China")
        assert flag_path is not None

        flag = load_compatible_svg(flag_path)

        right_side_has_yellow = any(
            red > 240 and green > 170 and blue < 40
            for x in range(flag.get_width() // 4, flag.get_width())
            for y in range(flag.get_height())
            for red, green, blue, _alpha in (flag.get_at((x, y)),)
        )
        assert right_side_has_yellow
    finally:
        pygame.quit()
