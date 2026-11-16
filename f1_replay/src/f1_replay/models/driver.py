from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.driver import Driver")


"""
Represents a driver in a race.
This dataclass is immutable because the drivers in a race are fixed.

Attributes:
    driver_id: The unique identifier for the driver.
    driver_code: The code of the driver.
    driver_name: The name of the driver.
    team: The team of the driver.

Objectives:
    1.1.1 Driver ID
    1.1.2 Driver name or driver code or team
    1.2.1 Driver ID is not empty.
    4.1.1 Driver code
    4.4.1 Driver name
    4.4.2 Team
    6.1.1 Driver
    8.1.3 Driver
    8.3.3 RaceEntry to Driver
    8.6.1 Driver
"""


@dataclass(frozen=True)
class Driver:
    driver_id: int | str
    driver_code: str
    driver_name: str
    team: str
