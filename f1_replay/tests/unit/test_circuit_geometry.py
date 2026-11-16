"""Circuit-only port regressions: prototype maths, loading and live overlays."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pygame
import pytest

from f1_replay.importers.circuit_geometry import load_circuit_geometry
from f1_replay.models.replay_page import TrackMarkerFrame, TrackViewportFrame
from f1_replay.track.circuit_geometry import build_circuit_geometry
from f1_replay.ui.components.race_replay.track_viewport import TrackViewport
from f1_replay.ui.replay_theme import FontBook


def lap_points():
    angle = np.linspace(0, 2 * np.pi, 121)
    return np.column_stack((3000 * np.cos(angle), 1800 * np.sin(angle)))


@pytest.fixture
def geometry():
    return build_circuit_geometry(
        lap_points(),
        rotation_degrees=35,
        corners=(("01", 3000.0, 0.0), ("02", 0.0, 1800.0)),
    )


def test_prototype_normals_boundaries_and_cumulative_distance(geometry):
    np.testing.assert_allclose(np.linalg.norm(geometry.tangent_vectors, axis=1), 1)
    np.testing.assert_allclose(
        np.sum(geometry.tangent_vectors * geometry.normal_vectors, axis=1),
        0,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        np.linalg.norm(geometry.left_edge - geometry.right_edge, axis=1),
        340,
    )
    assert np.all(np.diff(geometry.cumulative_distances) >= 0)
    np.testing.assert_allclose(geometry.centre_line[0], geometry.centre_line[-1])
    np.testing.assert_allclose(geometry.left_edge[0], geometry.left_edge[-1])
    assert not geometry.centre_line.flags.writeable


def test_geometry_is_resampled_at_consistent_distance_intervals(geometry):
    steps = np.linalg.norm(np.diff(np.asarray(geometry.source_points), axis=0), axis=1)

    assert steps.max() / steps.min() < 1.05


@pytest.mark.parametrize(
    "points",
    [[], [(0, 0)] * 8, [(float("nan"), 0)] * 8, lap_points()[:50], lap_points()[::20]],
)
def test_rejects_missing_nonfinite_sparse_or_incomplete_geometry(points):
    with pytest.raises(ValueError):
        build_circuit_geometry(points)


@pytest.mark.parametrize("width", [0, -1, float("inf"), float("nan")])
def test_rejects_invalid_width(width):
    with pytest.raises(ValueError):
        build_circuit_geometry(lap_points(), track_width=width)


class ReferenceLap:
    def __init__(self, points, statuses=None):
        self.points = points
        self.statuses = statuses

    def get_pos_data(self):
        data = pd.DataFrame(self.points, columns=["X", "Y"])
        data["Status"] = self.statuses or ["OnTrack"] * len(data)
        return data

    def get_telemetry(self):
        raise AssertionError("Circuit loading must use direct position data")


class ReferenceLaps:
    def __init__(self, first, other=()):
        self.first, self.other = first, other

    def pick_fastest(self):
        return self.first

    def sort_values(self, _key):
        return self

    def head(self, _count):
        return self

    def iterrows(self):
        return enumerate(self.other)


def reference_session(points=None, other=()):
    return SimpleNamespace(
        laps=ReferenceLaps(
            ReferenceLap(lap_points() if points is None else points), other
        ),
        get_circuit_info=lambda: SimpleNamespace(
            rotation=35,
            corners=pd.DataFrame(
                [
                    {"Number": 1, "Letter": "", "X": 3000, "Y": 0},
                    {"Number": 2, "Letter": "A", "X": 0, "Y": 1800},
                ]
            ),
        ),
    )


def test_loader_uses_full_reference_lap_and_only_corner_annotations():
    geometry, reason = load_circuit_geometry(reference_session())
    assert geometry is not None and reason is None
    assert len(geometry.source_points) >= 121
    assert [corner.label for corner in geometry.corners] == ["01", "02A"]
    assert geometry.rotation_degrees == 35
    assert not hasattr(geometry, "sector_segments")
    assert not hasattr(geometry, "drs_segments")


def test_loader_tries_another_lap_when_fastest_is_incomplete():
    geometry, reason = load_circuit_geometry(
        reference_session(lap_points()[:50], [ReferenceLap(lap_points())]),
    )
    assert geometry is not None and reason is None


def test_loader_tries_another_lap_when_fastest_has_a_large_internal_gap():
    broken = np.vstack((lap_points()[:40], lap_points()[55:]))

    geometry, reason = load_circuit_geometry(
        reference_session(broken, [ReferenceLap(lap_points())]),
    )

    assert geometry is not None and reason is None


def test_loader_removes_explicit_off_track_position_samples():
    points = np.insert(lap_points(), 60, (50_000.0, 50_000.0), axis=0)
    statuses = ["OnTrack"] * len(points)
    statuses[60] = "OffTrack"
    session = reference_session()
    session.laps.first = ReferenceLap(points, statuses)

    geometry, reason = load_circuit_geometry(session)

    assert geometry is not None and reason is None
    assert max(abs(value) for point in geometry.source_points for value in point) < 4000


def test_annotation_failure_does_not_remove_circuit():
    session = reference_session()

    def unavailable():
        raise ConnectionError("no circuit info")

    session.get_circuit_info = unavailable
    geometry, reason = load_circuit_geometry(session)
    assert geometry is not None and reason is None
    assert geometry.corners == () and geometry.rotation_degrees == 0


def test_incomplete_laps_have_a_visible_reason():
    geometry, reason = load_circuit_geometry(reference_session(lap_points()[:50]))
    assert geometry is None
    assert "Circuit unavailable" in reason


@pytest.fixture
def viewport():
    pygame.font.init()
    yield TrackViewport(FontBook(pygame.font.get_default_font()))
    pygame.font.quit()


@pytest.mark.parametrize("size", [(866, 726), (500, 300), (320, 240)])
def test_rotation_projection_and_hit_testing_share_circuit_transform(
    viewport, geometry, size
):
    point = geometry.source_points[20]
    marker = TrackMarkerFrame("VER", *point, (30, 90, 255), True)
    frame = TrackViewportFrame(
        geometry.source_points, (marker,), circuit_geometry=geometry
    )
    rect = pygame.Rect((37, 29), size)
    transform = viewport.coordinate_transform(rect, frame)
    position = viewport.marker_positions(rect, frame)[0][1]
    rotated = geometry.centre_line[20]
    expected = (
        round(
            transform.offset_x + (rotated[0] - transform.minimum_x) * transform.scale
        ),
        round(
            transform.offset_y + (transform.maximum_y - rotated[1]) * transform.scale
        ),
    )
    assert position == expected
    assert viewport.hit_test(position, rect, frame) == "VER"
    surface = pygame.Surface((size[0] + 74, size[1] + 58))
    viewport.draw(surface, rect, frame)
    assert surface.get_at(position)[:3] == marker.colour
    viewport.toggle_corners()
    assert viewport.marker_positions(rect, frame)[0][1] == position
    assert viewport.hit_test(position, rect, frame) == "VER"
    viewport.draw(surface, rect, frame)
    assert surface.get_at(position)[:3] == marker.colour


def test_only_corner_toggle_changes_static_layer(viewport, geometry):
    rect = pygame.Rect(0, 0, 866, 726)
    hidden = viewport._track_surface(rect, geometry.source_points, geometry)
    assert viewport._track_surface(rect, geometry.source_points, geometry) is hidden
    viewport.toggle_corners()
    shown = viewport._track_surface(rect, geometry.source_points, geometry)
    assert shown is not hidden
    without_corners = replace(geometry, corners=())
    road_only = viewport._track_surface(rect, geometry.source_points, without_corners)
    assert pygame.image.tobytes(hidden, "RGB") == pygame.image.tobytes(road_only, "RGB")
    assert pygame.image.tobytes(shown, "RGB") != pygame.image.tobytes(hidden, "RGB")


def test_missing_circuit_still_draws_driver_dots(viewport):
    marker = TrackMarkerFrame("NOR", 10, 20, (255, 120, 20))
    frame = TrackViewportFrame((), (marker,), "Circuit unavailable")
    surface = pygame.Surface((500, 300))
    viewport.draw(surface, surface.get_rect(), frame)
    position = viewport.marker_positions(surface.get_rect(), frame)[0][1]
    assert surface.get_at(position)[:3] == marker.colour


def test_outlying_driver_does_not_shift_prototype_circuit(viewport, geometry):
    frame = TrackViewportFrame(geometry.source_points, (), circuit_geometry=geometry)
    outlier = replace(frame, markers=(TrackMarkerFrame("OUT", 1e6, -1e6, (255, 0, 0)),))
    rect = pygame.Rect(0, 0, 500, 300)
    assert viewport.coordinate_transform(rect, frame) == viewport.coordinate_transform(
        rect, outlier
    )


def test_batched_corner_scoring_matches_prototype_scalar_rules(geometry):
    from f1_replay.ui.components.race_replay.circuit_renderer import (
        ScreenTransform,
        _choose_corner_marker_position,
        _get_outward_normal,
        _iter_corner_marker_candidates,
        _to_screen_point,
    )

    transform = ScreenTransform(-4000, 4000, 0.1, 20, 30)
    index, radius, width = 15, 12, 34.0
    point = geometry.centre_line[index]
    occupied = [((500, 300), 12), ((510, 350), 12)]
    gap = max(8.0, width * 0.14, radius * 0.22)
    anchor = _to_screen_point(
        point
        + _get_outward_normal(geometry, index)
        * (geometry.track_width / 2 + (radius + gap) / transform.scale),
        transform,
    )
    clear, fallback = [], []
    for screen, _ in _iter_corner_marker_candidates(
        geometry, point, index, transform, radius, gap
    ):
        track_margin = float("inf")
        for i in range(max(0, index - 6), min(len(geometry.centre_line), index + 7)):
            centre = np.array(_to_screen_point(geometry.centre_line[i], transform))
            left = np.array(_to_screen_point(geometry.left_edge[i], transform))
            right = np.array(_to_screen_point(geometry.right_edge[i], transform))
            half = np.linalg.norm(left - right) / 2
            track_margin = min(
                track_margin, np.linalg.norm(np.array(screen) - centre) - half - radius
            )
        marker_margin = min(
            np.linalg.norm(np.array(screen) - other) - radius - size - gap
            for other, size in occupied
        )
        score = (
            max(0, gap - track_margin) ** 2 * 2500
            + max(0, -marker_margin) ** 2 * 2500
            + abs(track_margin - gap * 1.35) * 2
            + np.linalg.norm(np.array(screen) - anchor) * 0.4
        )
        fallback.append((score, screen))
        if track_margin >= gap and marker_margin >= 0:
            clear.append((score, screen))
    expected = min(clear or fallback, key=lambda item: item[0])[1]
    assert (
        _choose_corner_marker_position(
            geometry,
            point,
            index,
            transform,
            width,
            radius,
            occupied,
        )
        == expected
    )


def test_session_handoff_uses_prepared_geometry_without_changing_driver_samples(
    geometry,
):
    from f1_replay.models.replay_loading import (
        DriverReplaySample,
        DriverReplaySeries,
        LoadedReplaySession,
        LoadedWeekendReplay,
    )
    from f1_replay.models.replay_session import (
        ReplayScope,
        ReplaySession,
        ReplaySessionType,
        WeekendReplayPlan,
    )
    from f1_replay.replay.page_controller import ReplayPageController

    sprint = ReplaySession(ReplaySessionType.SPRINT, 1)
    race = ReplaySession(ReplaySessionType.RACE, 2)
    samples = (
        DriverReplaySample(
            0, *geometry.source_points[0], lap_number=1, race_position=1
        ),
        DriverReplaySample(
            10, *geometry.source_points[10], lap_number=1, race_position=1
        ),
    )
    driver = DriverReplaySeries("NOR", "Lando Norris", "McLaren", "FF8700", samples)
    second_geometry = build_circuit_geometry(lap_points() + 10000, rotation_degrees=90)
    sessions = (
        LoadedReplaySession(
            sprint, "Test", (driver,), 10, 1, ("position",), circuit_geometry=geometry
        ),
        LoadedReplaySession(
            race,
            "Test",
            (driver,),
            10,
            1,
            ("position",),
            circuit_geometry=second_geometry,
        ),
    )
    plan = WeekendReplayPlan(2024, 6, "Test", ReplayScope.FULL, (sprint, race))
    controller = ReplayPageController(LoadedWeekendReplay(plan, sessions))
    assert controller.frame().track.circuit_geometry is geometry
    assert controller.frame().track.track_points == geometry.source_points
    controller.set_speed(2)
    controller.play()
    controller.update(6)
    assert controller.pending_session_transition is True
    assert controller.frame().track.circuit_geometry is geometry

    controller.advance_session()

    assert controller.frame().track.circuit_geometry is second_geometry
    assert controller.frame().track.track_points == second_geometry.source_points
    assert controller.state.current_speed == 2
    assert controller.session.drivers[0].samples is samples
