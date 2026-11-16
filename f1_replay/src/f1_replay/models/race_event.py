from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.race_event import RaceEvent")


"""
Represents a significant event that occurs during a race.
This dataclass is immutable because the race events are fixed.

Attributes:
    event_id: The unique identifier for the race event.
    race_id: The identifier of the race.
    replay_timestamp: The timestamp of the event.
    event_type: The type of event (e.g., 'DRS', 'PIT_STOP').
    lap_number: The lap number of the event.
    description: A description of the event.

Objectives:
    6.1.4 RaceEvent
    8.1.8 RaceEvent
    8.3.7 RaceEvent to Race
    8.6.5 Race event type
"""


@dataclass(frozen=True)
class RaceEvent:
    event_id: int | str
    race_id: int | str
    replay_timestamp: float
    event_type: str
    lap_number: int | None = None
    description: str | None = None
