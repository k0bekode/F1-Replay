import pygame
import pytest

from f1_replay.models.replay_page import (
    PitLaneDriverFrame,
    TrackMarkerFrame,
    TrackViewportFrame,
)
from f1_replay.ui.components.race_replay.driver_marker_callout import (
    DriverMarkerCallout,
)
from f1_replay.ui.components.race_replay.track_viewport import TrackViewport
from f1_replay.ui.replay_theme import FontBook


@pytest.fixture(scope="module", autouse=True)
def pygame_font_support():
    pygame.font.init()
    yield
    pygame.font.quit()


@pytest.fixture
def fonts() -> FontBook:
    return FontBook(pygame.font.get_default_font())


@pytest.fixture
def frame() -> TrackViewportFrame:
    return TrackViewportFrame(
        track_points=((0.0, 0.0), (100.0, 0.0), (100.0, 50.0), (0.0, 50.0)),
        markers=(
            TrackMarkerFrame("VER", 10.0, 10.0, (30, 90, 255), True),
            TrackMarkerFrame("NOR", 90.0, 40.0, (255, 120, 20)),
        ),
    )


def test_coordinate_transform_preserves_aspect_ratio_and_centres_track(fonts, frame):
    viewport = TrackViewport(fonts)
    transform = viewport.coordinate_transform(pygame.Rect(0, 0, 500, 300), frame)

    assert transform is not None
    top_left = transform.project((0.0, 0.0))
    bottom_right = transform.project((100.0, 50.0))
    assert abs(bottom_right[0] - top_left[0]) / abs(
        bottom_right[1] - top_left[1]
    ) == pytest.approx(2.0, abs=0.01)
    assert top_left[0] == pytest.approx(500 - bottom_right[0], abs=1)
    assert top_left[1] == pytest.approx(300 - bottom_right[1], abs=1)
    assert transform.project((0.0, 50.0))[1] < transform.project((0.0, 0.0))[1]


def test_outlying_marker_does_not_change_canonical_track_transform(fonts, frame):
    viewport = TrackViewport(fonts)
    rect = pygame.Rect(0, 0, 500, 300)
    outlier_frame = TrackViewportFrame(
        frame.track_points,
        (*frame.markers, TrackMarkerFrame("OUT", 10_000.0, -8_000.0, (255, 0, 0))),
    )

    baseline = viewport.coordinate_transform(rect, frame)
    with_outlier = viewport.coordinate_transform(rect, outlier_frame)

    assert baseline == with_outlier
    assert baseline is not None
    assert viewport.marker_positions(rect, outlier_frame)[0][1] == baseline.project(
        (frame.markers[0].x_coordinate, frame.markers[0].y_coordinate)
    )


def test_hit_test_returns_driver_code_and_empty_space_returns_none(fonts, frame):
    viewport = TrackViewport(fonts)
    rect = pygame.Rect(50, 20, 500, 300)
    positions = {
        marker.driver_code: position
        for marker, position in viewport.marker_positions(rect, frame)
    }

    assert viewport.hit_test(positions["VER"], rect, frame) == "VER"
    assert viewport.hit_test((rect.centerx, rect.centery), rect, frame) is None
    assert viewport.hit_test((0, 0), rect, frame) is None


def test_callout_flips_left_and_stays_inside_viewport(fonts):
    bounds = pygame.Rect(10, 10, 300, 180)
    callout = DriverMarkerCallout(fonts)
    layout = callout.layout((295, 100), "VER", bounds)

    assert bounds.contains(layout.label_rect)
    assert layout.label_rect.right < 295
    assert layout.leader_points[-1][0] == layout.label_rect.right


def test_callout_uses_code_only_and_draws_without_mutating_frame(fonts, frame):
    surface = pygame.Surface((500, 300), pygame.SRCALPHA)
    viewport = TrackViewport(fonts)

    viewport.draw(surface, surface.get_rect(), frame)

    assert frame.markers[0].manually_selected is True
    assert pygame.mask.from_surface(surface).count() > 0


def test_automatic_focus_never_draws_a_driver_callout(fonts):
    class CalloutSpy:
        def __init__(self):
            self.calls = []

        def draw(self, *args, **kwargs):
            self.calls.append((args, kwargs))

    automatic_frame = TrackViewportFrame(
        ((0.0, 0.0), (100.0, 0.0), (100.0, 50.0), (0.0, 50.0)),
        (TrackMarkerFrame("VER", 10.0, 10.0, (30, 90, 255), False),),
    )
    viewport = TrackViewport(fonts)
    callout = CalloutSpy()
    viewport._callout = callout

    viewport.draw(
        pygame.Surface((500, 300)), pygame.Rect(0, 0, 500, 300), automatic_frame
    )

    assert callout.calls == []


