from __future__ import annotations

from f1r.errors import MalformedError
from f1r.registry import DRIVER_CHANNELS, WEATHER_CHANNELS, ChannelSpec


def test_driver_channel_registry_matches_spec() -> None:
    assert set(DRIVER_CHANNELS) == {
        "timestamp", "x_coordinate", "y_coordinate", "speed_kmh", "rpm", "gear",
        "throttle_percent", "brake_applied", "drs", "lap_number", "race_position",
        "last_lap_time_seconds", "position_estimated",
    }
    assert DRIVER_CHANNELS["timestamp"].nullable is False
    assert DRIVER_CHANNELS["position_estimated"] == ChannelSpec(
        "position_estimated", "|u1", False, None
    )
    assert DRIVER_CHANNELS["rpm"].dtype == "<i8"
    assert DRIVER_CHANNELS["brake_applied"].dtype == "|u1"
    assert DRIVER_CHANNELS["speed_kmh"].dtype == "<f8"


def test_weather_registry_matches_spec() -> None:
    assert set(WEATHER_CHANNELS) == {
        "timestamp", "air_temperature_c", "track_temperature_c",
        "humidity_percent", "wind_speed_kmh",
    }
    assert WEATHER_CHANNELS["timestamp"].nullable is False
    assert all(s.nullable for n, s in WEATHER_CHANNELS.items() if n != "timestamp")


def test_malformed_error_carries_path() -> None:
    err = MalformedError("bad", path="sessions[0]")
    assert "sessions[0]" in str(err)
    assert err.path == "sessions[0]"
