"""Export functions for the custom .f1r race replay format."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from f1_replay.errors.f1r_errors import F1RInvalidExtensionError
from f1_replay.models.circuit import Circuit
from f1_replay.models.replay_loading import LoadedReplaySession, LoadedWeekendReplay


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
) -> Path:
    """Export session information to a custom .f1r file.

    Raises:
        F1RInvalidExtensionError: If the target file path does not end with .f1r.
    """
    target_path = Path(path)
    if target_path.suffix.lower() != ".f1r":
        raise F1RInvalidExtensionError(
            f"Expected .f1r file extension for export, got: '{target_path.name}'"
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    payload = session_to_f1r_dict(session, circuit=circuit)
    target_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target_path
