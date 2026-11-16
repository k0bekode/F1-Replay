from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.models.generated_track_sample import GeneratedTrackSample")


"""
Represents a sample generated from the track data.
This dataclass is immutable because the generated track samples are fixed.

Attributes:
    generated_sample_id: The unique identifier for the generated track sample.
    circuit_id: The identifier of the circuit to which this generated track sample belongs.
    sample_order: The order of the generated track sample.
    centre_x: The x-coordinate of the centre of the generated track sample.
    centre_y: The y-coordinate of the centre of the generated track sample.
    inner_x: The x-coordinate of the inner edge of the generated track sample.
    inner_y: The y-coordinate of the inner edge of the generated track sample.
    outer_x: The x-coordinate of the outer edge of the generated track sample.
    outer_y: The y-coordinate of the outer edge of the generated track sample.
    tangent_x: The x-coordinate of the tangent of the generated track sample.
    tangent_y: The y-coordinate of the tangent of the generated track sample.
    normal_x: The x-coordinate of the normal of the generated track sample.
    normal_y: The y-coordinate of the normal of the generated track sample.
    cumulative_distance: The cumulative distance of the generated track sample.

Objectives:
    2.3.1 A centre line.
    2.3.2 An inner track boundary.
    2.3.3 An outer track boundary.
    2.3.4 A tangent vector for each generated track sample.
    2.3.5 A normal vector for each generated track sample.
    2.3.6 A cumulative lap distance value for each generated track sample.
    6.1.7 GeneratedTrackSample
    6.3 The program must calculate the distance between neighbouring generated track points.
    6.4 The program must calculate tangent vectors from neighbouring generated track points.
    6.5 The program must calculate normal vectors from tangent vectors.
    6.6 The program must calculate inner and outer track boundaries by offsetting the centre line using the normal vector and track width.
    6.7 The program must calculate cumulative distance around the lap.
    8.1.7 GeneratedTrackSample
    8.3.6 GeneratedTrackSample to Circuit
    10.2.1 Centre line points
    10.2.2 Inner boundary points
    10.2.3 Outer boundary points
    10.2.4 Tangent vectors
    10.2.5 Normal vectors
    10.2.6 Cumulative lap distance values
"""


@dataclass(frozen=True)
class GeneratedTrackSample:
    generated_sample_id: int | str
    circuit_id: int | str
    sample_order: int
    centre_x: float
    centre_y: float
    inner_x: float
    inner_y: float
    outer_x: float
    outer_y: float
    tangent_x: float
    tangent_y: float
    normal_x: float
    normal_y: float
    cumulative_distance: float
