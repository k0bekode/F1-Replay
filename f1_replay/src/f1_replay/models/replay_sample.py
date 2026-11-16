from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.replay_sample import ReplaySample")
# - race_data_validator.py ("from f1_replay.models.replay_sample import ReplaySample")


"""
Represents a single sample of a driver's telemetry data during a race.
This dataclass is immutable because the telemetry data for a driver in a race is fixed.

Attributes:
    sample_id: The unique identifier for the replay sample.
    race_entry_id: The identifier of the race entry to which this sample belongs.
    driver_id: The identifier of the driver to which this sample belongs.
    driver_code: The code of the driver to which this sample belongs.
    lap_number: The lap number of the sample.
    replay_timestamp: The timestamp of the sample.
    x_coordinate: The x-coordinate of the sample.
    y_coordinate: The y-coordinate of the sample.
    speed_kmh: The speed of the driver in km/h at the time of the sample.
    race_position: The position of the driver in the race at the time of the sample.
    lap_time: The time it took the driver to complete the lap at the time of the sample.
    sector_time: The time it took the driver to complete the sector at the time of the sample.

Objectives:
    1.1.1 Driver ID
    1.1.2 Driver name or driver code or team
    1.1.3 Lap number
    1.1.4 Replay timestamp in seconds
    1.1.5 X-coordinate
    1.1.6 Y-coordinate
    1.1.7 Speed in km/h
    1.1.8 Race position
    1.2.1 Driver ID is not empty.
    1.2.2 Lap number is a whole number greater than or equal to 1.
    1.2.3 Replay timestamp is a number greater than or equal to 0.
    1.2.4 Replay timestamps are in ascending order for each driver.
    1.2.5 X-coordinate and Y-coordinate are numbers inside the circuit coordinate bounds.
    1.2.6 Speed is a number greater than or equal to 0.
    1.2.7 Race position is a whole number from 1 to the number of drivers in the race.
    3.4 The program must update each car’s displayed position using the replay sample that matches the current replay timestamp.
    4.1.1 Driver code
    4.1.2 Race position
    4.1.3 Current lap
    4.1.4 Current speed
    4.4.3 Current speed
    4.4.4 Current lap
    4.4.5 Current race position
    4.4.6 Current X-coordinate and Y-coordinate
    4.4.7 Latest lap time where available
    4.4.8 Sector time where available
    6.1.5 ReplaySample
    8.1.5 ReplaySample
    8.3.4 ReplaySample to RaceEntry
"""


@dataclass(frozen=True)
class ReplaySample:
    sample_id: int | str
    race_entry_id: int | str
    driver_id: int | str
    driver_code: str
    lap_number: int
    replay_timestamp: float
    x_coordinate: float
    y_coordinate: float
    speed_kmh: float
    race_position: int
    lap_time: float | None = None
    sector_time: float | None = None
