"""Importer and parser for custom .f1r race replay files."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from f1_replay.errors.f1r_errors import (
    F1RInvalidExtensionError,
    F1RMalformedFileError,
    F1RValidationError,
)
from f1_replay.importers.f1r_v2_adapter import import_v2, is_v2_package
from f1_replay.models.circuit import Circuit
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
)
from f1_replay.models.replay_sample import ReplaySample
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.validation.race_data_validator import validate_race_samples


SUPPORTED_FORMAT_VERSION = "f1r.v1"
MANDATORY_SECTIONS = ("format_version", "race_metadata", "circuit", "drivers", "samples")
CIRCUIT_MANDATORY_KEYS = (
    "circuit_id",
    "circuit_name",
    "country",
    "min_x",
    "max_x",
    "min_y",
    "max_y",
    "default_track_width",
)
RACE_MANDATORY_KEYS = ("race_name", "season", "round_number")


def import_f1r(path: str | Path, *, validate: bool = True) -> LoadedWeekendReplay:
    """Read, parse, and validate a .f1r file (v2 package or legacy v1 JSON).

    Raises:
        F1RInvalidExtensionError: If the file does not have a .f1r extension.
        F1RMalformedFileError: If the file is corrupt, truncated, an unsupported
            version, or has missing sections.
        F1RIntegrityError: If a v2 part does not match its SHA-256 (a subclass of
            F1RMalformedFileError).
        F1RValidationError: If the telemetry or race data fails domain validation.
        FileNotFoundError: If the file does not exist.
    """
    target_path = Path(path)
    if target_path.suffix.lower() != ".f1r":
        raise F1RInvalidExtensionError(
            f"Expected a .f1r file, got '{target_path.name}' with extension '{target_path.suffix}'."
        )

    if not target_path.is_file():
        raise FileNotFoundError(f"File not found: {target_path}")

    # f1r.v2 is a ZIP package; anything else is read as legacy f1r.v1 JSON.
    if is_v2_package(target_path):
        return import_v2(target_path, validate=validate)

    try:
        content = target_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as err:
        raise F1RMalformedFileError(f"Corrupt .f1r file (not UTF-8 JSON): {err}") from err
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as err:
        raise F1RMalformedFileError(f"Corrupt or truncated .f1r file: {err}") from err

    if isinstance(payload, dict) and payload.get("format_version") == "f1r.v2":
        raise F1RMalformedFileError(
            "This file says it is f1r.v2 but is JSON. f1r.v2 files are ZIP packages; "
            "only f1r.v1 files are JSON."
        )
    return f1r_dict_to_session(payload, validate=validate)


def f1r_dict_to_session(payload: dict[str, Any], *, validate: bool = True) -> LoadedWeekendReplay:
    """Parse and validate a .f1r dictionary structure into a LoadedWeekendReplay."""
    if not isinstance(payload, dict):
        raise F1RMalformedFileError("Root of .f1r file must be a JSON object.")

    # 1. Mandatory sections check
    for section in MANDATORY_SECTIONS:
        if section not in payload:
            raise F1RMalformedFileError(f"Missing mandatory section in .f1r file: '{section}'")

    # Exact match: a newer file such as f1r.v2 must fail clearly here rather
    # than be read with v1 rules.
    version_str = str(payload["format_version"])
    if version_str != SUPPORTED_FORMAT_VERSION:
        raise F1RMalformedFileError(
            f"Unsupported format version: '{version_str}'. "
            f"Expected '{SUPPORTED_FORMAT_VERSION}'."
        )

    # 2. Section types check
    if not isinstance(payload["race_metadata"], dict):
        raise F1RMalformedFileError("'race_metadata' must be a dictionary.")
    if not isinstance(payload["circuit"], dict):
        raise F1RMalformedFileError("'circuit' must be a dictionary.")
    if not isinstance(payload["drivers"], list):
        raise F1RMalformedFileError("'drivers' must be a list.")
    if not isinstance(payload["samples"], list):
        raise F1RMalformedFileError("'samples' must be a list.")
    if len(payload["drivers"]) == 0:
        raise F1RMalformedFileError("'drivers' section cannot be empty.")

    race_data = payload["race_metadata"]
    circuit_data = payload["circuit"]
    drivers_data = payload["drivers"]
    raw_samples = payload["samples"]

    # 3. Keys within sections
    for k in CIRCUIT_MANDATORY_KEYS:
        if k not in circuit_data:
            raise F1RMalformedFileError(f"Circuit section missing key: '{k}'")
    for k in RACE_MANDATORY_KEYS:
        if k not in race_data:
            raise F1RMalformedFileError(f"race_metadata missing key: '{k}'")

    try:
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
    except (ValueError, TypeError) as err:
        raise F1RMalformedFileError(f"Invalid numeric values in circuit section: {err}") from err

    # 4. Construct domain ReplaySample records
    replay_samples: list[ReplaySample] = []
    for idx, s in enumerate(raw_samples, start=1):
        if not isinstance(s, dict):
            raise F1RMalformedFileError(f"Sample at index {idx} must be a dictionary.")
        driver_id = s.get("driver_id", "")
        driver_code = s.get("driver_code", driver_id)
        replay_samples.append(
            ReplaySample(
                sample_id=s.get("sample_id", f"{driver_id}_{idx}"),
                race_entry_id=s.get("race_entry_id", f"entry_{driver_id}"),
                driver_id=driver_id,
                driver_code=driver_code,
                lap_number=s.get("lap_number"),  # type: ignore[arg-type]
                replay_timestamp=s.get("replay_timestamp"),  # type: ignore[arg-type]
                x_coordinate=s.get("x_coordinate"),  # type: ignore[arg-type]
                y_coordinate=s.get("y_coordinate"),  # type: ignore[arg-type]
                speed_kmh=s.get("speed_kmh"),  # type: ignore[arg-type]
                race_position=s.get("race_position"),  # type: ignore[arg-type]
                lap_time=float(s["lap_time"]) if s.get("lap_time") is not None else None,
                sector_time=float(s["sector_time"]) if s.get("sector_time") is not None else None,
            )
        )

    # 5. Validation using validate_race_samples
    if validate:
        val_result = validate_race_samples(
            replay_samples,
            circuit,
            driver_count=len(drivers_data),
        )
        if not val_result.is_valid:
            raise F1RValidationError(
                f"Validation failed for .f1r file:\n{val_result.error_message}",
                validation_result=val_result,
            )

    # 6. Build LoadedReplaySession & LoadedWeekendReplay
    samples_by_driver: dict[str, list[ReplaySample]] = defaultdict(list)
    for sample in replay_samples:
        samples_by_driver[str(sample.driver_id)].append(sample)

    driver_series_list: list[DriverReplaySeries] = []
    for d in drivers_data:
        driver_id = str(d.get("driver_id", d.get("driver_code", "")))
        driver_code = str(d.get("driver_code", driver_id))
        d_samples = samples_by_driver.get(driver_id, [])
        d_samples.sort(key=lambda s: float(s.replay_timestamp) if s.replay_timestamp is not None else 0.0)

        converted_samples = tuple(
            DriverReplaySample(
                timestamp=float(s.replay_timestamp) if s.replay_timestamp is not None else 0.0,
                x_coordinate=float(s.x_coordinate) if s.x_coordinate is not None else None,
                y_coordinate=float(s.y_coordinate) if s.y_coordinate is not None else None,
                speed_kmh=float(s.speed_kmh) if s.speed_kmh is not None else None,
                lap_number=int(s.lap_number) if s.lap_number is not None else None,
                race_position=int(s.race_position) if s.race_position is not None else None,
                last_lap_time_seconds=s.lap_time,
            )
            for s in d_samples
        )

        driver_series_list.append(
            DriverReplaySeries(
                driver_code=driver_code,
                driver_name=str(d.get("driver_name", driver_code)),
                team_name=str(d.get("team", "")),
                team_colour=str(d["team_colour"]) if d.get("team_colour") else None,
                driver_number=str(d.get("driver_number", "")),
                grid_position=int(d["grid_position"]) if d.get("grid_position") is not None else None,
                samples=converted_samples,
            )
        )

    session_type_str = str(race_data.get("session_type", "race")).lower()
    session_type = (
        ReplaySessionType(session_type_str)
        if session_type_str in [e.value for e in ReplaySessionType]
        else ReplaySessionType.RACE
    )
    scheduled_start = None
    if race_data.get("scheduled_start"):
        try:
            scheduled_start = datetime.fromisoformat(str(race_data["scheduled_start"]))
        except ValueError:
            scheduled_start = None

    scheduled = ReplaySession(
        session_type=session_type,
        session_number=1,
        scheduled_start=scheduled_start,
    )

    max_timestamp = 0.0
    max_lap = 1
    for s in replay_samples:
        if s.replay_timestamp is not None and isinstance(s.replay_timestamp, (int, float)):
            max_timestamp = max(max_timestamp, float(s.replay_timestamp))
        if s.lap_number is not None and isinstance(s.lap_number, int):
            max_lap = max(max_lap, s.lap_number)

    duration_seconds = float(race_data.get("duration_seconds", max_timestamp))
    lap_count = race_data.get("lap_count", max_lap)

    loaded_session = LoadedReplaySession(
        scheduled_session=scheduled,
        event_name=str(race_data["race_name"]),
        drivers=tuple(driver_series_list),
        duration_seconds=duration_seconds,
        lap_count=int(lap_count) if lap_count is not None else None,
        available_data=("position", "telemetry"),
        circuit_name=circuit.circuit_name,
        country_name=circuit.country,
    )

    plan = WeekendReplayPlan(
        season=int(race_data["season"]),
        round_number=int(race_data["round_number"]),
        event_name=str(race_data["race_name"]),
        scope=ReplayScope.RACE_ONLY,
        sessions=(scheduled,),
    )

    return LoadedWeekendReplay(plan=plan, sessions=(loaded_session,))
