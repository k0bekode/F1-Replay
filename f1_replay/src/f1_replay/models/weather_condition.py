from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.weather_condition import WeatherCondition")


"""
Represents the weather conditions during a race.
This dataclass is immutable because the weather conditions during a race are fixed.

Attributes:
    weather_id: The unique identifier for the weather condition.
    race_id: The identifier of the race.
    replay_timestamp: The timestamp of the weather condition.
    air_temperature: The temperature of the air.
    track_temperature: The temperature of the track.
    rainfall: Whether it is raining.
    weather_description: A description of the weather conditions.

Objectives:
    8.1.9 WeatherCondition
    8.3.8 WeatherCondition to Race
    8.6.4 Weather condition
"""


@dataclass(frozen=True)
class WeatherCondition:
    weather_id: int | str
    race_id: int | str
    replay_timestamp: float
    air_temperature: float | None = None
    track_temperature: float | None = None
    rainfall: bool | None = None
    weather_description: str | None = None
