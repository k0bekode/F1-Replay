"""Stable data-source boundary for the production Timing Tower.

PostgreSQL integration can implement this protocol later.  The renderer and the
standalone preview only consume immutable ``TimingTowerFrame`` values.
"""

from __future__ import annotations

from enum import Enum
from typing import Protocol, runtime_checkable

from f1_replay.models.replay_page import TimingTowerFrame


# 
# - __init__.py ("from f1_replay.timing.data_source import (")
# - demo_timing_source.py ("from f1_replay.timing.data_source import DemoAction, SessionMode, TimingMode")
# - timing_tower_preview.py ("from f1_replay.timing.data_source import DemoAction, SessionMode, TimingMode")


class SessionMode(str, Enum):
    """Session presentations supported by the standalone tower."""

    RACE = "race"
    SPRINT = "sprint"
    QUALIFYING = "qualifying"


class TimingMode(str, Enum):
    """Race timing comparison shown to the right of every driver."""

    GAP = "gap"
    INTERVAL = "interval"


class DemoAction(str, Enum):
    """Deterministic state changes available in the development preview."""

    OVERTAKE = "overtake"
    PIT = "pit"
    FINISH = "finish"
    FASTEST_LAP = "fastest-lap"
    INVESTIGATION = "investigation"
    RETIREMENT = "retirement"


@runtime_checkable
class TimingTowerDataSource(Protocol):
    """Supply complete in-memory frames without coupling the UI to storage."""

    @property
    def paused(self) -> bool:
        """Return whether simulated time is paused."""

    def frame(self) -> TimingTowerFrame:
        """Return the current immutable presentation frame."""

    def update(self, elapsed_seconds: float) -> None:
        """Advance the source by a finite, non-negative wall-clock duration."""

    def reset(self) -> None:
        """Restore the selected scenario to its deterministic initial state."""

    def toggle_pause(self) -> None:
        """Pause or resume source updates."""

    def toggle_timing_mode(self) -> bool:
        """Toggle GAP/INTERVAL when supported and report whether it changed."""

    def trigger(self, action: DemoAction) -> None:
        """Apply a deterministic development action."""
