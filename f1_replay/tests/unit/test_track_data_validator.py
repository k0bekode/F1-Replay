import pytest

from f1_replay.models import Circuit, TrackControlPoint
from f1_replay.validation import validate_track_control_points


@pytest.fixture
def circuit() -> Circuit:
    return Circuit("test", "Test Circuit", "United Kingdom", 0, 100, 0, 100, 12)


def test_valid_closed_track_is_accepted(circuit: Circuit) -> None:
    result = validate_track_control_points(valid_points(), circuit)

    assert result.is_valid, result.error_message


def test_less_than_eight_control_points_is_rejected(circuit: Circuit) -> None:
    result = validate_track_control_points(valid_points()[:7], circuit)

    assert not result.is_valid
    assert "at least 8" in result.error_message


def test_invalid_coordinate_and_width_report_field_value_and_location(
    circuit: Circuit,
) -> None:
    points = valid_points()
    points[3] = TrackControlPoint("bad", "test", 4, 150, 20, 0)

    result = validate_track_control_points(points, circuit)

    assert not result.is_valid
    assert "control point 4" in result.error_message
    assert "coordinates" in result.error_message
    assert "track_width=0" in result.error_message


def test_open_circuit_is_rejected(circuit: Circuit) -> None:
    points = valid_points()
    points[-1] = TrackControlPoint("end", "test", 8, 80, 80, 12)

    result = validate_track_control_points(points, circuit)

    assert not result.is_valid
    assert "closed circuit" in result.error_message


def valid_points() -> list[TrackControlPoint]:
    coordinates = [
        (10, 10),
        (30, 10),
        (50, 15),
        (70, 30),
        (75, 55),
        (55, 75),
        (25, 70),
        (10, 10),
    ]
    return [
        TrackControlPoint(
            f"point-{index}", "test", index, x_coordinate, y_coordinate, 12
        )
        for index, (x_coordinate, y_coordinate) in enumerate(coordinates, start=1)
    ]
