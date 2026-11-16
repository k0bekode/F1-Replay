from pathlib import Path

import pygame
import pytest

from f1_replay.ui.screens.replay_pause import (
    ReplayPauseAction,
    ReplayPauseContext,
    ReplayPauseOrigin,
    ReplayPauseResult,
    ReplayPauseScreen,
)


def _context(
    origin: ReplayPauseOrigin = ReplayPauseOrigin.DRIVER,
) -> ReplayPauseContext:
    return ReplayPauseContext(
        origin=origin,
        event_name="Monaco Grand Prix",
        circuit_name="Circuit de Monaco",
        current_lap=15,
        total_laps=78,
        air_temperature_c=22.0,
        weather_summary="Cloudy",
        track_temperature_c=31.0,
        track_condition="Dry",
        humidity_percent=64.0,
        wind_speed_kmh=13.0,
        session_type="Race",
        race_time_seconds=3932.0,
        date_time_text="25 May 2026 · 14:42",
        team_name="Red Bull Racing",
        season=2024,
        country_name="Monaco",
    )


def test_pause_context_rejects_invalid_lap_data() -> None:
    with pytest.raises(ValueError, match="current_lap"):
        ReplayPauseContext(
            ReplayPauseOrigin.TRACK,
            "Miami Grand Prix",
            "Miami International Autodrome",
            58,
            57,
        )


def test_escape_and_pause_keys_return_continue_for_each_origin() -> None:
    for origin in ReplayPauseOrigin:
        screen = ReplayPauseScreen(_context(origin))
        result = screen.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
            (1280, 720),
        )
        assert result == ReplayPauseResult(ReplayPauseAction.CONTINUE, origin)


def test_keyboard_focus_wraps_and_activates_the_focused_action() -> None:
    screen = ReplayPauseScreen(_context())

    screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP, mod=0),
        (1672, 941),
    )
    result = screen.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0),
        (1672, 941),
    )

    assert result == ReplayPauseResult(
        ReplayPauseAction.EXIT_MAIN_MENU,
        ReplayPauseOrigin.DRIVER,
    )


def test_pointer_click_returns_restart_intent() -> None:
    screen = ReplayPauseScreen(_context())
    point = (250, 400)

    assert (
        screen.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=point, button=1),
            (1672, 941),
        )
        is None
    )
    result = screen.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=point, button=1),
        (1672, 941),
    )

    assert result == ReplayPauseResult(
        ReplayPauseAction.RESTART,
        ReplayPauseOrigin.DRIVER,
    )


def test_reference_regions_remain_separate_when_scaled() -> None:
    for size in ((1672, 941), (1280, 720)):
        rects = ReplayPauseScreen.component_rects(size)
        assert not rects["action_rail"].colliderect(rects["main_panel"])
        assert not rects["session_strip"].colliderect(rects["main_panel"])
        assert rects["hero"].colliderect(rects["main_panel"])


def test_both_origin_variants_render_with_missing_artwork_fallbacks() -> None:
    pygame.font.init()
    for origin in ReplayPauseOrigin:
        context = ReplayPauseContext(
            origin,
            "Miami Grand Prix",
            "Miami International Autodrome",
            12,
            57,
            hero_image_path=Path("missing-artwork.png"),
        )
        screen = ReplayPauseScreen(context)
        surface = pygame.Surface((1280, 720))

        screen.render(surface)

        assert surface.get_at((0, 0))[:3] == (1, 4, 8)


def test_old_season_does_not_resolve_newer_team_car_artwork() -> None:
    screen = ReplayPauseScreen(_context())

    assert screen._resolved_hero_path() is None


def test_pause_menu_and_session_strip_load_supplied_icon_assets() -> None:
    screen = ReplayPauseScreen(_context())

    assert [item.label for item in screen.menu.ITEMS] == [
        "CONTINUE REPLAY",
        "RESTART REPLAY",
        "EXIT TO MAIN MENU",
    ]
    assert all(icon is not None for icon in screen.menu._icons.values())
    assert all(icon is not None for icon in screen._detail_icons.values())


def test_track_variant_hides_the_redundant_view_label() -> None:
    assert ReplayPauseScreen(_context(ReplayPauseOrigin.TRACK))._origin_label() == ""


def test_weather_cell_cycles_through_all_live_measurements() -> None:
    screen = ReplayPauseScreen(_context())

    observed = []
    for index in range(4):
        screen._weather_elapsed = (
            index * screen.WEATHER_ITEM_SECONDS + screen.WEATHER_FADE_SECONDS
        )
        observed.append(screen._weather_display()[:3])

    assert observed == [
        ("air", "AIR", "22\N{DEGREE SIGN}C"),
        ("track", "TRACK", "31\N{DEGREE SIGN}C"),
        ("humidity", "HUMIDITY", "64%"),
        ("wind", "WIND", "13 KM/H"),
    ]
    assert all(alpha == 255 for alpha in (screen._weather_display()[3],))


def test_bottom_strip_rotations_share_one_clock() -> None:
    screen = ReplayPauseScreen(_context())
    screen._weather_elapsed = screen.WEATHER_ITEM_SECONDS + screen.WEATHER_FADE_SECONDS

    assert screen._location_display()[:3] == (
        "DATE · TIME",
        "25 MAY 2026 · 14:42",
        "date_time",
    )
    assert screen._session_display()[:3] == ("STATUS", "DRY", "status")
    assert screen._location_display()[3] == screen._session_display()[3]
    assert screen._session_display()[3] == screen._weather_display()[3]


def test_pause_race_time_uses_fixed_hours_minutes_and_seconds() -> None:
    assert ReplayPauseScreen._duration(3932.0) == "01:05:32"


def test_track_hero_fits_real_circuit_points_inside_available_area() -> None:
    points = ((100.0, 100.0), (500.0, 120.0), (620.0, 500.0), (180.0, 580.0))
    rect = pygame.Rect(40, 30, 800, 360)

    mapped = ReplayPauseScreen(_context()).hero._fit_track(points, rect)

    assert len(mapped) == len(points)
    assert all(rect.collidepoint(point) for point in mapped)
    assert len(set(mapped)) == len(points)
