from collections.abc import Sequence

import numpy as np


# 
# - track_generator.py ("from f1_replay.track.distance_calculator import calculate_cumulative_distances")


def calculate_distance_between_points(
    x1: float, y1: float, x2: float, y2: float
) -> float:
    """Calculates the Euclidean distance between two numeric coordinates."""
    for value in (x1, y1, x2, y2):
        if not isinstance(value, (int, float, np.number)):
            raise TypeError(f"Coordinates must be numeric, got {type(value).__name__}")

    return float(np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2))


def calculate_cumulative_distances(points: Sequence[Sequence[float]]) -> list[float]:
    """Calculates cumulative distances along an ordered list of 2D points."""
    if not points:
        return []

    for index, point in enumerate(points):
        if not isinstance(point, (tuple, list)):
            raise TypeError(
                f"Each point must be a tuple or list, got {type(point).__name__} at index {index}"
            )
        if len(point) != 2:
            raise ValueError(
                f"Each point must have exactly 2 elements (x, y), got shape {len(point)} at index {index}"
            )

    distances = [0.0]
    total_distance = 0.0

    for index in range(len(points) - 1):
        distance = calculate_distance_between_points(
            points[index][0],
            points[index][1],
            points[index + 1][0],
            points[index + 1][1],
        )
        total_distance += distance
        distances.append(total_distance)

    return distances
