from collections.abc import Iterable
from numbers import Real

from f1_replay.models.circuit import Circuit
from f1_replay.models.track_control_point import TrackControlPoint
from f1_replay.validation.validation_result import ValidationIssue, ValidationResult


# 
# - __init__.py ("from f1_replay.validation.track_data_validator import validate_track_control_points")


"""

Attributes:
    control_points: An iterable of TrackControlPoint instances to validate.
    circuit: The circuit to validate the control points against.
    close_tolerance: The tolerance for checking if the circuit can be closed.
    issues: A list of ValidationIssue instances encountered during validation.

Functions:
    validate_track_control_points:
        Validates the track control points against the circuit.
        Checks each control point for validation rule violations.
        Checks if the control points can form a closed circuit.
        Returns a ValidationResult instance containing the validation result.
        Uses helper functions to perform validation checks.

    _is_number:
        Checks if a value is a number.
        Returns True if the value is a number, False otherwise.

    _is_whole_number:
        Checks if a value is a whole number.
        Returns True if the value is a whole number, False otherwise.

    _issue:
        Creates a ValidationIssue instance.
        Returns a ValidationIssue instance containing the validation result.

Objectives:
    2.2.1 There must be at least 8 control points.
    2.2.2 Every control point has a numeric X-coordinate and Y-coordinate.
    2.2.3 Every coordinate is inside the declared circuit coordinate bounds.
    2.2.4 Track width is a number greater than 0.
    2.2.5 The first and final control points can be joined to form a closed circuit.

"""


def validate_track_control_points(
    control_points: Iterable[TrackControlPoint],
    circuit: Circuit,
    close_tolerance: float = 1.0,
) -> ValidationResult:
    point_list = sorted(control_points, key=lambda point: point.point_order)
    issues: list[ValidationIssue] = []

    if len(point_list) < 8:
        issues.append(
            _issue(
                "control_points",
                len(point_list),
                "track data",
                "There must be at least 8 control points.",
            )
        )

    for index, point in enumerate(point_list, start=1):
        location = f"control point {index}"
        if not _is_number(point.x_coordinate):
            issues.append(
                _issue(
                    "x_coordinate",
                    point.x_coordinate,
                    location,
                    "X-coordinate must be numeric.",
                )
            )
        if not _is_number(point.y_coordinate):
            issues.append(
                _issue(
                    "y_coordinate",
                    point.y_coordinate,
                    location,
                    "Y-coordinate must be numeric.",
                )
            )
        if (
            _is_number(point.x_coordinate)
            and _is_number(point.y_coordinate)
            and not circuit.contains_coordinate(
                float(point.x_coordinate), float(point.y_coordinate)
            )
        ):
            issues.append(
                _issue(
                    "coordinates",
                    (point.x_coordinate, point.y_coordinate),
                    location,
                    "Coordinate must be inside the declared circuit coordinate bounds.",
                )
            )
        if not _is_number(point.track_width) or point.track_width <= 0:
            issues.append(
                _issue(
                    "track_width",
                    point.track_width,
                    location,
                    "Track width must be a number greater than 0.",
                )
            )

    if len(point_list) >= 2 and not _can_close_circuit(
        point_list[0], point_list[-1], close_tolerance
    ):
        issues.append(
            _issue(
                "closed_circuit",
                (point_list[0].control_point_id, point_list[-1].control_point_id),
                "track data",
                "The first and final control points must be within "
                f"{close_tolerance} coordinate units so they can form "
                "a closed circuit.",
            )
        )

    if issues:
        return ValidationResult.invalid(issues)
    return ValidationResult.valid()


def _can_close_circuit(
    first: TrackControlPoint, final: TrackControlPoint, close_tolerance: float
) -> bool:
    return (
        abs(first.x_coordinate - final.x_coordinate) <= close_tolerance
        and abs(first.y_coordinate - final.y_coordinate) <= close_tolerance
    )


def _is_number(value: object) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


def _issue(
    field_name: str, invalid_value: object, location: str, message: str
) -> ValidationIssue:
    return ValidationIssue(
        field_name,
        invalid_value,
        location,
        f"{location}: {field_name}={invalid_value!r}. {message}",
    )
