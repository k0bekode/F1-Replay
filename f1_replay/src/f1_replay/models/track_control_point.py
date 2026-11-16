from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.track_control_point import TrackControlPoint")
# - track_data_validator.py ("from f1_replay.models.track_control_point import TrackControlPoint")


"""
Represents a single control point on a race track.
This dataclass is immutable because the control points on a track are fixed.

Attributes:
    control_point_id: The unique identifier for the control point.
    circuit_id: The identifier of the circuit to which this control point belongs.
    point_order: The sequential order of the control point along the circuit.
    x_coordinate: The x-coordinate of the control point.
    y_coordinate: The y-coordinate of the control point.

Objectives:
    2.1.1 Circuit ID
    2.1.3 Control point ID
    2.1.4 X-coordinate
    2.1.5 Y-coordinate
    2.1.6 Track width
    2.2.2 Every control point has a numeric X-coordinate and Y-coordinate.
    2.2.3 Every coordinate is inside the declared circuit coordinate bounds.
    2.2.4 Track width is a number greater than 0.
    6.1.6 TrackControlPoint
    8.1.6 TrackControlPoint
    8.3.5 TrackControlPoint to Circuit
    9.4.6 Control point list
"""


@dataclass(frozen=True)
class TrackControlPoint:
    control_point_id: int | str
    circuit_id: int | str
    point_order: int
    x_coordinate: float
    y_coordinate: float
    track_width: float
