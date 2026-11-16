"""Build pause-screen presentation data from the live replay frames."""

from __future__ import annotations

from pathlib import Path

from f1_replay.models.driver_view import DriverViewFrame
from f1_replay.models.replay_page import RaceReplayPageFrame
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.screens.replay_pause import (
    ReplayPauseContext,
    ReplayPauseOrigin,
)
from f1_replay.ui.track_layouts import TrackLayouts


# 
# - app.py ("from f1_replay.ui.replay_pause_context import build_replay_pause_context")


F1_RED = (244, 21, 29)


def build_replay_pause_context(
    race_frame: RaceReplayPageFrame,
    origin: ReplayPauseOrigin,
    *,
    driver_frame: DriverViewFrame | None = None,
    season: int | None = None,
) -> ReplayPauseContext:
    """Create one immutable snapshot without inventing unavailable race data."""
    if origin is ReplayPauseOrigin.DRIVER and driver_frame is None:
        raise ValueError("driver_frame is required for a Driver View pause")

    information = race_frame.session_information
    selected = race_frame.selected_driver
    current_lap = (
        driver_frame.session.current_lap
        if driver_frame is not None
        else selected.current_lap
    )
    total_laps = (
        driver_frame.session.total_laps
        if driver_frame is not None
        else selected.total_laps
    )
    resolved_current = max(0, current_lap or 0)
    resolved_total = max(1, total_laps or resolved_current or 1)
    resolved_total = max(resolved_total, resolved_current)

    humidity = (
        driver_frame.session.humidity_percent
        if driver_frame is not None
        else information.humidity_percent
    )
    weather_summary = (
        "Unavailable" if humidity is None else f"Humidity {round(humidity)}%"
    )
    flag = race_frame.track.race_flag
    track_status = flag.label or flag.state.value.replace("_", " ").upper()

    identity = driver_frame.identity if driver_frame is not None else None
    track_artwork = _track_artwork(
        information.circuit_name,
        information.race_name,
    )
    return ReplayPauseContext(
        origin=origin,
        event_name=information.race_name,
        circuit_name=information.circuit_name,
        current_lap=resolved_current,
        total_laps=resolved_total,
        air_temperature_c=(
            driver_frame.session.air_temperature_c
            if driver_frame is not None
            else information.air_temperature_c
        ),
        weather_summary=weather_summary,
        track_temperature_c=(
            driver_frame.session.track_temperature_c
            if driver_frame is not None
            else information.track_temperature_c
        ),
        track_condition=track_status,
        humidity_percent=humidity,
        wind_speed_kmh=(
            driver_frame.session.wind_speed_kmh
            if driver_frame is not None
            else information.wind_speed_kmh
        ),
        session_type=(
            driver_frame.session.session_type
            if driver_frame is not None
            else information.session_type
        ),
        race_time_seconds=race_frame.controls.current_timestamp,
        date_time_text=information.date_time_text,
        hero_image_path=(identity.car_image if identity is not None else track_artwork),
        team_name=identity.team if identity is not None else None,
        season=season,
        country_name=information.country_name,
        track_points=race_frame.track.track_points,
        accent_colour=identity.team_colour if identity is not None else F1_RED,
        driver_code=identity.code if identity is not None else "",
    )


def _track_artwork(circuit_name: str, event_name: str) -> Path | None:
    """Resolve detailed track artwork from circuit/event names when available."""
    candidates = (circuit_name, event_name)
    aliases = sorted(TrackLayouts.LOCATION_LAYOUTS, key=len, reverse=True)
    for candidate in candidates:
        normalised = candidate.casefold().replace("_", " ").replace("-", " ")
        slug = TrackLayouts.slug_for_location(candidate)
        if slug is None:
            alias = next(
                (name for name in aliases if name.replace("-", " ") in normalised),
                None,
            )
            slug = TrackLayouts.LOCATION_LAYOUTS.get(alias) if alias else None
        filename = TrackLayouts.DETAILED_ASSETS.get(slug or "")
        if filename is None:
            continue
        try:
            return resolve_asset(Path("Tracks") / "detailed" / filename)
        except FileNotFoundError:
            continue
    return None
