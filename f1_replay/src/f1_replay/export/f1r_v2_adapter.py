"""Convert a LoadedWeekendReplay into an f1r.v2 document (and write it)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

import numpy as np

import f1_replay
from f1_replay.models.circuit import Circuit
from f1_replay.models.replay_loading import (
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
)
from f1_replay.models.replay_session import ReplayScope, ReplaySessionType
from f1_replay.models.session_identity import SessionKey
from f1_replay.track.circuit_geometry import CircuitGeometry
from f1r import Column, F1RDocument, F1RDriver, F1RGeometry, F1RSession
from f1r.registry import DRIVER_CHANNELS
from f1r.schema import DATA_KINDS, PROVENANCE_KEYS

APPLICATION = "F1 Replay"

SCOPE_FOR_SESSION_TYPE = {
    ReplaySessionType.RACE: ReplayScope.RACE_ONLY,
    ReplaySessionType.QUALIFYING: ReplayScope.QUALIFYING_ONLY,
    ReplaySessionType.SPRINT: ReplayScope.SPRINT_ONLY,
}

# Model attribute -> f1r channel name (identical names, listed for clarity).
SAMPLE_CHANNELS = tuple(name for name in DRIVER_CHANNELS if name != "timestamp")


def normalise_provenance(provenance: dict[str, Any] | None) -> dict[str, Any]:
    result: dict[str, Any] = {"data_kind": "unknown", "sources": [], "processing": [],
                              "data_terms": None, "limitations": []}
    if provenance is None:
        return result
    unknown = set(provenance) - PROVENANCE_KEYS
    if unknown:
        raise ValueError(f"Unknown provenance fields: {sorted(unknown)}")
    result.update(provenance)
    if result["data_kind"] not in DATA_KINDS:
        raise ValueError(f"data_kind must be one of {sorted(DATA_KINDS)}, got {result['data_kind']!r}")
    return result


def replay_to_document(
    replay: LoadedWeekendReplay,
    *,
    provenance: dict[str, Any] | None = None,
    circuit: Circuit | None = None,
    source_identities: Sequence[SessionKey | None] | None = None,
) -> F1RDocument:
    """Map every preserved field of ``replay`` into an F1RDocument (spec §4.3–4.5)."""
    if source_identities is not None and len(source_identities) != len(replay.sessions):
        raise ValueError("source_identities must have one entry per session")
    plan = replay.plan
    header = {
        "event": {"season": plan.season, "round_number": plan.round_number,
                  "event_name": plan.event_name},
        "scope": ReplayScope(plan.scope).value,
        "provenance": normalise_provenance(provenance),
        "creator": {"application": APPLICATION,
                    "application_version": f1_replay.__version__},
    }
    sessions = [
        _session(session, f"s{index}", circuit,
                 None if source_identities is None else source_identities[index])
        for index, session in enumerate(replay.sessions)
    ]
    return F1RDocument(header, sessions)


def session_as_weekend(session: LoadedReplaySession,
                       event: tuple[int, int, str] | None) -> LoadedWeekendReplay:
    """Wrap a bare session; the scope follows from its type, never a guess."""
    from f1_replay.models.replay_session import WeekendReplayPlan

    if event is None:
        raise ValueError(
            "Exporting a single session needs event=(season, round_number, event_name)"
        )
    season, round_number, event_name = event
    scope = SCOPE_FOR_SESSION_TYPE[session.scheduled_session.session_type]
    plan = WeekendReplayPlan(season, round_number, event_name, scope,
                             (session.scheduled_session,))
    return LoadedWeekendReplay(plan, (session,))


def _session(session: LoadedReplaySession, session_id: str, circuit: Circuit | None,
             identity: SessionKey | None) -> F1RSession:
    scheduled = session.scheduled_session
    meta = {
        "session_id": session_id,
        "scheduled_session": {
            "session_type": ReplaySessionType(scheduled.session_type).value,
            "session_number": scheduled.session_number,
            "scheduled_start": (None if scheduled.scheduled_start is None
                                else scheduled.scheduled_start.isoformat()),
        },
        "source_identity": None if identity is None else {
            "provider": identity.provider,
            "season": identity.season,
            "round_number": identity.round_number,
            "session_type": ReplaySessionType(identity.session_type).value,
            "provider_event_id": identity.provider_event_id,
            "provider_session_id": identity.provider_session_id,
        },
        "event_name": session.event_name,
        "duration_seconds": float(session.duration_seconds),
        "lap_count": session.lap_count,
        "available_data": list(session.available_data),
        "circuit_name": session.circuit_name,
        "country_name": session.country_name,
        "circuit_unavailable_reason": session.circuit_unavailable_reason,
        "timing_warnings": list(session.timing_warnings),
        "timebase": {"unit": "seconds",
                     "session_origin_seconds": float(session.session_origin_seconds),
                     "origin_utc": None},
        "coordinates": {"unit": "provider_units_unknown",
                        "bounds": None if circuit is None else {
                            "min_x": float(circuit.min_x), "max_x": float(circuit.max_x),
                            "min_y": float(circuit.min_y), "max_y": float(circuit.max_y)}},
        "circuit_metadata": None if circuit is None else {
            "circuit_id": circuit.circuit_id,
            "circuit_name": circuit.circuit_name,
            "country": circuit.country,
            "min_x": float(circuit.min_x), "max_x": float(circuit.max_x),
            "min_y": float(circuit.min_y), "max_y": float(circuit.max_y),
            "default_track_width": float(circuit.default_track_width),
        },
    }
    used: set[str] = set()
    drivers = [_driver(driver, _unique_id(driver.driver_code, used)) for driver in session.drivers]
    weather = _weather(session)
    tables = {
        "race_control_events": [asdict(e) for e in session.race_control_events],
        "track_status_events": [asdict(e) for e in session.track_status_events],
        "session_status_events": [asdict(e) for e in session.session_status_events],
    }
    geometry = None if session.circuit_geometry is None else _geometry(session.circuit_geometry)
    return F1RSession(meta, drivers, weather, tables, geometry)


def _unique_id(code: str, used: set[str]) -> str:
    candidate, n = code, 1
    while candidate in used:
        n += 1
        candidate = f"{code}-{n}"
    used.add(candidate)
    return candidate


def _nullable(values: list[Any], dtype: str) -> Column:
    valid = np.array([v is not None for v in values], dtype="|u1")
    filled = np.array([0 if v is None else v for v in values], dtype=dtype)
    return Column(filled, valid)


def _driver(driver: DriverReplaySeries, driver_id: str) -> F1RDriver:
    samples = driver.samples
    channels: dict[str, Column] = {
        "timestamp": Column(np.array([s.timestamp for s in samples], dtype="<f8")),
    }
    for name in SAMPLE_CHANNELS:
        spec = DRIVER_CHANNELS[name]
        values = [getattr(s, name) for s in samples]
        if spec.nullable:
            channels[name] = _nullable(values, spec.dtype)
        else:
            channels[name] = Column(np.array(values, dtype=spec.dtype))
    meta = {
        "driver_id": driver_id,
        "driver_code": driver.driver_code,
        "driver_name": driver.driver_name,
        "team_name": driver.team_name,
        "team_colour": driver.team_colour,
        "driver_number": str(driver.driver_number),
        "grid_position": driver.grid_position,
        "pit_lane_start": bool(driver.pit_lane_start),
        "did_not_start": bool(driver.did_not_start),
    }
    tables = {
        "timing_updates": [asdict(r) for r in driver.timing_updates],
        "lap_completions": [asdict(r) for r in driver.lap_completions],
        "pit_visits": [asdict(r) for r in driver.pit_visits],
        "status_events": [asdict(r) for r in driver.status_events],
        "tyre_updates": [asdict(r) for r in driver.tyre_updates],
    }
    return F1RDriver(meta, channels, tables)


def _weather(session: LoadedReplaySession) -> dict[str, Column]:
    rows = session.weather_samples
    if not rows:
        return {}
    weather = {"timestamp": Column(np.array([w.timestamp for w in rows], dtype="<f8"))}
    for name in ("air_temperature_c", "track_temperature_c", "humidity_percent", "wind_speed_kmh"):
        weather[name] = _nullable([getattr(w, name) for w in rows], "<f8")
    return weather


def _geometry(geometry: CircuitGeometry) -> F1RGeometry:
    meta = {
        "track_width": float(geometry.track_width),
        "rotation_degrees": float(geometry.rotation_degrees),
        "rotation_origin": [float(v) for v in geometry.rotation_origin],
        "corners": [{"label": c.label, "point": [float(v) for v in np.asarray(c.point)]}
                    for c in geometry.corners],
        "generation": {"algorithm": None, "version": None},
    }
    arrays = {
        "source_points": np.asarray(geometry.source_points, dtype="<f8").reshape(-1, 2),
        "centre_line": geometry.centre_line,
        "left_edge": geometry.left_edge,
        "right_edge": geometry.right_edge,
        "tangent_vectors": geometry.tangent_vectors,
        "normal_vectors": geometry.normal_vectors,
        "cumulative_distances": geometry.cumulative_distances,
    }
    return F1RGeometry(meta, arrays)
