from collections.abc import Iterable
from dataclasses import dataclass
from numbers import Integral

import numpy as np

from f1_replay.models import Circuit, GeneratedTrackSample, TrackControlPoint
from f1_replay.track.boundary_builder import build_track_boundaries
from f1_replay.track.catmull_rom import interpolate_catmull_rom
from f1_replay.track.distance_calculator import calculate_cumulative_distances
from f1_replay.track.vector_math import calculate_track_vectors
from f1_replay.validation import validate_track_control_points


@dataclass(frozen=True)
class PreparedTrackInput:
    """Validated, ordered arrays ready for centre-line interpolation."""

    circuit: Circuit
    control_points: tuple[TrackControlPoint, ...]
    centre_points: np.ndarray
    track_widths: np.ndarray


def prepare_track_inputs(
    circuit: Circuit,
    control_points: Iterable[TrackControlPoint],
) -> PreparedTrackInput:
    """Validate and order the source records before track generation begins."""
    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be a Circuit record")
    if isinstance(control_points, (str, bytes)) or not isinstance(
        control_points,
        Iterable,
    ):
        raise TypeError(
            "control_points must be an iterable of TrackControlPoint records"
        )

    point_list = list(control_points)
    if not all(isinstance(point, TrackControlPoint) for point in point_list):
        raise TypeError("control_points must contain only TrackControlPoint records")
    if not all(
        isinstance(point.point_order, Integral)
        and not isinstance(point.point_order, bool)
        for point in point_list
    ):
        raise TypeError("Every point_order must be a whole number and not Boolean")

    ordered_points = sorted(point_list, key=lambda point: point.point_order)
    point_orders = [point.point_order for point in ordered_points]
    if len(point_orders) != len(set(point_orders)):
        raise ValueError("Control-point order values must be unique")

    mismatched_ids = [
        point.control_point_id
        for point in ordered_points
        if point.circuit_id != circuit.circuit_id
    ]
    if mismatched_ids:
        raise ValueError(
            "Every control point must reference the supplied circuit; "
            f"mismatched control point IDs: {mismatched_ids}"
        )

    validation_result = validate_track_control_points(ordered_points, circuit)
    if not validation_result.is_valid:
        raise ValueError(validation_result.error_message)

    centre_points = np.asarray(
        [
            (float(point.x_coordinate), float(point.y_coordinate))
            for point in ordered_points
        ],
        dtype=np.float64,
    )
    track_widths = np.asarray(
        [float(point.track_width) for point in ordered_points],
        dtype=np.float64,
    )
    if not np.all(np.isfinite(centre_points)):
        raise ValueError("Every control-point coordinate must be finite")
    if not np.all(np.isfinite(track_widths)):
        raise ValueError("Every track width must be finite")

    # Validation accepts endpoints within the closure tolerance. Normalising the
    # final values converts that accepted input into an exact periodic circuit.
    centre_points[-1] = centre_points[0]
    track_widths[-1] = track_widths[0]

    centre_points.flags.writeable = False
    track_widths.flags.writeable = False

    return PreparedTrackInput(
        circuit=circuit,
        control_points=tuple(ordered_points),
        centre_points=centre_points,
        track_widths=track_widths,
    )


def generate_track(
    prepared: PreparedTrackInput,
    num_samples: int = 100,
) -> list[GeneratedTrackSample]:
    """Generate ordered centre-line, boundary, vector, and distance records."""
    if not isinstance(prepared, PreparedTrackInput):
        raise TypeError("prepared must be a PreparedTrackInput record")
    if isinstance(num_samples, bool) or not isinstance(num_samples, Integral):
        raise TypeError("num_samples must be a whole number and not Boolean")
    num_samples = int(num_samples)

    closed = len(prepared.centre_points) >= 2 and np.array_equal(
        prepared.centre_points[0], prepared.centre_points[-1]
    )

    min_samples = 3 if closed else 2
    if num_samples < min_samples:
        raise ValueError(
            f"num_samples must be at least {min_samples} to yield a valid track interpolation."
        )

    x_coords = prepared.centre_points[:, 0]
    widths = prepared.track_widths

    if len(x_coords) < 2:
        raise ValueError("prepared must contain at least two centre points")
    if prepared.centre_points.ndim != 2 or prepared.centre_points.shape[1] != 2:
        raise ValueError("prepared centre_points must have shape (point_count, 2)")
    if widths.ndim != 1 or len(widths) != len(x_coords):
        raise ValueError(
            "prepared track_widths must contain one value per centre point"
        )
    if not np.all(np.isfinite(prepared.centre_points)):
        raise ValueError("prepared centre_points must contain only finite coordinates")
    if not np.all(np.isfinite(widths)) or np.any(widths <= 0):
        raise ValueError("prepared track_widths must be finite and greater than 0")

    interp_centres = interpolate_catmull_rom(
        prepared.centre_points,
        num_samples=num_samples,
        closed=closed,
    )

    u_src = np.linspace(0.0, 1.0, len(widths))
    u_dst = np.linspace(0.0, 1.0, num_samples)
    interp_w = np.interp(u_dst, u_src, widths)

    if closed:
        interp_centres[-1] = interp_centres[0]
        interp_w[-1] = interp_w[0]

    interp_x = interp_centres[:, 0]
    interp_y = interp_centres[:, 1]

    if (
        not np.all(np.isfinite(interp_x))
        or not np.all(np.isfinite(interp_y))
        or not np.all(np.isfinite(interp_w))
        or np.any(interp_w <= 0)
    ):
        raise ValueError("Track interpolation produced invalid coordinates or widths")

    pts_list = interp_centres.tolist()

    interp_centres = np.column_stack((interp_x, interp_y))

    # Downstream core vector operations
    tangent_vectors, normal_vectors = calculate_track_vectors(pts_list, closed=closed)
    inner_bounds, outer_bounds = build_track_boundaries(
        pts_list,
        interp_w.tolist(),
        closed=closed,
    )
    cumulative_distances = calculate_cumulative_distances(pts_list)

    samples = []
    for i in range(num_samples):
        sample = GeneratedTrackSample(
            generated_sample_id=f"{prepared.circuit.circuit_id}_{i}",
            circuit_id=prepared.circuit.circuit_id,
            sample_order=i,
            centre_x=float(interp_x[i]),
            centre_y=float(interp_y[i]),
            inner_x=float(inner_bounds[i][0]),
            inner_y=float(inner_bounds[i][1]),
            outer_x=float(outer_bounds[i][0]),
            outer_y=float(outer_bounds[i][1]),
            tangent_x=float(tangent_vectors[i][0]),
            tangent_y=float(tangent_vectors[i][1]),
            normal_x=float(normal_vectors[i][0]),
            normal_y=float(normal_vectors[i][1]),
            cumulative_distance=float(cumulative_distances[i]),
        )
        samples.append(sample)

    return samples
