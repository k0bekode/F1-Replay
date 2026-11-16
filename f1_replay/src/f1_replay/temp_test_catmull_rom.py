"""Temporary pytest suite to verify the mathematical correctness of Catmull-Rom spline interpolation.

Can be run via:
    pytest temp_test_catmull_rom.py -v
or directly:
    python temp_test_catmull_rom.py
"""

import sys
from pathlib import Path
import numpy as np
import pytest

# Ensure 'src' is in sys.path when running as a standalone script
src_dir = Path(__file__).resolve().parent.parent
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from f1_replay.track.catmull_rom import interpolate_catmull_rom


@pytest.mark.parametrize("t", [0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0])
def test_basis_functions_partition_of_unity(t: float) -> None:
    """Verifies that Catmull-Rom basis blending functions sum to 1.0 for any t in [0, 1].

    f0(t) = -0.5*t^3 +     t^2 - 0.5*t
    f1(t) =  1.5*t^3 - 2.5*t^2 + 1.0
    f2(t) = -1.5*t^3 + 2.0*t^2 + 0.5*t
    f3(t) =  0.5*t^3 - 0.5*t^2
    Sum: ( -0.5 + 1.5 - 1.5 + 0.5 )*t^3 + ( 1.0 - 2.5 + 2.0 - 0.5 )*t^2 + ( -0.5 + 0.5 )*t + 1.0 = 1.0
    """
    t2 = t * t
    t3 = t2 * t
    f0 = -0.5 * t3 + t2 - 0.5 * t
    f1 = 1.5 * t3 - 2.5 * t2 + 1.0
    f2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
    f3 = 0.5 * t3 - 0.5 * t2

    weight_sum = f0 + f1 + f2 + f3
    assert weight_sum == pytest.approx(1.0)


def test_spline_interpolates_all_control_points() -> None:
    """Verifies that the curve passes exactly through control knots at segment boundaries.

    At t = 0: f0=0, f1=1, f2=0, f3=0  => P(0) = P1
    At t = 1: f0=0, f1=0, f2=1, f3=0  => P(1) = P2
    """
    control_points = np.array(
        [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]], dtype=np.float64
    )
    # 4 segments: with 41 samples, index 0, 10, 20, 30, 40 map exactly to segment boundaries
    samples = interpolate_catmull_rom(control_points, num_samples=41, closed=True)

    assert samples[0] == pytest.approx(control_points[0])
    assert samples[10] == pytest.approx(control_points[1])
    assert samples[20] == pytest.approx(control_points[2])
    assert samples[30] == pytest.approx(control_points[3])
    assert samples[40] == pytest.approx(control_points[0])


def test_collinear_points_preserve_linear_midpoint() -> None:
    """Verifies that Catmull-Rom reproduces a straight line for uniformly spaced collinear points.

    For P = (0, 0), (10, 0), (20, 0), (30, 0), the midpoint at t=0.5 on the middle segment
    evaluates to:
        f0(0.5)*0 + f1(0.5)*10 + f2(0.5)*20 + f3(0.5)*30
        = -0.0625(0) + 0.5625(10) + 0.5625(20) - 0.0625(30) = 15.0
    """
    collinear = [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0], [30.0, 0.0]]
    # 3 segments, 7 samples -> index 3 corresponds to t=0.5 of segment 1
    samples = interpolate_catmull_rom(collinear, num_samples=7, closed=False)

    assert samples[3] == pytest.approx([15.0, 0.0])


def test_open_spline_preserves_first_and_last_endpoints() -> None:
    """Verifies that an open spline begins at P[0] and ends at P[-1]."""
    collinear = [[0.0, 0.0], [10.0, 0.0], [20.0, 0.0], [30.0, 0.0]]
    samples = interpolate_catmull_rom(collinear, num_samples=7, closed=False)

    assert samples[0] == pytest.approx(collinear[0])
    assert samples[-1] == pytest.approx(collinear[-1])


def test_closed_spline_is_exactly_closed() -> None:
    """Verifies that the first sample and the last sample match identically for a closed loop."""
    control_points = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]]
    samples = interpolate_catmull_rom(control_points, num_samples=41, closed=True)

    assert np.array_equal(samples[0], samples[-1])


if __name__ == "__main__":
    sys.exit(pytest.main(["-v", __file__]))
