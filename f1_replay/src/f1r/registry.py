"""The fixed set of channels, tables and geometry arrays in f1r.v2."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    dtype: str
    nullable: bool
    unit: str | None


def _specs(*specs: ChannelSpec) -> dict[str, ChannelSpec]:
    return {spec.name: spec for spec in specs}


DRIVER_CHANNELS: dict[str, ChannelSpec] = _specs(
    ChannelSpec("timestamp", "<f8", False, "seconds"),
    ChannelSpec("x_coordinate", "<f8", True, "provider_units_unknown"),
    ChannelSpec("y_coordinate", "<f8", True, "provider_units_unknown"),
    ChannelSpec("speed_kmh", "<f8", True, "km/h"),
    ChannelSpec("rpm", "<i8", True, "rpm"),
    ChannelSpec("gear", "<i8", True, None),
    ChannelSpec("throttle_percent", "<f8", True, "percent"),
    ChannelSpec("brake_applied", "|u1", True, None),
    ChannelSpec("drs", "<i8", True, None),
    ChannelSpec("lap_number", "<i8", True, None),
    ChannelSpec("race_position", "<i8", True, None),
    ChannelSpec("last_lap_time_seconds", "<f8", True, "seconds"),
    ChannelSpec("position_estimated", "|u1", False, None),
)

WEATHER_CHANNELS: dict[str, ChannelSpec] = _specs(
    ChannelSpec("timestamp", "<f8", False, "seconds"),
    ChannelSpec("air_temperature_c", "<f8", True, "celsius"),
    ChannelSpec("track_temperature_c", "<f8", True, "celsius"),
    ChannelSpec("humidity_percent", "<f8", True, "percent"),
    ChannelSpec("wind_speed_kmh", "<f8", True, "km/h"),
)

DRIVER_TABLES = ("timing_updates", "lap_completions", "pit_visits", "status_events", "tyre_updates")
SESSION_TABLES = ("race_control_events", "track_status_events", "session_status_events")
GEOMETRY_ARRAYS = (
    "source_points", "centre_line", "left_edge", "right_edge",
    "tangent_vectors", "normal_vectors", "cumulative_distances",
)
