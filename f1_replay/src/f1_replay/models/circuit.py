from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.circuit import Circuit")
# - race_data_validator.py ("from f1_replay.models.circuit import Circuit")
# - track_data_validator.py ("from f1_replay.models.circuit import Circuit")


"""
Represents a race circuit.
This dataclass is immutable because the circuits are fixed.

Attributes:
    circuit_id: The unique identifier for the circuit.
    circuit_name: The name of the circuit.
    country: The country where the circuit is located.
    min_x: The minimum x-coordinate of the circuit.
    max_x: The maximum x-coordinate of the circuit.
    min_y: The minimum y-coordinate of the circuit.
    max_y: The maximum y-coordinate of the circuit.
    default_track_width: The default width of the track.

Methods:
    contains_coordinate(x_coordinate, y_coordinate)
        Checks if a coordinate is within the bounds of the circuit.
        Returns a boolean indicating whether the coordinate is within the bounds of the circuit.

Objectives:
    1.2.5 X-coordinate and Y-coordinate are numbers (floats) inside the circuit coordinate bounds.
    2.1.1 Circuit ID
    2.1.2 Circuit name
    2.2.3 Every coordinate is inside the declared circuit coordinate bounds.
    6.1.3 Circuit
    8.1.2 Circuit
    8.3.1 Race to Circuit
    8.3.5 TrackControlPoint to Circuit
    8.3.6 GeneratedTrackSample to Circuit
    8.6.2 Circuit
    9.4.1 Circuit ID
    9.4.2 Circuit name
    9.4.3 Country
    9.4.4 Coordinate bounds
    9.4.5 Track width
"""


@dataclass(frozen=True)
class Circuit:
    circuit_id: int | str
    circuit_name: str
    country: str
    min_x: float
    max_x: float
    min_y: float
    max_y: float
    default_track_width: float

    def contains_coordinate(self, x_coordinate: float, y_coordinate: float) -> bool:
        return (
            self.min_x <= x_coordinate <= self.max_x
            and self.min_y <= y_coordinate <= self.max_y
        )
