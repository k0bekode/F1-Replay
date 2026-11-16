from collections.abc import Sequence
from math import isfinite
from numbers import Real

import numpy as np

from f1_replay.track.vector_math import calculate_track_vectors


# 
# - track_generator.py ("from f1_replay.track.boundary_builder import build_track_boundaries")


Point = tuple[float, float]
TrackWidth = Real | Sequence[Real] | np.ndarray


def build_track_boundaries(
    points: Sequence[Sequence[float]],
    width_m: TrackWidth,
    closed: bool = True,
) -> tuple[list[Point], list[Point]]:
    """Build parallel boundaries using the declared full width of the track."""
    try:
        _, normals = calculate_track_vectors(points, closed=closed)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Failed to calculate track boundaries: {error}") from error

    point_array = np.asarray(points, dtype=np.float64)
    widths = _normalise_track_widths(width_m, len(point_array))
    has_duplicate_closing = (
        closed
        and len(point_array) >= 2
        and np.array_equal(point_array[0], point_array[-1])
    )
    working_points = point_array[:-1] if has_duplicate_closing else point_array

    scales: list[float] = []
    for index, point in enumerate(working_points):
        if not closed and (index == 0 or index == len(working_points) - 1):
            scales.append(1.0)
            continue

        previous_point = working_points[index - 1]
        previous_direction = point - previous_point
        previous_magnitude = np.linalg.norm(previous_direction)
        if previous_magnitude == 0:
            scales.append(1.0)
            continue

        previous_tangent = previous_direction / previous_magnitude
        previous_normal = np.array(
            [-previous_tangent[1], previous_tangent[0]],
            dtype=np.float64,
        )
        cosine = abs(float(np.dot(normals[index], previous_normal)))
        scales.append(1.0 / max(cosine, 0.1))

    if has_duplicate_closing:
        scales.append(scales[0])

    inner_boundary: list[Point] = []
    outer_boundary: list[Point] = []
    for normal, point, track_width, scale in zip(
        normals,
        point_array,
        widths,
        scales,
        strict=True,
    ):
        offset = np.asarray(normal, dtype=np.float64) * (track_width / 2.0) * scale
        inner_point = point - offset
        outer_point = point + offset
        inner_boundary.append((float(inner_point[0]), float(inner_point[1])))
        outer_boundary.append((float(outer_point[0]), float(outer_point[1])))

    return inner_boundary, outer_boundary


def _normalise_track_widths(
    width_m: TrackWidth,
    point_count: int,
) -> np.ndarray:
    """Return one validated full track width for every centre-line point."""
    if isinstance(width_m, Real) and not isinstance(width_m, bool):
        width = _validate_track_width(width_m)
        return np.full(point_count, width, dtype=np.float64)

    if isinstance(width_m, (str, bytes)) or not isinstance(
        width_m,
        (Sequence, np.ndarray),
    ):
        raise TypeError(
            "width_m must be a positive number or a sequence of positive numbers"
        )
    if isinstance(width_m, np.ndarray) and width_m.ndim != 1:
        raise ValueError("width_m must be a one-dimensional sequence")
    if len(width_m) != point_count:
        raise ValueError(
            f"width_m must contain one value per point; expected {point_count}, "
            f"received {len(width_m)}"
        )

    return np.asarray(
        [_validate_track_width(width) for width in width_m],
        dtype=np.float64,
    )


def _validate_track_width(width: object) -> float:
    """Validate a full track width using Objective 2.2.4."""
    if isinstance(width, bool) or not isinstance(width, Real):
        raise TypeError("Each track width must be numeric and not Boolean")

    numeric_width = float(width)
    if not isfinite(numeric_width) or numeric_width <= 0:
        raise ValueError("Each track width must be finite and greater than 0")

    return numeric_width
