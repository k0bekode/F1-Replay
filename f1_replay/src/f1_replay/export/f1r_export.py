"""Export functions for the .f1r race replay format.

`export_f1r` writes f1r.v2. `session_to_f1r_dict` builds the legacy f1r.v1
dictionary and is kept only for v1 compatibility tests and fixtures.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from f1_replay.errors.f1r_errors import F1RInvalidExtensionError, F1RValidationError
from f1_replay.export.f1r_v2_adapter import replay_to_document, session_as_weekend
from f1_replay.models.circuit import Circuit
from f1_replay.models.replay_loading import LoadedReplaySession, LoadedWeekendReplay
from f1_replay.models.session_identity import SessionKey
from f1r import write_document
from f1r.errors import InvalidValueError


def session_to_f1r_dict(
    session: LoadedReplaySession | LoadedWeekendReplay,
    circuit: Circuit | None = None,
) -> dict[str, Any]:
    """Convert a loaded session or weekend replay into a .f1r serializable dictionary."""
    plan = None
    if isinstance(session, LoadedWeekendReplay):
        plan = session.plan
        loaded_session = session.sessions[0]
    elif isinstance(session, LoadedReplaySession):
        loaded_session = session
    else:
        raise TypeError(
            f"Expected LoadedReplaySession or LoadedWeekendReplay, got {type(session).__name__}"
        )

    # 1. Race Metadata
    season = plan.season if plan is not None else 2026
    round_number = plan.round_number if plan is not None else 1
    session_type_str = (
        loaded_session.scheduled_session.session_type.value
        if hasattr(loaded_session.scheduled_session.session_type, "value")
        else str(loaded_session.scheduled_session.session_type)
    )
    scheduled_start = (
        loaded_session.scheduled_session.scheduled_start.isoformat()
        if loaded_session.scheduled_session.scheduled_start
        else None
    )

    race_metadata = {
        "race_id": f"{season}_{round_number}_{session_type_str}",
        "race_name": loaded_session.event_name,
        "season": season,
        "round_number": round_number,
        "session_type": session_type_str,
        "scheduled_start": scheduled_start,
        "duration_seconds": float(loaded_session.duration_seconds),
        "lap_count": loaded_session.lap_count,
    }

    # 2. Circuit info
    all_x: list[float] = []
    all_y: list[float] = []
    for driver in loaded_session.drivers:
        for s in driver.samples:
            if s.x_coordinate is not None:
                all_x.append(float(s.x_coordinate))
            if s.y_coordinate is not None:
                all_y.append(float(s.y_coordinate))

    min_x = min(all_x) - 100.0 if all_x else -2000.0
    max_x = max(all_x) + 100.0 if all_x else 2000.0
    min_y = min(all_y) - 100.0 if all_y else -2000.0
    max_y = max(all_y) + 100.0 if all_y else 2000.0

    if circuit is not None:
        circuit_dict = {
            "circuit_id": str(circuit.circuit_id),
            "circuit_name": circuit.circuit_name,
            "country": circuit.country,
            "min_x": float(circuit.min_x),
            "max_x": float(circuit.max_x),
            "min_y": float(circuit.min_y),
            "max_y": float(circuit.max_y),
            "default_track_width": float(circuit.default_track_width),
        }
    else:
        circuit_dict = {
            "circuit_id": loaded_session.circuit_name.lower().replace(" ", "_"),
            "circuit_name": loaded_session.circuit_name,
            "country": loaded_session.country_name,
            "min_x": float(min_x),
            "max_x": float(max_x),
            "min_y": float(min_y),
            "max_y": float(max_y),
            "default_track_width": 12.0,
        }

    # 3. Drivers
    drivers_list: list[dict[str, Any]] = []
    for driver in loaded_session.drivers:
        drivers_list.append(
            {
                "driver_id": driver.driver_code,
                "driver_code": driver.driver_code,
                "driver_name": driver.driver_name,
                "team": driver.team_name,
                "team_colour": driver.team_colour,
                "driver_number": driver.driver_number,
                "grid_position": driver.grid_position,
            }
        )

    # 4. Ordered Samples
    samples_list: list[dict[str, Any]] = []
    for driver in loaded_session.drivers:
        for idx, s in enumerate(driver.samples):
            samples_list.append(
                {
                    "sample_id": f"{driver.driver_code}_{idx}",
                    "race_entry_id": f"entry_{driver.driver_code}",
                    "driver_id": driver.driver_code,
                    "driver_code": driver.driver_code,
                    "lap_number": s.lap_number if s.lap_number is not None else 1,
                    "replay_timestamp": float(s.timestamp),
                    "x_coordinate": float(s.x_coordinate) if s.x_coordinate is not None else 0.0,
                    "y_coordinate": float(s.y_coordinate) if s.y_coordinate is not None else 0.0,
                    "speed_kmh": float(s.speed_kmh) if s.speed_kmh is not None else 0.0,
                    "race_position": s.race_position if s.race_position is not None else 1,
                    "lap_time": float(s.last_lap_time_seconds) if s.last_lap_time_seconds is not None else None,
                    "sector_time": None,
                }
            )

    # Sort samples primarily by replay_timestamp ascending
    samples_list.sort(key=lambda item: (item["replay_timestamp"], item["race_position"]))

    return {
        "format_version": "f1r.v1",
        "race_metadata": race_metadata,
        "circuit": circuit_dict,
        "drivers": drivers_list,
        "samples": samples_list,
    }


def export_f1r(
    session: LoadedReplaySession | LoadedWeekendReplay,
    path: str | Path,
    circuit: Circuit | None = None,
    *,
    provenance: dict[str, Any] | None = None,
    source_identities: Sequence[SessionKey | None] | None = None,
    event: tuple[int, int, str] | None = None,
) -> Path:
    """Export a replay to an f1r.v2 package (see docs/F1R_V2_SPEC.md).

    A bare LoadedReplaySession needs ``event=(season, round_number, event_name)``.
    ``provenance`` describes where the data came from; omitted, it is "unknown".

    Raises:
        F1RInvalidExtensionError: If the target file path does not end with .f1r.
        ValueError: If a bare session has no ``event`` or provenance is invalid.
        F1RValidationError: If the replay holds values the format cannot store
            (for example non-finite numbers or unordered timestamps).
    """
    target_path = Path(path)
    if target_path.suffix.lower() != ".f1r":
        raise F1RInvalidExtensionError(
            f"Expected .f1r file extension for export, got: '{target_path.name}'"
        )
    if isinstance(session, LoadedReplaySession):
        replay = session_as_weekend(session, event)
    elif isinstance(session, LoadedWeekendReplay):
        replay = session
    else:
        raise TypeError(
            f"Expected LoadedReplaySession or LoadedWeekendReplay, got {type(session).__name__}"
        )
    document = replay_to_document(
        replay, provenance=provenance, circuit=circuit, source_identities=source_identities
    )
    target_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        return write_document(document, target_path)
    except InvalidValueError as err:
        raise F1RValidationError(f"Replay cannot be exported: {err}") from err


V1_LIMITATIONS = (
    "Only the first session of the weekend survives in f1r.v1.",
    ("RPM, gear, throttle, brake, DRS, events, weather, tyres, pit visits and circuit "
     "geometry are absent in f1r.v1."),
    "Zero speed/coordinates and lap or position 1 may be f1r.v1 fill values, not measurements.",
    "The f1r.v1 sector_time field is dropped.",
)


def convert_v1_to_v2(source: str | Path, destination: str | Path) -> Path:
    """Write an f1r.v2 copy of a legacy f1r.v1 file; ``source`` is never modified.

    The v2 file records what v1 could not hold in ``provenance.limitations``.

    Raises:
        ValueError: If ``destination`` is the same file as ``source``.
        F1RMalformedFileError: If ``source`` is not a readable f1r.v1 file.
        F1RValidationError: If the v1 data fails validation.
    """
    from datetime import UTC, datetime

    import f1_replay
    from f1_replay.errors.f1r_errors import F1RMalformedFileError
    from f1_replay.importers.f1r_importer import import_f1r
    from f1_replay.importers.f1r_v2_adapter import is_v2_package

    source_path, target_path = Path(source), Path(destination)
    if source_path.resolve() == target_path.resolve():
        raise ValueError("convert_v1_to_v2 needs a destination different from the source")
    if is_v2_package(source_path):
        raise F1RMalformedFileError(f"'{source_path.name}' is already an f1r.v2 file.")
    replay, dropped = _drop_repeated_timestamps(import_f1r(source_path))
    circuit_data = json.loads(source_path.read_text(encoding="utf-8"))["circuit"]
    circuit = Circuit(
        circuit_id=circuit_data["circuit_id"],
        circuit_name=str(circuit_data["circuit_name"]),
        country=str(circuit_data["country"]),
        min_x=float(circuit_data["min_x"]),
        max_x=float(circuit_data["max_x"]),
        min_y=float(circuit_data["min_y"]),
        max_y=float(circuit_data["max_y"]),
        default_track_width=float(circuit_data["default_track_width"]),
    )
    provenance = {
        "data_kind": "unknown",
        "processing": [{
            "activity": "converted from f1r.v1",
            "tool": "F1 Replay",
            "tool_version": f1_replay.__version__,
            "at": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "notes": None,
        }],
        "limitations": list(V1_LIMITATIONS),
    }
    if dropped:
        provenance["limitations"].append(
            f"{dropped} f1r.v1 sample{'' if dropped == 1 else 's'} with a repeated timestamp "
            f"{'was' if dropped == 1 else 'were'} dropped (the first sample at each time is kept)."
        )
    return export_f1r(replay, target_path, circuit=circuit, provenance=provenance)


def _drop_repeated_timestamps(replay: LoadedWeekendReplay) -> tuple[LoadedWeekendReplay, int]:
    """v1 allows equal timestamps per driver; v2 needs them strictly increasing.

    Keeps the first sample at each timestamp (v1 samples are already sorted).
    """
    from dataclasses import replace

    dropped = 0
    sessions = []
    for session in replay.sessions:
        drivers = []
        for driver in session.drivers:
            kept, last = [], None
            for sample in driver.samples:
                if last is not None and sample.timestamp <= last:
                    dropped += 1
                    continue
                kept.append(sample)
                last = sample.timestamp
            drivers.append(replace(driver, samples=tuple(kept)))
        sessions.append(replace(session, drivers=tuple(drivers)))
    return replace(replay, sessions=tuple(sessions)), dropped
