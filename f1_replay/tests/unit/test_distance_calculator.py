import pytest

from f1_replay.track import distance_calculator


def test_calculate_distance_between_points():
    """Test Euclidean distance calculation."""
    assert distance_calculator.calculate_distance_between_points(
        0, 0, 3, 4
    ) == pytest.approx(5.0)
    assert distance_calculator.calculate_distance_between_points(
        0, 0, 0, 0
    ) == pytest.approx(0.0)


@pytest.mark.parametrize("invalid_coordinate", ["1", None, object()])
def test_calculate_distance_between_points_rejects_non_numeric_coordinates(
    invalid_coordinate,
):
    """Test that point distance rejects non-numeric coordinate values."""
    with pytest.raises(TypeError):
        distance_calculator.calculate_distance_between_points(
            0, 0, invalid_coordinate, 4
        )


def test_calculate_cumulative_distances():
    """Test cumulative distance calculation."""
    points = [(0, 0), (3, 4), (0, 4)]
    expected = [0.0, 5.0, 8.0]
    actual = distance_calculator.calculate_cumulative_distances(points)

    assert actual == pytest.approx(expected)


def test_calculate_cumulative_distances_empty():
    """Test cumulative distance with empty points list."""
    assert distance_calculator.calculate_cumulative_distances([]) == pytest.approx([])


def test_calculate_cumulative_distances_single_point():
    """Test cumulative distance with single point."""
    assert distance_calculator.calculate_cumulative_distances(
        [(1, 1)]
    ) == pytest.approx([0.0])


@pytest.mark.parametrize(
    "invalid_point",
    [
        (1,),
        (1, 2, 3),
        ("a", "b"),
        (None, 1),
    ],
)
def test_calculate_cumulative_distances_invalid_shapes_and_types(invalid_point):
    """Test that invalid points raise appropriate errors."""
    valid_point = (0, 0)
    points = [valid_point, invalid_point]

    with pytest.raises((ValueError, TypeError)):
        distance_calculator.calculate_cumulative_distances(points)
