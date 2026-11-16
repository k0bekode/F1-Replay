"""Small FastF1 timing adapter; the UI never depends on private API objects.

Raw timing retains pit/status transitions which FastF1's lap table does not
fully expose. If unavailable, lap crossings/pit boundaries remain usable.
"""

import logging
import re
from collections.abc import Mapping
from dataclasses import replace
from math import isfinite
from typing import Any

from f1_replay.importers.fastf1_access import is_auth_error
from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
    TyreCompoundUpdate,
)


# 
# - replay_session_loader.py ("from f1_replay.importers.race_timing import (")


LOGGER = logging.getLogger(__name__)


def seconds(value: Any) -> float | None:
    try:
        if hasattr(value, "total_seconds"):
            value = value.total_seconds()
        elif isinstance(value, str) and ":" in value:
            parts = value.split(":")
            value = sum(float(part) * 60**i for i, part in enumerate(reversed(parts)))
        value = float(value)
        return value if isfinite(value) else None
    except (TypeError, ValueError, OverflowError):
        return None


def integer(value: Any) -> int | None:
    number = seconds(value)
    return int(number) if number is not None and number.is_integer() else None


def text(value: Any) -> str:
    result = str(value).strip() if value is not None else ""
    return "" if result.casefold() in {"nan", "nat", "none", "<na>"} else result


def fetch_timing(session: Any) -> tuple[list, str | None]:
    # Explicit seam for fixtures/import adapters. Do not initiate network calls
    # for generic objects, and do not monkeypatch the FastF1 session loader.
    supplied = getattr(session, "replay_timing_data", None)
    if supplied is not None:
        return list(supplied), None
    import fastf1

    if not isinstance(session, fastf1.core.Session):
        return [], "Detailed timing feed unavailable; using recorded lap checkpoints."
    try:
        from fastf1 import _api
        raw = _api.fetch_page(session.api_path, "timing_data")
        if raw:
            return raw, None
    except Exception as error:  # optional private adapter must not break a loaded race
        LOGGER.warning("Detailed race timing unavailable", exc_info=True)
        if is_auth_error(error):
            return [], (
                "Detailed timing needs an F1 account sign-in; "
                "using recorded lap checkpoints."
            )
    return [], "Detailed timing feed unavailable; using recorded lap checkpoints."


def split_timing(raw: list, origin: float) -> dict[str, list[tuple[float, dict]]]:
    """Group updates by number after attaching contemporaneous gap references."""
    grouped: dict[str, list[tuple[float, dict]]] = {}
    positions: dict[str, int] = {}
    position_times: dict[str, float] = {}
    for raw_time, packet in sorted(raw, key=lambda item: seconds(item[0]) or 0):
        timestamp = seconds(raw_time)
        if timestamp is None or not isinstance(packet, Mapping):
            continue
        lines = packet.get("Lines", {})
        if not isinstance(lines, Mapping):
            continue
        for number, line in lines.items():
            if isinstance(line, Mapping):
                position = integer(line.get("Position"))
                if position is not None and position > 0:
                    positions[str(number)] = position
                    position_times[str(number)] = timestamp

        def number_at(position):
            return max(
                (number for number, pos in positions.items() if pos == position),
                key=lambda number: position_times[number],
                default=None,
            )

        leader = number_at(1)
        for number, line in lines.items():
            if not isinstance(line, Mapping):
                continue
            relevant = {
                key: value
                for key, value in line.items()
                if key
                in {
                    "Position",
                    "GapToLeader",
                    "IntervalToPositionAhead",
                    "NumberOfLaps",
                    "InPit",
                    "Stopped",
                    "Retired",
                }
            }
            if not relevant:
                continue
            number = str(number)
            relevant["leader_number"] = leader
            relevant["ahead_number"] = number_at(positions.get(number, 0) - 1)
            grouped.setdefault(number, []).append((timestamp - origin, relevant))
    return grouped


def lap_records(rows: list[Mapping], origin: float) -> tuple[LapCompletion, ...]:
    completions = {}
    for row in rows:
        lap = integer(row.get("LapNumber"))
        end = seconds(row.get("Time"))
        # FastF1 generates assumed final laps for stopped cars. They are not
        # recorded crossings and must not appear as actual TIME results.
        if (
            lap is None
            or lap < 1
            or end is None
            or end <= origin
            or row.get("FastF1Generated") is True
            or str(row.get("FastF1Generated")).lower() == "true"
        ):
            continue
        position = integer(row.get("Position"))
        completions[lap] = LapCompletion(
            lap,
            end - origin,
            position if position and position > 0 else None,
            seconds(row.get("LapTime")),
            # FastF1's fastest-lap selector uses counted personal bests. Its
            # post-session deletion flags exclude laps disallowed by officials.
            counts_for_fastest=(
                text(row.get("Deleted")).casefold() != "true"
                and text(row.get("IsPersonalBest")).casefold() != "false"
            ),
            sector_1_seconds=seconds(row.get("Sector1Time")),
            sector_2_seconds=seconds(row.get("Sector2Time")),
            sector_3_seconds=seconds(row.get("Sector3Time")),
            # A valid non-personal-best lap can still contain a race-best
            # individual sector, so only deletion invalidates sector records.
            counts_for_sector_records=(text(row.get("Deleted")).casefold() != "true"),
            sector_1_timestamp=_relative_time(row.get("Sector1SessionTime"), origin),
            sector_2_timestamp=_relative_time(row.get("Sector2SessionTime"), origin),
            sector_3_timestamp=_relative_time(row.get("Sector3SessionTime"), origin),
        )
    return tuple(sorted(completions.values(), key=lambda lap: lap.timestamp))


