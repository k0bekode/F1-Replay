"""Circuit-only geometry ported from prototypes/track_render_test/geometry.py.

The replay's driver samples remain in their original world coordinates. The
renderer applies the same rotation to those samples as to this reference lap.
"""

from dataclasses import dataclass
from math import cos, isfinite, radians, sin

import numpy as np


# 
# - circuit_geometry.py ("from f1_replay.track.circuit_geometry import CircuitGeometry, build_circuit_geometry")
# - circuit_renderer.py ("from f1_replay.track.circuit_geometry import CircuitGeometry as TrackGeometry")
# - replay_loading.py ("from f1_replay.track.circuit_geometry import CircuitGeometry")
# - replay_page.py ("from f1_replay.track.circuit_geometry import CircuitGeometry")
# - replay_repository.py ("from f1_replay.track.circuit_geometry import CircuitCorner, CircuitGeometry")
# - start_positions.py ("from f1_replay.track.circuit_geometry import CircuitGeometry")
# - track_viewport.py ("from f1_replay.track.circuit_geometry import CircuitGeometry")


_MAX_INTERNAL_STEP_RATIO = 6.0
_MAX_CLOSURE_STEP_RATIO = 8.0
_MIN_RESAMPLED_SEGMENTS = 120
_MAX_RESAMPLED_SEGMENTS = 2000


@dataclass(frozen=True, eq=False)
class CircuitCorner:
    label: str
    point: np.ndarray


@dataclass(frozen=True, eq=False)
class CircuitGeometry:
    source_points: tuple[tuple[float, float], ...]
    track_width: float
    rotation_degrees: float
    rotation_origin: tuple[float, float]
    centre_line: np.ndarray
    left_edge: np.ndarray
    right_edge: np.ndarray
    tangent_vectors: np.ndarray
    normal_vectors: np.ndarray
    cumulative_distances: np.ndarray
    corners: tuple[CircuitCorner, ...]

    def rotate_point(self, point: tuple[float, float]) -> tuple[float, float]:
        """Rotate a live driver around the reference lap's fixed origin."""
        angle = radians(self.rotation_degrees)
        x, y = point[0] - self.rotation_origin[0], point[1] - self.rotation_origin[1]
        return (
            x * cos(angle) - y * sin(angle) + self.rotation_origin[0],
            x * sin(angle) + y * cos(angle) + self.rotation_origin[1],
        )


def build_circuit_geometry(
    source_points,
    *,
    track_width: float = 340.0,
    rotation_degrees: float = 0.0,
    corners: tuple[tuple[str, float, float], ...] = (),
) -> CircuitGeometry:
    """Build the prototype's gradient/normal-offset model from one full lap.

    Reject partial or discontinuous laps instead of drawing a long closing
    chord across the circuit. No lap concatenation or screen-space smoothing.
    """
    points = np.asarray(source_points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 8:
        raise ValueError("Circuit geometry requires at least 8 [x, y] points.")
    if not np.isfinite(points).all():
        raise ValueError("Circuit coordinates must be finite.")
    if not isfinite(track_width) or track_width <= 0:
        raise ValueError("Circuit width must be finite and greater than zero.")
    if not isfinite(rotation_degrees):
        raise ValueError("Circuit rotation must be finite.")
    # Stationary duplicate samples otherwise yield zero-length tangents.
    points = points[np.r_[True, np.any(np.diff(points, axis=0) != 0, axis=1)]]
    if len(np.unique(points, axis=0)) < 8:
        raise ValueError("Circuit geometry requires 8 distinct points.")

    # Work with one copy of the seam while judging the original samples.
    if np.array_equal(points[0], points[-1]):
        points = points[:-1]
    steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    median_step = float(np.median(steps))
    if median_step <= 0 or float(steps.max()) > median_step * _MAX_INTERNAL_STEP_RATIO:
        raise ValueError("The reference lap has an internal position-data gap.")
    closure_step = float(np.linalg.norm(points[-1] - points[0]))
    if closure_step > median_step * _MAX_CLOSURE_STEP_RATIO:
        raise ValueError("The reference lap is incomplete.")
    points = _resample_closed_path(points, median_step)
    origin = points.mean(axis=0)
    angle = np.deg2rad(rotation_degrees)
    rotation = np.array(
        [[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]]
    )
    centre = (points - origin) @ rotation.T + origin
    # Use the prototype's vector maths, with a cyclic tangent at the seam.
    gradients = np.gradient(centre, axis=0)
    gradients[0] = gradients[-1] = (centre[1] - centre[-2]) / 2.0
    lengths = np.linalg.norm(gradients, axis=1)
    if np.any(lengths == 0):
        raise ValueError("The reference lap contains a degenerate tangent.")
    tangents = gradients / lengths[:, None]
    normals = np.column_stack((-tangents[:, 1], tangents[:, 0]))
    left = centre + normals * track_width / 2.0
    right = centre - normals * track_width / 2.0
    distances = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(centre, axis=0), axis=1))]
    rotated_corners = []
    for label, x, y in corners:
        if not label.strip() or not (isfinite(x) and isfinite(y)):
            continue
        point = (np.array([x, y]) - origin) @ rotation.T + origin
        point.setflags(write=False)
        rotated_corners.append(CircuitCorner(label, point))
    for array in (centre, left, right, tangents, normals, distances):
        array.setflags(write=False)
    return CircuitGeometry(
        tuple((float(x), float(y)) for x, y in points),
        float(track_width),
        float(rotation_degrees),
        (float(origin[0]), float(origin[1])),
        centre,
        left,
        right,
        tangents,
        normals,
        distances,
        tuple(rotated_corners),
    )


def _resample_closed_path(points: np.ndarray, target_spacing: float) -> np.ndarray:
    """Return a closed path with consistent arc-length spacing."""
    closed = np.vstack((points, points[0]))
    segment_lengths = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    total_length = float(segment_lengths.sum())
    if total_length <= 0:
        raise ValueError("Circuit geometry requires a non-zero path length.")
    segment_count = int(
        np.clip(
            round(total_length / target_spacing),
            _MIN_RESAMPLED_SEGMENTS,
            _MAX_RESAMPLED_SEGMENTS,
        )
    )
    cumulative = np.r_[0.0, np.cumsum(segment_lengths)]
    targets = np.linspace(0.0, total_length, segment_count + 1)
    return np.column_stack(
        (
            np.interp(targets, cumulative, closed[:, 0]),
            np.interp(targets, cumulative, closed[:, 1]),
        )
    )
