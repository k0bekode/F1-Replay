from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.replay_state import ReplayState")
# - page_controller.py ("from f1_replay.models.replay_state import ReplayState")


"""
Represents the state of the replay.
This dataclass is mutable because the state of the replay can change.

Attributes:
    current_timestamp: The current timestamp of the replay.
    current_speed: The current speed of the replay.
    is_playing: Whether the replay is currently playing.
    selected_driver_id: The identifier of the currently selected driver.
    current_lap_number: The current lap number.

Objectives:
    3.3.1 Current replay timestamp.
    3.3.2 Current replay speed.
    3.3.3 Whether the replay is playing or paused.
    3.3.4 Selected driver ID.
    3.3.5 Current lap number.
    5.5 The program must display the current replay timestamp.
    5.6 The program must display the current replay speed.
    5.7 The program must display whether the replay is playing or paused.
    6.1.8 ReplayState
"""


@dataclass
class ReplayState:
    current_timestamp: float = 0.0
    current_speed: float = 1.0
    is_playing: bool = False
    selected_driver_id: int | str | None = None
    current_lap_number: int = 1