def _relative_time(value, origin: float) -> float | None:
    timestamp = seconds(value)
    if timestamp is None or timestamp < origin:
        return None
    return timestamp - origin


def prepare_driver_timing(
    updates: list[tuple[float, dict]],
    rows: list[Mapping],
    origin: float,
    *,
    duration: float,
    result: Mapping,
    race_finished_at: float | None,
) -> dict:
    completions = lap_records(rows, origin)
    snapshots: list[DriverTimingUpdate] = []
    events: list[DriverStatusEvent] = []
    pit_changes: list[tuple[float, bool]] = []
    state = DriverTimingUpdate(0.0)
    prior_pit = None
    prior_stopped = None
    retired = False
    for timestamp, line in updates:
        changes: dict[str, Any] = {"timestamp": max(0.0, timestamp)}
        if "Position" in line:
            pos = integer(line["Position"])
            changes["position"] = pos if pos and pos > 0 else None
            changes["position_timestamp"] = max(0.0, timestamp)
        if "NumberOfLaps" in line:
            changes["completed_laps"] = integer(line["NumberOfLaps"])
        if "GapToLeader" in line:
            changes["gap_to_leader"] = text(line["GapToLeader"]) or None
            changes["leader_number"] = line.get("leader_number")
        if "IntervalToPositionAhead" in line:
            value = line["IntervalToPositionAhead"]
            changes["interval_to_ahead"] = (
                text(value.get("Value") if isinstance(value, Mapping) else value)
                or None
            )
            changes["ahead_number"] = line.get("ahead_number")
        state = replace(state, **changes)
        if snapshots and snapshots[-1].timestamp == state.timestamp:
            snapshots[-1] = state
        else:
            snapshots.append(state)
        in_pit = line.get("InPit")
        if isinstance(in_pit, bool) and in_pit != prior_pit:
            # An initial False is a baseline, not a recorded pit exit.
            if prior_pit is not None or in_pit:
                pit_changes.append((timestamp, in_pit))
            prior_pit = in_pit
        if timestamp < 0:
            continue
        if isinstance(line.get("Retired"), bool) and line["Retired"] != retired:
            retired = line["Retired"]
            events.append(
                DriverStatusEvent(timestamp, "retired" if retired else "racing")
            )
        stopped = line.get("Stopped")
        if isinstance(stopped, bool) and stopped != prior_stopped:
            if not retired and (prior_stopped is not None or stopped):
                events.append(
                    DriverStatusEvent(timestamp, "stopped" if stopped else "racing")
                )
            prior_stopped = stopped

    events = _normalise_status_events(events)

    result_status = text(result.get("status")).casefold()
    dns = result_status in {"did not start", "did not qualify", "withdrawn"}
    grid = integer(result.get("grid_position"))
    # Grid zero alone is ambiguous: require recorded pit presence at lights out.
    pre_start_pit = next(
        (inside for t, inside in reversed(pit_changes) if t <= 0), None
    )
    pit_start = not dns and grid == 0 and pre_start_pit is True
    pit_source = "timing feed"
    if not pit_changes:
        pit_source = "lap timing"
        pit_changes = _lap_pit_changes(rows, origin)
        pit_start = (
            not dns
            and grid == 0
            and any(t >= 0 and not inside for t, inside in pit_changes)
        )
    visits = _pair_visits(pit_changes, rows, origin, duration, pit_start)
    visits = tuple(replace(visit, source=pit_source) for visit in visits)

    if dns:
        events = [DriverStatusEvent(0.0, "dns", "session entry")]
    elif race_finished_at is not None:
        finished_result = result_status in {"finished", "lapped"} or bool(
            re.fullmatch(r"\+\d+ laps?", result_status)
        )
        if finished_result:
            # The result may confirm completion, but is never displayed before
            # the final recorded crossing. Lapped finishers need not reach the
            # winner's lap count. A small feed delay at the flag is normal.
            last = completions[-1] if completions else None
            if last is not None and last.timestamp >= race_finished_at - 2.0:
                events.append(
                    DriverStatusEvent(last.timestamp, "finished", "final lap crossing")
                )
        elif result_status:
            # Any other classified result is a DNF/cause rather than a normal
            # finish. Results confirm the outcome but do not invent its time.
            latest_state = events[-1] if events else None
            if latest_state is not None and latest_state.status == "stopped":
                events.append(
                    DriverStatusEvent(
                        latest_state.timestamp,
                        "retired",
                        "final result confirms unresolved stop",
                    )
                )
            elif latest_state is None or latest_state.status != "retired":
                events.append(
                    DriverStatusEvent(
                        duration, "retired", "final result; instant unavailable"
                    )
                )

    return {
        "timing_updates": tuple(snapshots),
        "lap_completions": completions,
        "status_events": tuple(sorted(events, key=lambda event: event.timestamp)),
        "pit_visits": visits,
        "pit_lane_start": pit_start,
        "did_not_start": dns,
        "tyre_updates": () if dns else tyre_records(rows, origin),
    }