def test_manual_selection_uses_three_animated_prototype_halo_bands(fonts):
    callout = DriverMarkerCallout(fonts)

    start = callout.selected_halo_rings(0.0)
    later = callout.selected_halo_rings(0.5)

    assert len(start) == 3
    assert all(radius >= 20 for radius, _alpha, _width in start)
    assert all(radius <= 50 for radius, _alpha, _width in start)
    assert start != later


def test_optional_background_surface_is_used_and_can_be_replaced(fonts, frame):
    red_background = pygame.Surface((40, 20))
    red_background.fill((180, 10, 10))
    viewport = TrackViewport(fonts, background=red_background)
    rect = pygame.Rect(0, 0, 500, 300)

    first = viewport._track_surface(rect, frame.track_points)
    assert first.get_at((0, 0)).r > first.get_at((0, 0)).b

    blue_background = pygame.Surface((40, 20))
    blue_background.fill((10, 10, 180))
    viewport.set_background(blue_background)
    second = viewport._track_surface(rect, frame.track_points)

    assert second is not first
    assert second.get_at((0, 0)).b > second.get_at((0, 0)).r


def test_static_track_cache_reuses_surface_for_the_same_geometry_object(fonts, frame):
    viewport = TrackViewport(fonts)
    rect = pygame.Rect(0, 0, 500, 300)

    first = viewport._track_surface(rect, frame.track_points)
    second = viewport._track_surface(rect, frame.track_points)

    assert second is first


def test_track_is_full_bleed_scene_without_a_card_border(fonts, frame):
    surface = pygame.Surface((500, 300), pygame.SRCALPHA)
    viewport = TrackViewport(fonts)

    viewport.draw(surface, pygame.Rect(20, 20, 460, 260), frame)

    assert surface.get_at((20, 20)).a == 255
    assert surface.get_at((19, 19)).a == 0
    assert pygame.mask.from_surface(surface).count() > 0


def test_generated_background_does_not_draw_large_ellipses(monkeypatch):
    def unexpected(*_args, **_kwargs):
        raise AssertionError("generated background must not contain ellipse blobs")

    monkeypatch.setattr(pygame.draw, "ellipse", unexpected)

    surface = pygame.Surface((500, 300))
    TrackViewport._draw_scene_texture(surface, 1)

    assert surface.get_at((0, 0)) == surface.get_at((250, 150))


def test_corner_toggle_preserves_live_marker_positions(fonts, frame):
    viewport = TrackViewport(fonts)
    rect = pygame.Rect(0, 0, 500, 300)
    positions = viewport.marker_positions(rect, frame)

    assert viewport.show_corners is False
    assert viewport.toggle_corners() is True
    assert viewport.marker_positions(rect, frame) == positions
    assert viewport.toggle_corners() is False


def test_pit_lane_list_draws_and_remains_clickable_without_a_track_marker(fonts, frame):
    viewport = TrackViewport(fonts)
    rect = pygame.Rect(0, 0, 500, 300)
    pit_driver = PitLaneDriverFrame("NOR", (255, 120, 20), 65.0, True)
    in_pit = TrackViewportFrame(
        frame.track_points,
        (frame.markers[0],),
        pit_lane_drivers=(pit_driver,),
    )
    surface = pygame.Surface(rect.size)

    viewport.draw(surface, rect, in_pit)
    _panel, rows = viewport._pit_lane_layout(rect, in_pit.pit_lane_drivers)

    assert {marker.driver_code for marker in in_pit.markers} == {"VER"}
    assert viewport.hit_test(rows[0][1].center, rect, in_pit) == "NOR"
    assert viewport._pit_time(65.0) == "1:05"


def test_pit_lane_overflow_reports_hidden_count_in_seventh_driver_colour(fonts):
    viewport = TrackViewport(fonts)
    rect = pygame.Rect(0, 0, 500, 500)
    drivers = tuple(
        PitLaneDriverFrame(
            f"D{index}",
            (index * 10, 100, 200),
            float(index),
        )
        for index in range(1, 12)
    )

    panel, rows = viewport._pit_lane_layout(rect, drivers)

    assert len(rows) == 7
    assert viewport._pit_lane_overflow(drivers) == ("+4", drivers[6].colour)
    assert panel.height > rows[-1][1].bottom - panel.top


def test_unavailable_frame_draws_fallback_message(fonts):
    surface = pygame.Surface((320, 180), pygame.SRCALPHA)
    viewport = TrackViewport(fonts)
    unavailable = TrackViewportFrame((), (), "Telemetry is unavailable")

    viewport.draw(surface, surface.get_rect(), unavailable)

    assert pygame.mask.from_surface(surface).count() > 0
