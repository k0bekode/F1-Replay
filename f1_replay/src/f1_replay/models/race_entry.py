from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.race_entry import RaceEntry")


"""
Represents a single entry of a driver in a race.
This dataclass is immutable because the race entries for a driver in a race are fixed.

Attributes:
    race_entry_id: The unique identifier for the race entry.
    race_id: The identifier of the race.
    driver_id: The identifier of the driver.
    starting_position: The starting position of the driver in the race.
    finishing_position: The finishing position of the driver in the race.

Objectives:
    8.1.4 RaceEntry
    8.3.2 RaceEntry to Race
    8.3.3 RaceEntry to Driver
    8.3.4 ReplaySample to RaceEntry
"""


@dataclass(frozen=True)
class RaceEntry:
    race_entry_id: int | str
    race_id: int | str
    driver_id: int | str
    starting_position: int | None = None
    finishing_position: int | None = None
