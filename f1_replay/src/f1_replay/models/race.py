from dataclasses import dataclass
from datetime import date


# 
# - __init__.py ("from f1_replay.models.race import Race")


"""
Represents a race.
This dataclass is immutable because the races are fixed.

Attributes:
    race_id: The unique identifier for the race.
    circuit_id: The identifier of the circuit where the race took place.
    race_name: The name of the race.
    season: The season of the race.
    session_type: The type of session.
    race_date: The date of the race.

Objectives:
    6.1.2 Race
    8.1.1 Race
    8.3.1 Race to Circuit
    8.3.2 RaceEntry to Race
    8.3.7 RaceEvent to Race
    8.3.8 WeatherCondition to Race
    8.6.3 Race name
"""


@dataclass(frozen=True)
class Race:
    race_id: int | str
    circuit_id: int | str
    race_name: str
    season: int
    session_type: str
    race_date: date | None = None
