"""Read an f1r.v2 package back into a LoadedWeekendReplay, with the app's data checks."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

import f1r
from f1_replay.errors.f1r_errors import (
    F1RIntegrityError,
    F1RMalformedFileError,
    F1RValidationError,
)
from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
    TyreCompoundUpdate,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    RaceControlReplayEvent,
    SessionStatusReplayEvent,
    TrackStatusReplayEvent,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.track.circuit_geometry import CircuitCorner, CircuitGeometry
from f1_replay.validation.validation_result import ValidationIssue, ValidationResult
from f1r import Column, F1RDocument, F1RDriver, F1RSession
from f1r.errors import (
    F1RError,
    IntegrityError,
    InvalidValueError,
)

ZIP_MAGIC = b"PK\x03\x04"
_SAMPLE_FIELDS = (
    "x_coordinate", "y_coordinate", "speed_kmh", "rpm", "gear", "throttle_percent",
    "brake_applied", "drs", "lap_number", "race_position", "last_lap_time_seconds",
)
_WEATHER_FIELDS = ("air_temperature_c", "track_temperature_c", "humidity_percent",
                   "wind_speed_kmh")


def is_v2_package(path: Path) -> bool:
    with path.open("rb") as fh:
        return fh.read(4) == ZIP_MAGIC


def import_v2(path: Path, *, validate: bool = True) -> LoadedWeekendReplay:
    """Read, check and convert an f1r.v2 package, mapping errors to the app's types."""
    try:
        document = f1r.read_document(path)
    except IntegrityError as err:
        raise F1RIntegrityError(f"Corrupt .f1r file: {err}") from err
    except InvalidValueError as err:
        raise F1RValidationError(f"Validation failed for .f1r file:\n{err}") from err
    except F1RError as err:
        raise F1RMalformedFileError(f"Unreadable .f1r file: {err}") from err
    if validate:
        result = validate_document(document)
        if not result.is_valid:
            raise F1RValidationError(
                f"Validation failed for .f1r file:\n{result.error_message}",
                validation_result=result,
            )
    try:
        return document_to_replay(document)
    except (KeyError, TypeError) as err:
        raise F1RMalformedFileError(f"Unreadable .f1r file: {err!r}") from err
    except ValueError as err:
        raise F1RValidationError(f"Validation failed for .f1r file:\n{err}") from err


def _issue(field: str, value: object, location: str, message: str) -> ValidationIssue:
    return ValidationIssue(field, value, location, f"{location}: {field}={value!r}. {message}")


def _bad(column: Column | None, predicate) -> np.ndarray:
    """Indices where the channel is present and ``predicate(values)`` is true."""
    if column is None:
        return np.empty(0, dtype=np.int64)
    mask = predicate(column.values)
    if column.valid is not None:
        mask &= column.valid == 1
    return np.flatnonzero(mask)


def validate_document(document: F1RDocument) -> ValidationResult:
    """The app's replay rules for v2 data; null values are allowed (v1 had no nulls)."""
    issues: list[ValidationIssue] = []
    for i, session in enumerate(document.sessions):
        count = len(session.drivers)
        bounds = session.meta["coordinates"]["bounds"]
        for j, driver in enumerate(session.drivers):
            where = f"sessions[{i}].drivers[{j}]"
            if not driver.meta["driver_code"] or not driver.meta["driver_id"]:
                issues.append(_issue("driver_code", driver.meta["driver_code"], where,
                                     "Driver code must not be empty."))
            ch = driver.channels.get
            rules = [
                ("lap_number", _bad(ch("lap_number"), lambda v: v < 1),
                 "Lap number must be a whole number greater than or equal to 1."),
                ("speed_kmh", _bad(ch("speed_kmh"), lambda v: v < 0),
                 "Speed must be a number greater than or equal to 0."),
                ("race_position", _bad(ch("race_position"), lambda v, n=count: (v < 1) | (v > n)),
                 f"Race position must be a whole number from 1 to {count}."),
            ]
            if bounds is not None:
                rules += [
                    ("x_coordinate", _bad(ch("x_coordinate"), lambda v, b=bounds: (v < b["min_x"])
                                          | (v > b["max_x"])),
                     "X-coordinate must be inside the circuit coordinate bounds."),
                    ("y_coordinate", _bad(ch("y_coordinate"), lambda v, b=bounds: (v < b["min_y"])
                                          | (v > b["max_y"])),
                     "Y-coordinate must be inside the circuit coordinate bounds."),
                ]
            for name, indices, message in rules:
                values = driver.channels[name].values if indices.size else None
                for k in indices[:50].tolist():
                    issues.append(_issue(name, values[k].item(), f"{where}.samples[{k}]", message))
    return ValidationResult.invalid(issues) if issues else ValidationResult.valid()


def _optional(column: Column | None, count: int, cast) -> list[Any]:
    if column is None:
        return [None] * count
    values = column.values.tolist()
    if column.valid is None:
        return [cast(v) for v in values]
    return [cast(v) if ok else None for v, ok in zip(values, column.valid.tolist(), strict=True)]


