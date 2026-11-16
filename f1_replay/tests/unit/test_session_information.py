import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from f1_replay.models.replay_page import SessionInformationFrame
from f1_replay.ui.components.race_replay.session_information import (
    SessionInformation,
)


def test_session_information_draws_complete_race_and_weather_frame() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((360, 520), pygame.SRCALPHA)
    component = SessionInformation()
    frame = SessionInformationFrame(
        race_name="Miami Grand Prix",
        circuit_name="Miami International Autodrome",
        session_type="Race",
        date_time_text="03 May 2026 / 21:00",
        country_name="United States",
        air_temperature_c=28.3,
        track_temperature_c=42.8,
        humidity_percent=61.0,
        wind_speed_kmh=11.4,
        replay_speed=2.0,
        is_playing=True,
        sector_1_seconds=21.635,
        sector_2_seconds=27.982,
        sector_3_seconds=19.874,
        sector_1_driver_code="VER",
        sector_2_driver_code="NOR",
        sector_3_driver_code="LEC",
        best_lap_seconds=69.491,
        best_lap_driver_code="NOR",
    )

    component.draw(surface, pygame.Rect(0, 0, 360, 520), frame)

    assert surface.get_bounding_rect().width > 0
    assert {path.name for path, _ in component._scaled_icons} == {
        "air temp.png",
        "track temp.png",
        "humidity.png",
        "wind speed.png",
    }
    pygame.quit()


def test_session_information_formats_missing_measurements() -> None:
    assert SessionInformation._temperature(None) == "—"
    assert SessionInformation._temperature(27.0) == "27°C"
    assert SessionInformation._measurement(None, "%") == "—"
    assert SessionInformation._measurement(61.0, "%") == "61%"
    assert SessionInformation._format_lap_time(None) == "—"
    assert SessionInformation._format_lap_time(21.635) == "21.635"
    assert SessionInformation._format_lap_time(69.491) == "1:09.491"


def test_session_information_uses_explicit_na_for_empty_text() -> None:
    assert SessionInformation._available_text("") == "Not available"
    assert SessionInformation._available_text("  ") == "Not available"
    assert SessionInformation._available_text("Monaco Grand Prix") == (
        "Monaco Grand Prix"
    )
