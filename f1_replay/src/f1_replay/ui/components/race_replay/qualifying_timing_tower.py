"""Qualifying timing-tower presentation policy."""

from f1_replay.models.replay_page import TimingTowerRowFrame
from f1_replay.ui.components.race_replay.timing_tower_mode import (
    TimingTowerMode,
    status_or_interval,
)


# 
# - timing_tower.py ("from f1_replay.ui.components.race_replay.qualifying_timing_tower import (")


class QualifyingTimingTower(TimingTowerMode):
    """Show live lap/sector progress and qualifying-specific timing."""

    name = "qualifying"
    qualifying = True
    show_sector_progress = True

    def timing_text(
        self, row: TimingTowerRowFrame, pulse_remaining: float
    ) -> str:
        status = row.status_text.strip().casefold()
        if status in {"retired", "out", "dns", "stopped", "no data"}:
            return status_or_interval(row)
        if pulse_remaining > 0:
            sector = row.sector_timing.latest_completed_sector
            value = row.sector_timing.latest_completed_time_seconds
            if sector is not None and value is not None:
                return f"S{sector} {value:.3f}"
        value = row.sector_timing.current_lap_elapsed_seconds
        if value is None:
            return status_or_interval(row)
        minutes = int(value // 60)
        seconds = value - minutes * 60
        return f"{minutes}:{seconds:06.3f}" if minutes else f"{seconds:.3f}"
