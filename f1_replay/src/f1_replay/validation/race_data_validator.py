from collections import defaultdict
from collections.abc import Iterable
from itertools import pairwise
from numbers import Real

from f1_replay.models.circuit import Circuit
from f1_replay.models.replay_sample import ReplaySample
from f1_replay.validation.validation_result import ValidationIssue, ValidationResult


# 
# - __init__.py ("from f1_replay.validation.race_data_validator import validate_race_samples")


"""

Attributes:
    samples: A list of ReplaySample instances to validate.
    circuit: The circuit to validate the samples against.
    driver_count: The number of drivers in the race.
    issues: A list of ValidationIssue instances encountered during validation.

Functions:
    validate_race_samples:
        Validates the race samples against the circuit and driver count.
        Checks each replay sample for validation rule violations.
        Checks replay timestamps are in ascending order for each driver.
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
    1.2.1 Driver ID is not empty.
    1.2.2 Lap number is a whole number greater than or equal to 1.
    1.2.3 Replay timestamp is a number greater than or equal to 0.
    1.2.4 Replay timestamps are in ascending order for each driver.
    1.2.5 X-coordinate and Y-coordinate are numbers inside the circuit coordinate bounds.
    1.2.6 Speed is a number greater than or equal to 0.
    1.2.7 Race position is a whole number from 1 to the number of drivers in the race.

"""


def validate_race_samples(
    samples: Iterable[ReplaySample],
    circuit: Circuit,
    driver_count: int,
) -> ValidationResult:
    sample_list = list(samples)
    issues: list[ValidationIssue] = []
    timestamps_by_driver: dict[int | str, list[tuple[float, str]]] = defaultdict(list)

    if driver_count < 1:
        issues.append(
            _issue(
                "driver_count", driver_count, "race", "Driver count must be at least 1."
            )
        )
        return ValidationResult.invalid(issues)

    for index, sample in enumerate(sample_list, start=1):
        location = f"sample {index}"
        if sample.driver_id == "" or sample.driver_id is None:
            issues.append(
                _issue(
                    "driver_id",
                    sample.driver_id,
                    location,
                    "Driver ID must not be empty.",
                )
            )
        if not _is_whole_number(sample.lap_number) or sample.lap_number < 1:
            issues.append(
                _issue(
                    "lap_number",
                    sample.lap_number,
                    location,
                    "Lap number must be a whole number greater than or equal to 1.",
                )
            )
        if not _is_number(sample.replay_timestamp) or sample.replay_timestamp < 0:
            issues.append(
                _issue(
                    "replay_timestamp",
                    sample.replay_timestamp,
                    location,
                    "Replay timestamp must be a number greater than or equal to 0.",
                )
            )
        else:
            timestamps_by_driver[sample.driver_id].append(
                (float(sample.replay_timestamp), location)
            )
        if not _is_number(sample.x_coordinate):
            issues.append(
                _issue(
                    "x_coordinate",
                    sample.x_coordinate,
                    location,
                    "X-coordinate must be a number.",
                )
            )
        if not _is_number(sample.y_coordinate):
            issues.append(
                _issue(
                    "y_coordinate",
                    sample.y_coordinate,
                    location,
                    "Y-coordinate must be a number.",
                )
            )
        if (
            _is_number(sample.x_coordinate)
            and _is_number(sample.y_coordinate)
            and not circuit.contains_coordinate(
                float(sample.x_coordinate), float(sample.y_coordinate)
            )
        ):
            issues.append(
                _issue(
                    "coordinates",
                    (sample.x_coordinate, sample.y_coordinate),
                    location,
                    "X-coordinate and Y-coordinate must be inside the circuit coordinate bounds.",
                )
            )
        if not _is_number(sample.speed_kmh) or sample.speed_kmh < 0:
            issues.append(
                _issue(
                    "speed_kmh",
                    sample.speed_kmh,
                    location,
                    "Speed must be a number greater than or equal to 0.",
                )
            )
        if (
            not _is_whole_number(sample.race_position)
            or not 1 <= sample.race_position <= driver_count
        ):
            issues.append(
                _issue(
                    "race_position",
                    sample.race_position,
                    location,
                    f"Race position must be a whole number from 1 to {driver_count}.",
                )
            )

    for driver_id, timestamps in timestamps_by_driver.items():
        for previous, current in pairwise(timestamps):
            previous_timestamp, _ = previous
            current_timestamp, current_location = current
            if current_timestamp < previous_timestamp:
                issues.append(
                    _issue(
                        "replay_timestamp",
                        current_timestamp,
                        current_location,
                        "Replay timestamps must be in ascending order for each "
                        f"driver. Driver {driver_id} timestamp "
                        f"{current_timestamp} occurs after {previous_timestamp}.",
                    )
                )

    if issues:
        return ValidationResult.invalid(issues)
    return ValidationResult.valid()


def _is_number(value: object) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool)


def _is_whole_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _issue(
    field_name: str, invalid_value: object, location: str, message: str
) -> ValidationIssue:
    return ValidationIssue(
        field_name,
        invalid_value,
        location,
        f"{location}: {field_name}={invalid_value!r}. {message}",
    )
