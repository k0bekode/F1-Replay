"""Closed key sets for the f1r.v2 manifest, shared by the writer and the reader."""

from __future__ import annotations

from f1r.errors import MalformedError

ROOT_KEYS = frozenset({
    "format_version", "format_revision", "storage_profile", "required_features",
    "document_id", "creator", "exported_at", "event", "scope", "provenance",
    "sessions", "parts", "user_state", "extensions",
})
HEADER_REQUIRED = frozenset({"event", "scope", "provenance", "creator"})
HEADER_OPTIONAL = frozenset({"document_id", "exported_at", "user_state", "extensions",
                             "required_features"})
CREATOR_KEYS = frozenset({"application", "application_version", "f1r_version"})
EVENT_KEYS = frozenset({"season", "round_number", "event_name"})
PROVENANCE_KEYS = frozenset({"data_kind", "sources", "processing", "data_terms", "limitations"})
DATA_KINDS = frozenset({"recorded", "synthetic", "mixed", "unknown"})
SCOPES = frozenset({"main_race_only", "qualifying_only", "sprint_only", "full_race"})

SESSION_META_KEYS = frozenset({
    "session_id", "scheduled_session", "source_identity", "event_name",
    "duration_seconds", "lap_count", "available_data", "circuit_name", "country_name",
    "circuit_unavailable_reason", "timing_warnings", "timebase", "coordinates",
    "circuit_metadata",
})
SESSION_STORE_KEYS = frozenset({"drivers", "weather", "tables", "geometry"})
DRIVER_META_KEYS = frozenset({
    "driver_id", "driver_code", "driver_name", "team_name", "team_colour",
    "driver_number", "grid_position", "pit_lane_start", "did_not_start",
})
DRIVER_STORE_KEYS = frozenset({"sample_count", "channels", "tables"})
GEOMETRY_META_KEYS = frozenset({"track_width", "rotation_degrees", "rotation_origin",
                                "corners", "generation"})
GEOMETRY_STORE_KEYS = frozenset({"arrays"})
COLUMN_KEYS = frozenset({"dtype", "nullable", "unit", "chunks"})
CHUNK_KEYS = frozenset({"start", "stop", "values", "valid"})
PART_KEYS = frozenset({"path", "sha256", "size"})
WEATHER_KEYS = frozenset({"sample_count", "channels"})


def require_keys(obj: object, allowed: frozenset[str], path: str,
                 required: frozenset[str] | None = None) -> dict:
    """Check ``obj`` is a dict with no unknown keys and every required key."""
    if not isinstance(obj, dict):
        raise MalformedError("expected an object", path=path)
    for key in obj:
        if key not in allowed:
            raise MalformedError(f"unknown field '{key}'", path=f"{path}.{key}" if path else key)
    for key in sorted(allowed if required is None else required):
        if key not in obj:
            raise MalformedError(f"missing field '{key}'", path=f"{path}.{key}" if path else key)
    return obj
