"""Gap calculation module for Timing Tower leaderboard presentation."""

from __future__ import annotations


# 
# - __init__.py ("from f1_replay.timing.gap_calculation import calculate_gap_to_leader")


def calculate_gap_to_leader(
    driver_timestamp: float | None,
    leader_timestamp: float | None,
    driver_gap_seconds: float | None = None,
) -> str:
    """Calculate and format the gap to leader string (e.g. "+7.863")."""
    if driver_gap_seconds is not None:
        if driver_gap_seconds <= 0:
            return "Leader"
        return f"+{driver_gap_seconds:.3f}"
    if driver_timestamp is None or leader_timestamp is None:
        return "--"
    diff = driver_timestamp - leader_timestamp
    if diff <= 0:
        return "Leader"
    return f"+{diff:.3f}"
