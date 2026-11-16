"""Initial positions: preserve recorded grid data; label geometric fallbacks."""

from bisect import bisect_right
from dataclasses import replace
from itertools import pairwise
from math import hypot

from f1_replay.models.replay_loading import DriverReplaySample, DriverReplaySeries
from f1_replay.track.circuit_geometry import CircuitGeometry


# 
# - page_controller.py ("from f1_replay.replay.start_positions import estimate_opening_position, initialise_grid")
# - replay_session_loader.py ("from f1_replay.replay.start_positions import initialise_grid")


def _path(geometry):
    points = geometry.source_points
    distances = [0.0]
    for a, b in pairwise(points):
        distances.append(distances[-1] + hypot(b[0] - a[0], b[1] - a[1]))
    return points, distances


def point_at_distance(points, distances, distance):
    distance %= distances[-1]
    index = min(len(points) - 2, max(0, bisect_right(distances, distance) - 1))
    a, b = points[index : index + 2]
    span = distances[index + 1] - distances[index]
    fraction = (distance - distances[index]) / span if span else 0
    return (a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction)


def initialise_grid(
    drivers: tuple[DriverReplaySeries, ...],
    geometry: CircuitGeometry | None,
) -> tuple[DriverReplaySeries, ...]:
    result = []
    for driver in drivers:
        if driver.did_not_start:
            result.append(driver)
            continue
        samples = driver.samples
        if samples and samples[0].timestamp == 0:
            result.append(driver)
            continue
        if driver.pit_lane_start:
            # No pit geometry: never place a pit starter on a made-up grid slot.
            if samples and samples[0].timestamp <= 2.0:
                baseline = replace(
                    samples[0],
                    timestamp=0.0,
                    speed_kmh=None,
                    lap_number=1,
                    race_position=None,
                    position_estimated=True,
                )
                result.append(replace(driver, samples=(baseline, *samples)))
            else:
                result.append(driver)
            continue
        if geometry is not None and driver.grid_position and driver.grid_position > 0:
            points, distances = _path(geometry)
            slot = driver.grid_position - 1
            # Estimated slots relative to the reference lap's start/finish seam.
            distance = -geometry.track_width * (0.25 + slot * 0.24)
            point = point_at_distance(points, distances, distance)
            ahead = point_at_distance(points, distances, distance + 1.0)
            dx, dy = ahead[0] - point[0], ahead[1] - point[1]
            norm = hypot(dx, dy) or 1.0
            offset = geometry.track_width * (0.18 if slot % 2 else -0.18)
            x, y = point[0] - dy / norm * offset, point[1] + dx / norm * offset
        elif samples and samples[0].timestamp <= 2.0:
            x, y = samples[0].x_coordinate, samples[0].y_coordinate
        else:
            result.append(driver)
            continue
        baseline = DriverReplaySample(
            0.0,
            x,
            y,
            speed_kmh=None,
            lap_number=1,
            race_position=driver.grid_position,
            position_estimated=True,
        )
        result.append(replace(driver, samples=(baseline, *samples)))
    return tuple(result)


def estimate_opening_position(geometry, start, end, progress):
    """Bridge missing opening telemetry along the road, not across the infield."""
    if geometry is None or any(
        value is None
        for value in (
            start.x_coordinate,
            start.y_coordinate,
            end.x_coordinate,
            end.y_coordinate,
        )
    ):
        return None
    points, distances = _path(geometry)

    def nearest(sample):
        return min(
            range(len(points) - 1),
            key=lambda i: (
                (points[i][0] - sample.x_coordinate) ** 2
                + (points[i][1] - sample.y_coordinate) ** 2
            ),
        )

    a, b = nearest(start), nearest(end)
    travel = (distances[b] - distances[a]) % distances[-1]
    point = point_at_distance(points, distances, distances[a] + travel * progress)
    return tuple(
        point[i]
        + (1 - progress)
        * (getattr(start, ("x_coordinate", "y_coordinate")[i]) - points[a][i])
        + progress * (getattr(end, ("x_coordinate", "y_coordinate")[i]) - points[b][i])
        for i in (0, 1)
    )