def _driver(driver: F1RDriver) -> DriverReplaySeries:
    channels = driver.channels
    timestamps = channels["timestamp"].values.tolist()
    count = len(timestamps)
    columns = {
        name: _optional(channels.get(name), count, bool if name == "brake_applied" else
                        (float if channels.get(name) is not None
                         and channels[name].values.dtype.kind == "f" else int))
        for name in _SAMPLE_FIELDS
    }
    estimated = [bool(v) for v in channels["position_estimated"].values.tolist()]
    samples = tuple(
        DriverReplaySample(timestamps[k], **{name: columns[name][k] for name in _SAMPLE_FIELDS},
                           position_estimated=estimated[k])
        for k in range(count)
    )
    meta, tables = driver.meta, driver.tables
    return DriverReplaySeries(
        driver_code=meta["driver_code"],
        driver_name=meta["driver_name"],
        team_name=meta["team_name"],
        team_colour=meta["team_colour"],
        samples=samples,
        grid_position=meta["grid_position"],
        driver_number=meta["driver_number"],
        timing_updates=tuple(DriverTimingUpdate(**r) for r in tables.get("timing_updates", [])),
        lap_completions=tuple(LapCompletion(**r) for r in tables.get("lap_completions", [])),
        pit_visits=tuple(PitVisit(**r) for r in tables.get("pit_visits", [])),
        status_events=tuple(DriverStatusEvent(**r) for r in tables.get("status_events", [])),
        pit_lane_start=meta["pit_lane_start"],
        did_not_start=meta["did_not_start"],
        tyre_updates=tuple(TyreCompoundUpdate(**r) for r in tables.get("tyre_updates", [])),
    )


def _weather(session: F1RSession) -> tuple[WeatherReplaySample, ...]:
    if not session.weather:
        return ()
    timestamps = session.weather["timestamp"].values.tolist()
    columns = {name: _optional(session.weather.get(name), len(timestamps), float)
               for name in _WEATHER_FIELDS}
    return tuple(
        WeatherReplaySample(t, **{name: columns[name][k] for name in _WEATHER_FIELDS})
        for k, t in enumerate(timestamps)
    )


def _geometry(session: F1RSession) -> CircuitGeometry | None:
    geometry = session.geometry
    if geometry is None:
        return None
    meta, arrays = geometry.meta, geometry.arrays
    return CircuitGeometry(
        source_points=tuple((float(x), float(y)) for x, y in arrays["source_points"].tolist()),
        track_width=float(meta["track_width"]),
        rotation_degrees=float(meta["rotation_degrees"]),
        rotation_origin=(float(meta["rotation_origin"][0]), float(meta["rotation_origin"][1])),
        centre_line=arrays["centre_line"],
        left_edge=arrays["left_edge"],
        right_edge=arrays["right_edge"],
        tangent_vectors=arrays["tangent_vectors"],
        normal_vectors=arrays["normal_vectors"],
        cumulative_distances=arrays["cumulative_distances"],
        corners=tuple(CircuitCorner(c["label"], np.array(c["point"], dtype=float))
                      for c in meta["corners"]),
    )


def _scheduled(meta: dict[str, Any]) -> ReplaySession:
    scheduled = meta["scheduled_session"]
    start = scheduled["scheduled_start"]
    return ReplaySession(
        session_type=ReplaySessionType(scheduled["session_type"]),
        session_number=scheduled["session_number"],
        scheduled_start=None if start is None else datetime.fromisoformat(start),
    )


def _session(session: F1RSession) -> LoadedReplaySession:
    meta, tables = session.meta, session.tables
    return LoadedReplaySession(
        scheduled_session=_scheduled(meta),
        event_name=meta["event_name"],
        drivers=tuple(_driver(d) for d in session.drivers),
        duration_seconds=meta["duration_seconds"],
        lap_count=meta["lap_count"],
        available_data=tuple(meta["available_data"]),
        circuit_name=meta["circuit_name"],
        country_name=meta["country_name"],
        weather_samples=_weather(session),
        race_control_events=tuple(RaceControlReplayEvent(**r)
                                  for r in tables.get("race_control_events", [])),
        track_status_events=tuple(TrackStatusReplayEvent(**r)
                                  for r in tables.get("track_status_events", [])),
        session_status_events=tuple(SessionStatusReplayEvent(**r)
                                    for r in tables.get("session_status_events", [])),
        circuit_geometry=_geometry(session),
        circuit_unavailable_reason=meta["circuit_unavailable_reason"],
        timing_warnings=tuple(meta["timing_warnings"]),
        session_origin_seconds=meta["timebase"]["session_origin_seconds"],
    )


def document_to_replay(document: F1RDocument) -> LoadedWeekendReplay:
    """Exact inverse of the export adapter for every preserved field."""
    sessions = tuple(_session(s) for s in document.sessions)
    event = document.header["event"]
    plan = WeekendReplayPlan(
        season=event["season"],
        round_number=event["round_number"],
        event_name=event["event_name"],
        scope=ReplayScope(document.header["scope"]),
        sessions=tuple(s.scheduled_session for s in sessions),
    )
    return LoadedWeekendReplay(plan=plan, sessions=sessions)