def _normalise_status_events(
    events: list[DriverStatusEvent],
) -> list[DriverStatusEvent]:
    """Remove duplicate and immediately-cleared retirement feed glitches."""
    ordered = sorted(events, key=lambda event: event.timestamp)
    result = []
    for index, event in enumerate(ordered):
        if event.status == "retired" and any(
            later.status == "racing" and 0 <= later.timestamp - event.timestamp <= 2.0
            for later in ordered[index + 1 :]
        ):
            continue
        if result and (
            result[-1].timestamp,
            result[-1].status,
        ) == (event.timestamp, event.status):
            continue
        result.append(event)
    return result


def tyre_records(rows: list[Mapping], origin: float) -> tuple[TyreCompoundUpdate, ...]:
    """Use lap compounds, confirming a new pit stint at its recorded exit.

    A pit out-lap starts at the timing line *inside* the lane. Assigning its
    compound there can show new tyres before service. PitOutTime is the first
    confirmed on-track boundary; exact fitting time is not supplied by laps.
    Unknown compounds clear the previous value rather than inventing a tyre.
    """
    observations = {}
    for row in rows:
        lap = integer(row.get("LapNumber"))
        start = seconds(row.get("LapStartTime"))
        if lap is None or lap < 1 or start is None:
            continue
        if str(row.get("FastF1Generated")).casefold() == "true":
            continue
        compound = text(row.get("Compound")).upper()
        if compound not in {"SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"}:
            compound = None
        exit_time = seconds(row.get("PitOutTime"))
        timestamp = start
        source = "lap start"
        # Lap 1 supplies the starting compound, including pit-lane starters.
        if lap > 1 and exit_time is not None and exit_time > start:
            timestamp = exit_time
            source = "pit exit"
        observations[max(0.0, timestamp - origin)] = TyreCompoundUpdate(
            max(0.0, timestamp - origin), compound, source
        )
    updates = []
    for timestamp in sorted(observations):
        record = observations[timestamp]
        if not updates or updates[-1].compound != record.compound:
            updates.append(record)
    return tuple(updates)


def _lap_pit_changes(rows: list[Mapping], origin: float) -> list[tuple[float, bool]]:
    changes = set()
    for row in rows:
        for name, inside in (("PitInTime", True), ("PitOutTime", False)):
            timestamp = seconds(row.get(name))
            if timestamp is not None:
                changes.add((timestamp - origin, inside))
    return sorted(changes)


def _pair_visits(changes, rows, origin, duration, pit_start) -> tuple[PitVisit, ...]:
    visits: list[PitVisit] = []
    entry = None
    inside = False
    active_from = 0.0

    def lap_at(timestamp):
        candidates = [
            (seconds(row.get("LapStartTime")), integer(row.get("LapNumber")))
            for row in rows
        ]
        candidates = [
            (t, lap)
            for t, lap in candidates
            if t is not None and t - origin <= timestamp
        ]
        return max(candidates, default=(None, None), key=lambda item: item[0])[1]

    def append(exit_time, observed_until=None):
        visits.append(
            PitVisit(
                len(visits) + 1,
                entry,
                exit_time,
                lap_at(entry) if entry is not None else None,
                lap_at(exit_time) if exit_time is not None else None,
                active_from=active_from,
                observed_until=observed_until,
            )
        )

    for timestamp, is_inside in changes:
        if timestamp < 0:
            inside = is_inside
            entry = None
            continue
        if timestamp > duration:
            break
        if is_inside:
            if not inside:
                entry, active_from = timestamp, timestamp
            inside = True
        elif inside:
            append(timestamp)
            inside, entry = False, None
        elif timestamp > 0:
            # Orphan exit: known exit, unknown entry. Do not assume the driver
            # was in the pits for the entire race before this observation.
            active_from = 0.0 if pit_start and not visits else timestamp
            append(timestamp)
    if inside:
        append(None, duration)
    return tuple(visits)
