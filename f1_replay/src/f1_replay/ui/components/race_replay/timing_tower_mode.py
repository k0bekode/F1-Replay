"""Shared contract for session-specific timing-tower presentation."""

from __future__ import annotations

from f1_replay.models.replay_page import TimingTowerRowFrame


# 
# - qualifying_timing_tower.py ("from f1_replay.ui.components.race_replay.timing_tower_mode import (")
# - race_timing_tower.py ("from f1_replay.ui.components.race_replay.timing_tower_mode import TimingTowerMode")
# - sprint_timing_tower.py ("from f1_replay.ui.components.race_replay.timing_tower_mode import TimingTowerMode")
# - timing_tower.py ("from f1_replay.ui.components.race_replay.timing_tower_mode import status_or_interval")


def status_or_interval(row: TimingTowerRowFrame) -> str:
    """Return the race-style status or interval for one tower row."""

    status = row.status_text.strip().casefold()
    if status == "retired":
        return "RETIRED"
    if status == "out":
        return "OUT"
    if status in {"dns", "stopped"}:
        return status.upper()
    if status == "no data":
        return "—"
    return row.interval_text.strip() or "--"


class TimingTowerMode:
    """Default race-style timing policy used by a concrete session tower."""

    name = "race"
    qualifying = False
    show_sector_progress = False

    def timing_text(
        self, row: TimingTowerRowFrame, pulse_remaining: float
    ) -> str:
        return status_or_interval(row)
