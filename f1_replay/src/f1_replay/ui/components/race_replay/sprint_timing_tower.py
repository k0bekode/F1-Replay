"""Sprint timing-tower presentation policy."""

from f1_replay.ui.components.race_replay.timing_tower_mode import TimingTowerMode


# 
# - timing_tower.py ("from f1_replay.ui.components.race_replay.sprint_timing_tower import SprintTimingTower")


class SprintTimingTower(TimingTowerMode):
    """Show the race-style tower while retaining an explicit Sprint identity."""

    name = "sprint"
