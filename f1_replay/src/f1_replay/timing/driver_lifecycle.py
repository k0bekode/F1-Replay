"""Driver lifecycle state machine and status badge resolution."""

from __future__ import annotations

from bisect import bisect_right
from enum import Enum
from math import isfinite
from typing import TYPE_CHECKING

from f1_replay.models.race_timing import FastestLapEvent, PitTimer


# 
# - __init__.py ("from f1_replay.timing.driver_lifecycle import (")
# - driver_status_manager.py ("from f1_replay.timing.driver_lifecycle import DriverLifecycleState")
# - driver_view_adapter.py ("from f1_replay.timing.driver_lifecycle import (")
# - page_controller.py ("from f1_replay.timing.driver_lifecycle import (")


if TYPE_CHECKING:
    from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries
class DriverLifecycleState(str, Enum):
    """Mutually exclusive primary lifecycle state for a driver at timestamp t."""

    ACTIVE = "active"
    PITTING = "pitting"
    RETIRED = "retired"
    FINISHED = "finished"
    NOT_STARTED = "not_started"
    DNS = "dns"
    STOPPED = "stopped"
    UNKNOWN = "unknown"


def pit_timer_at(
    driver: DriverReplaySeries, timestamp: float, *, exit_display_seconds: float = 5.0
) -> PitTimer:
    """Never expose a future exit/duration while replaying an earlier entry."""
    for visit in reversed(driver.pit_visits):
        if timestamp < max(visit.active_from, visit.entry_timestamp or 0.0):
            continue
        if visit.exit_timestamp is not None and timestamp >= visit.exit_timestamp:
            elapsed = timestamp - visit.exit_timestamp
            return PitTimer(
                "OUT PIT" if elapsed < exit_display_seconds else "",
                elapsed,
                visit.visit_id,
                visit.entry_timestamp,
                visit.exit_timestamp,
                visit.duration_seconds,
            )
        if visit.observed_until is not None and timestamp >= visit.observed_until:
            return PitTimer()
        return PitTimer(
            "IN PIT",
            timestamp - visit.entry_timestamp
            if visit.entry_timestamp is not None
            else None,
            visit.visit_id,
            visit.entry_timestamp,
        )
    return PitTimer()


def determine_driver_lifecycle(
    driver: DriverReplaySeries,
    sample: DriverReplaySample | None,
    current_timestamp: float,
    session_duration: float,
) -> DriverLifecycleState:
    """Determine the single, authoritative lifecycle state for a driver."""
    if driver.did_not_start:
        return DriverLifecycleState.DNS
    index = (
        bisect_right(
            driver.status_events, current_timestamp, key=lambda event: event.timestamp
        )
        - 1
    )
    event = driver.status_events[index] if index >= 0 else None
    if event is not None:
        terminal = {
            "retired": DriverLifecycleState.RETIRED,
            "finished": DriverLifecycleState.FINISHED,
            "dns": DriverLifecycleState.DNS,
        }
        if event.status in terminal:
            return terminal[event.status]
    if pit_timer_at(driver, current_timestamp).label == "IN PIT":
        return DriverLifecycleState.PITTING
    if event is not None and event.status == "stopped":
        return DriverLifecycleState.STOPPED
    if current_timestamp <= 0:
        return DriverLifecycleState.NOT_STARTED
    if sample is None or current_timestamp > sample.timestamp + 5.0:
        return DriverLifecycleState.UNKNOWN
    return DriverLifecycleState.ACTIVE


def compute_fastest_lap_driver_code(
    drivers: tuple[DriverReplaySeries, ...],
    current_timestamp: float,
) -> str | None:
    """Identify the driver code currently holding the fastest lap of the session."""
    best_time: float | None = None
    fastest_driver: str | None = None

    for driver in drivers:
        values = (
            (
                (lap.timestamp, lap.lap_time_seconds)
                for lap in driver.lap_completions
                if lap.counts_for_fastest
            )
            if driver.lap_completions
            else (
                (sample.timestamp, sample.last_lap_time_seconds)
                for sample in driver.samples
            )
        )
        for timestamp, lap_time in values:
            if timestamp > current_timestamp:
                break
            if (
                lap_time is not None
                and lap_time > 0
                and (best_time is None or lap_time < best_time)
            ):
                best_time = lap_time
                fastest_driver = driver.driver_code

    return fastest_driver


def fastest_lap_events(
    drivers: tuple[DriverReplaySeries, ...],
) -> tuple[FastestLapEvent, ...]:
    """Build strict race-record improvements, never repeated holder laps.

    Repeated telemetry last-lap values are not new crossing events. Ties retain
    the earlier holder. Officially uncounted laps are excluded, but their lap
    completion and duration remain available to other replay features.
    """
    crossings = sorted(
        (
            FastestLapEvent(
                lap.timestamp, driver.driver_code, lap.lap_number, lap.lap_time_seconds
            )
            for driver in drivers
            if not driver.did_not_start
            for lap in driver.lap_completions
            if lap.lap_time_seconds is not None
            and lap.counts_for_fastest
            and isfinite(lap.lap_time_seconds)
            and lap.lap_time_seconds > 0
        ),
        key=lambda event: (event.timestamp, event.driver_code),
    )
    records = []
    best = float("inf")
    for event in crossings:
        if event.lap_time_seconds < best:
            best = event.lap_time_seconds
            records.append(event)
    return tuple(records)


def resolve_outside_statuses(
    state: DriverLifecycleState,
    driver_code: str,
    fastest_lap_driver_code: str | None,
    is_investigated: bool = False,
) -> tuple[str, ...]:
    """Resolve up to 2 priority-sorted outside status badges for the timing tower."""
    if state in {DriverLifecycleState.RETIRED, DriverLifecycleState.DNS}:
        return ()

    badges: list[str] = []

    if state is DriverLifecycleState.FINISHED:
        badges.append("FLAG")
    elif state is DriverLifecycleState.PITTING:
        badges.append("P")

    if (
        driver_code == fastest_lap_driver_code
        and state is not DriverLifecycleState.RETIRED
    ):
        badges.append("FASTEST LAP")

    if is_investigated and len(badges) < 2:
        badges.append("INVESTIGATION")

    return tuple(badges[:2])
