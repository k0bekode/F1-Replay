"""Main-race timing-tower presentation policy."""

from f1_replay.ui.components.race_replay.timing_tower_mode import TimingTowerMode


# 
# - timing_tower.py ("from f1_replay.ui.components.race_replay.race_timing_tower import RaceTimingTower")


class RaceTimingTower(TimingTowerMode):
    """Show positions, gaps, intervals and race statuses without qualifying data."""

    name = "race"
