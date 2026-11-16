import numpy as np
import pytest

from f1_replay.track import vector_math


def test_extreme_numerical_scale_precision_failure() -> None:
    """Tests astronomical coordinates alongside sub-millimetre track gaps."""
    points = [
        [10_000_000_000_000_000.0, -5_000_000_000_000_000.0],
        [10_000_000_000_000_000.000_000_1, -5_000_000_000_000_000.000_000_2],
    ]

    with pytest.raises(ValueError, match="zero-magnitude"):
        vector_math.calculate_track_vectors(points, closed=False)


def test_absolute_underflow_limit_tangent_magnitude() -> None:
    """Tests if tangent vectors collapse to zero under extreme precision loss."""
    tiny_delta = 1e-320
    points = [[0.0, 0.0], [tiny_delta, tiny_delta]]

    with pytest.raises(ValueError, match="zero-magnitude"):
        vector_math.calculate_track_vectors(points, closed=False)


def test_malicious_heterogeneous_nested_structures() -> None:
    """Test mixed point container types."""
    points = [np.array([0.0, 0.0]), [1.0, 1.0], (2.0, 2.0)]

    tangents, normals = vector_math.calculate_track_vectors(points, closed=False)
    assert len(tangents) == 3
    assert len(normals) == 3


def test_malicious_type_injection_exploits() -> None:
    """Test invalid point container shapes and types."""
    bad_inputs = [
        [[0.0, 0.0], []],  # Empty nested sequence
        [[0.0, 0.0], [1.0, 2.0, 3.0]],  # 3D Point injection
        [[0.0, 0.0], [1.0]],  # 1D Point injection
        [[0.0, 0.0], complex(1, 2)],  # Non-sequence complex type
        [[0.0, 0.0], {"x": 1.0, "y": 2.0}],  # Dictionary payload
        [["0.0", "0.0"], ["1.0", "2.0"]],
    ]

    for bad_point_set in bad_inputs:
        with pytest.raises((TypeError, ValueError)):
            vector_math.calculate_track_vectors(bad_point_set, closed=False)


def test_extreme_hairpin_turn_180_degree_reversal() -> None:
    """Verifies behavior when an open track instantly backtracks over itself.

    For 3 points: [[0,0], [5,0], [0,0]]
    Open Track Processing:
      Index 0: prev = points[0], next = points[1] -> dir = [5, 0]
      Index 1: prev = points[0], next = points[2] -> dir = [0, 0]
      Index 2: prev = points[1], next = points[2] -> dir = [-5, 0]
    """
    points = [[0.0, 0.0], [5.0, 0.0], [0.0, 0.0]]

    with pytest.raises(ValueError, match="zero-magnitude"):
        vector_math.calculate_track_vectors(points, closed=False)


def test_collinear_closed_loop_collapse() -> None:
    """A loop that collapses down into a single flat line, creating zero-magnitude
    vectors at the turning points due to np.roll mappings.
    """
    points = [[0.0, 0.0], [5.0, 0.0], [10.0, 0.0], [5.0, 0.0]]

    with pytest.raises(ValueError, match="zero-magnitude"):
        vector_math.calculate_track_vectors(points, closed=True)


def test_massive_monolithic_telemetry_stream() -> None:
    """Feeds 1,000,000 telemetry track nodes simultaneously to stress-test
    memory allocation limits and check for CPU bottlenecks.
    """
    size = 1_000_000
    t = np.linspace(0, 2 * np.pi, size)
    x = 1400 * np.cos(t)
    y = 1400 * np.sin(t)

    large_points = np.stack([x, y], axis=1).tolist()

    tangents, normals = vector_math.calculate_track_vectors(large_points, closed=True)

    assert len(tangents) == size
    assert len(normals) == size
    assert np.isclose(np.linalg.norm(tangents[500_000]), 1.0)


def test_closed_track_insufficient_points_after_deduplication() -> None:
    """Tests a loop that initially passes the length test, but drops below the
    geometric minimum (3 points) once the duplicate closing coordinate is removed.
    """
    points = [[0.0, 0.0], [5.0, 5.0], [0.0, 0.0]]

    with pytest.raises(
        ValueError, match="requires at least 3 distinctly positioned points"
    ):
        vector_math.calculate_track_vectors(points, closed=True)


def test_purity_and_mutation_isolation() -> None:
    """Tests that the function behaves as a pure mathematical operation,
    guaranteeing that input telemetry structures are completely immutable
    and isolated from side-effects.
    """
    original_list = [[10.0, 20.0], [30.0, 40.0], [50.0, 60.0]]
    copied_list = [[10.0, 20.0], [30.0, 40.0], [50.0, 60.0]]

    vector_math.calculate_track_vectors(original_list, closed=False)

    assert original_list == copied_list, "Function mutated the caller's raw Python list"

    original_array = np.array(
        [[10.0, 20.0], [30.0, 40.0], [50.0, 60.0]], dtype=np.float64
    )
    copied_array = original_array.copy()

    vector_math.calculate_track_vectors(original_array, closed=False)

    assert np.array_equal(
        original_array, copied_array
    ), "Function modified the underlying NumPy array memory view"
