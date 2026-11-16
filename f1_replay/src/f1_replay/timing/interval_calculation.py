"""Interval calculation module for Timing Tower leaderboard presentation."""

from __future__ import annotations


# 
# - __init__.py ("from f1_replay.timing.interval_calculation import calculate_interval")


def calculate_interval(
    driver_position: int,
    driver_timestamp: float | None,
    preceding_timestamp: float | None,
    interval_seconds: float | None = None,
) -> str:
    """Calculate and format the interval to car ahead string (e.g. "+0.450")."""
    if driver_position == 1:
        return "Leader"
    if interval_seconds is not None:
        if interval_seconds <= 0:
            return "+0.000"
        return f"+{interval_seconds:.3f}"
    if driver_timestamp is None or preceding_timestamp is None:
        return "--"
    diff = driver_timestamp - preceding_timestamp
    if diff <= 0:
        return "+0.000"
    return f"+{diff:.3f}"
