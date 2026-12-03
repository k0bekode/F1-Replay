import numpy as np
import pytest

from f1_replay.track.boundary_builder import build_track_boundaries


def test_build_track_boundaries_uses_half_the_declared_width() -> None:
    points = [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0]]

    inner, outer = build_track_boundaries(points, width_m=10.0, closed=False)

    assert len(inner) == len(points)
    assert len(outer) == len(points)
    assert inner[1] == pytest.approx((10.0, -5.0))
    assert outer[1] == pytest.approx((10.0, 5.0))
    assert np.linalg.norm(np.subtract(outer[1], inner[1])) == pytest.approx(10.0)


def test_build_track_boundaries_supports_per_point_widths() -> None:
    points = [[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]]

    inner, outer = build_track_boundaries(
        points,
        width_m=[2.0, 4.0, 6.0],
        closed=False,
    )

    # pytest 9's approx does not compare nested tuples, so compare arrays.
    assert np.asarray(inner) == pytest.approx(
        np.array(
            [
                (0.0, -1.0),
                (5.0, -2.0),
                (10.0, -3.0),
            ]
        )
    )
    assert np.asarray(outer) == pytest.approx(
        np.array(
            [
                (0.0, 1.0),
                (5.0, 2.0),
                (10.0, 3.0),
            ]
        )
    )


def test_build_track_boundaries_accepts_prepared_numpy_widths() -> None:
    points = np.array([[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]])
    widths = np.array([2.0, 4.0, 6.0])

    inner, outer = build_track_boundaries(
        points,
        width_m=widths,
        closed=False,
    )

    assert inner[1] == pytest.approx((5.0, -2.0))
    assert outer[1] == pytest.approx((5.0, 2.0))


def test_build_track_boundaries_preserves_closed_loop_and_miter_width() -> None:
    points = [
        [0.0, 0.0],
        [10.0, 0.0],
        [10.0, 10.0],
        [0.0, 10.0],
        [0.0, 0.0],
    ]
    track_width = 4.0

    inner, outer = build_track_boundaries(
        points,
        width_m=track_width,
        closed=True,
    )

    assert len(inner) == len(points)
    assert len(outer) == len(points)
    assert inner[0] == pytest.approx(inner[-1])
    assert outer[0] == pytest.approx(outer[-1])
    assert inner[0] == pytest.approx((-2.0, -2.0))
    assert np.linalg.norm(np.subtract(inner[0], points[0])) == pytest.approx(
        (track_width / 2.0) * np.sqrt(2)
    )


@pytest.mark.parametrize(
    "invalid_width",
    [0, -1, "4", True, None, float("nan"), float("inf")],
)
def test_build_track_boundaries_rejects_invalid_width(invalid_width) -> None:
    points = [[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]]

    with pytest.raises((TypeError, ValueError), match="width"):
        build_track_boundaries(points, width_m=invalid_width, closed=False)


def test_build_track_boundaries_rejects_mismatched_width_count() -> None:
    points = [[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]]

    with pytest.raises(ValueError, match="one value per point"):
        build_track_boundaries(points, width_m=[2.0, 4.0], closed=False)


@pytest.mark.parametrize(
    "invalid_points",
    [
        [[0.0, 0.0]],
        [[0.0, 0.0], [1.0, 1.0]],
        [[0.0, 0.0], [1.0, "invalid"]],
    ],
)
def test_build_track_boundaries_rejects_invalid_points(invalid_points) -> None:
    with pytest.raises(ValueError, match="Failed to calculate"):
        build_track_boundaries(invalid_points, width_m=2.0, closed=True)
