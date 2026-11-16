"""Wheel rig extraction for the supplied Y-up, X-axle 2026 GLBs."""
from math import isfinite
import numpy as np


def wheel_material(name):
    name = (name or "").casefold()
    return any(token in name for token in ("sidewall", "tyre", "tread", "wheel_hub", "discs"))


def wheel_rig(scene):
    """Recover four pivots/radii from tyre bounds, not body or suspension."""
    import trimesh
    tyres = []
    for node in scene.graph.nodes_geometry:
        transform, geometry = scene.graph[node]
        mesh = scene.geometry[geometry]
        name = (getattr(mesh.visual.material, "name", "") or "").casefold()
        if any(token in name for token in ("sidewall", "tyre", "tread")):
            tyres.append(trimesh.transform_points(mesh.vertices, transform))
    if not tyres:
        return []
    vertices = np.concatenate(tyres)
    middle = (vertices.min(0) + vertices.max(0)) / 2
    wheels = []
    for left in (False, True):
        for front in (False, True):
            points = vertices[((vertices[:, 0] > middle[0]) == left) & ((vertices[:, 2] > middle[2]) == front)]
            if not len(points):
                return []
            low, high = points.min(0), points.max(0)
            radius = (high[1] - low[1]) / 2
            if not 0.2 < radius < 0.5:
                return []
            wheels.append(((low + high) / 2, radius))
    return wheels


def wheel_attributes(vertices, material_name, rig, centre, extent):
    """Per-vertex pivot and physical radius; zero radius leaves body stationary."""
    result = np.zeros((len(vertices), 4), dtype="f4")
    if not rig or not wheel_material(material_name):
        return result
    pivots = np.array([pivot for pivot, _ in rig])
    nearest = np.argmin(((vertices[:, None, :] - pivots[None, :, :]) ** 2).sum(axis=2), axis=1)
    for index, (pivot, radius) in enumerate(rig):
        mask = nearest == index
        result[mask, :3] = (pivot - centre) / extent
        result[mask, 3] = radius
    return result


class WheelMotion:
    """Integrate replay time, never wall time, so pause/orbit cannot spin wheels."""
    def __init__(self):
        self.distance = 0.0
        self.previous = None

    def update(self, frame):
        key = (frame.identity.code, frame.identity.car_model, frame.season,
               frame.session.race_name, frame.session.session_type)
        speed = frame.telemetry.speed_kmh
        speed = speed / 3.6 if speed is not None and isfinite(speed) and speed > 0 else 0.0
        current = (key, frame.elapsed_seconds, speed, frame.playing)
        if self.previous is not None:
            old_key, timestamp, old_speed, was_playing = self.previous
            delta = frame.elapsed_seconds - timestamp
            if key != old_key or delta < 0 or delta > max(0.5, abs(frame.playback_speed) * 0.5):
                self.distance = 0.0
            elif frame.playing and was_playing and speed > 0 and old_speed > 0:
                self.distance += delta * (old_speed + speed) / 2
        self.previous = current
        return self.distance
