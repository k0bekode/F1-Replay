from collections.abc import Sequence

import numpy as np


# 
# - __init__.py ("from f1_replay.track.catmull_rom import interpolate_catmull_rom")
# - track_generator.py ("from f1_replay.track.catmull_rom import interpolate_catmull_rom")


def validate_catmull_rom_inputs(
    points: Sequence[Sequence[float]],
    num_samples: int = 100,
    *,
    closed: bool = True,
) -> np.ndarray:
    """Validates and interpolates control points using the Catmull-Rom algorithm."""
    if not isinstance(num_samples, int) or isinstance(num_samples, bool):
        raise TypeError("num_samples must be an integer")

    if not isinstance(closed, bool):
        raise TypeError("closed must be a boolean")

    if closed and num_samples < 3:
        raise ValueError("num_samples must be at least 3 for closed splines")
    if not closed and num_samples < 2:
        raise ValueError("num_samples must be at least 2 to generate a path")

    if not isinstance(points, (Sequence, np.ndarray)) or isinstance(
        points, (str, bytes)
    ):
        raise TypeError("points must be a sequence")

    min_points = 3 if closed else 4
    if len(points) < min_points:
        raise ValueError(
            f"points must contain at least {min_points} pairs for "
            f"{'closed' if closed else 'open'} splines"
        )

    for point in points:
        if not isinstance(point, (Sequence, np.ndarray)) or isinstance(
            point, (str, bytes)
        ):
            raise TypeError("Each point must be a sequence")
        if len(point) != 2:
            raise ValueError("Each point must contain exactly two numeric values.")
        for coord in point:
            if isinstance(coord, (bool, str)) or coord is None:
                raise TypeError("Coordinates cannot be booleans or strings.")

    try:
        points_array = np.array(points, dtype=np.float64)
    except (ValueError, TypeError) as error:
        raise ValueError(f"Malformed coordinates: {error}")

    if not np.all(np.isfinite(points_array)):
        raise ValueError("Coordinates contain non-finite values.")

    return points_array


def interpolate_catmull_rom(
    points: Sequence[Sequence[float]],
    num_samples: int = 100,
    *,
    closed: bool = True,
) -> np.ndarray:
    """Interpolates control points using a readable loop-based Catmull-Rom algorithm."""
    points_array = validate_catmull_rom_inputs(points, num_samples, closed=closed)
    working_points = points_array.copy()

    if (
        closed
        and len(working_points) > 1
        and np.allclose(working_points[0], working_points[-1])
    ):
        working_points = working_points[:-1]
        if len(working_points) < 3:
            raise ValueError(
                "Points must contain at least 3 pairs for closed splines after removing duplicates"
            )

    num_points = len(working_points)

    if closed:
        num_segments = num_points
        extended_points = np.vstack(
            [working_points[-1], working_points, working_points[0], working_points[1]]
        )
    else:
        num_segments = num_points - 1
        p0_ghost = working_points[0] + (working_points[0] - working_points[1])
        pN_ghost = working_points[-1] + (working_points[-1] - working_points[-2])
        extended_points = np.vstack([p0_ghost, working_points, pN_ghost])

    output = np.zeros((num_samples, 2), dtype=np.float64)

    for sample_idx in range(num_samples):
        u = sample_idx / (num_samples - 1)
        global_t = u * num_segments
        segment_i = int(np.floor(global_t))

        if segment_i >= num_segments:
            segment_i = num_segments - 1

        local_t = global_t - segment_i

        if sample_idx == num_samples - 1:
            segment_i = num_segments - 1
            local_t = 1.0

        p0 = extended_points[segment_i]
        p1 = extended_points[segment_i + 1]
        p2 = extended_points[segment_i + 2]
        p3 = extended_points[segment_i + 3]

        t = local_t
        t2 = t * t
        t3 = t2 * t

        f0 = -0.5 * t3 + t2 - 0.5 * t
        f1 = 1.5 * t3 - 2.5 * t2 + 1.0
        f2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
        f3 = 0.5 * t3 - 0.5 * t2

        output[sample_idx] = f0 * p0 + f1 * p1 + f2 * p2 + f3 * p3

    return output
