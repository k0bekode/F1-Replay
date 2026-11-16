from collections.abc import Sequence
from math import isfinite

import numpy as np


# 
# - boundary_builder.py ("from f1_replay.track.vector_math import calculate_track_vectors")
# - track_generator.py ("from f1_replay.track.vector_math import calculate_track_vectors")


Point = np.ndarray


def calculate_track_vectors(
    points: Sequence[Sequence[float]], *, closed: bool = True
) -> tuple[list[Point], list[Point]]:
    """Calculate matching tangent and normal vectors for an entire centre line."""

    try:
        if isinstance(points, (str, bytes)) or not isinstance(points, Sequence):
            raise TypeError("points must be a sequence of coordinates")

        validated = np.array(points, dtype=np.float64)

        if len(validated.shape) != 2 or validated.shape[1] != 2:
            raise ValueError("Each point must contain exactly two coordinates")

        if not np.all(np.isfinite(validated)):
            raise ValueError("All coordinates must be finite numbers")

        if any(
            isinstance(c, (str, bytes, bool))
            for p in points
            for c in (p if isinstance(p, Sequence) else [])
        ):
            raise TypeError("Coordinates must be numeric and not boolean or string")

    except (TypeError, ValueError, AttributeError):
        validated_list = []
        for i, p in enumerate(points):
            validated_list.append(_validate_vector(p, f"points[{i}]"))
        validated = np.array(validated_list)
    has_duplicate_closing = (
        closed and len(validated) >= 2 and np.array_equal(validated[0], validated[-1])
    )
    working_points = validated[:-1] if has_duplicate_closing else validated

    minimum_points = 3 if closed else 2
    if len(working_points) < minimum_points:
        track_type = "closed" if closed else "open"
        raise ValueError(
            f"A {track_type} centre line requires at least {minimum_points} distinctly positioned points"
        )

    if closed:
        prev_points = np.roll(working_points, 1, axis=0)
        next_points = np.roll(working_points, -1, axis=0)
    else:
        prev_points = np.empty_like(working_points)
        next_points = np.empty_like(working_points)

        prev_points[0], next_points[0] = working_points[0], working_points[1]
        prev_points[-1], next_points[-1] = working_points[-2], working_points[-1]

        prev_points[1:-1] = working_points[:-2]
        next_points[1:-1] = working_points[2:]

    directions = next_points - prev_points
    magnitudes = np.linalg.norm(directions, axis=1, keepdims=True)

    if np.any(magnitudes == 0):
        raise ValueError(
            "Tangent calculation encountered a zero-magnitude direction vector."
        )

    tangents_array = directions / magnitudes
    normals_array = np.stack([-tangents_array[:, 1], tangents_array[:, 0]], axis=1)

    tangents = list(tangents_array)
    normals = list(normals_array)

    if has_duplicate_closing:
        tangents.append(tangents[0])
        normals.append(normals[0])

    return tangents, normals


def _validate_vector(vector: Sequence[float], name: str) -> Point:
    """Validate and convert a two-dimensional point or vector."""
    if isinstance(vector, np.ndarray):
        if vector.shape != (2,):
            raise ValueError(f"{name} must contain exactly two values")
        return vector

    if isinstance(vector, (str, bytes)) or not isinstance(vector, Sequence):
        raise TypeError(f"{name} must be a sequence containing two numbers")

    if len(vector) != 2:
        raise ValueError(f"{name} must contain exactly two values")

    values: list[float] = []
    for component in vector:
        if isinstance(component, bool) or not isinstance(
            component,
            (int, float, np.integer, np.floating),
        ):
            raise TypeError(f"{name} components must be numeric")
        numeric_component = float(component)
        if not isfinite(numeric_component):
            raise ValueError(f"{name} components must be finite")
        values.append(numeric_component)

    return np.array([values[0], values[1]])
