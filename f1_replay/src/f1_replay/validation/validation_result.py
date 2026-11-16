from dataclasses import dataclass


# 
# - __init__.py ("from f1_replay.validation.validation_result import ValidationIssue, ValidationResult")
# - race_data_validator.py ("from f1_replay.validation.validation_result import ValidationIssue, ValidationResult")
# - track_data_validator.py ("from f1_replay.validation.validation_result import ValidationIssue, ValidationResult")


@dataclass(frozen=True)
class ValidationIssue:
    """
    Represents a specific data validation failure.

    Attributes:
        field_name: The field that failed validation.
        invalid_value: The value that was invalid.
        location: The row or sample where the error occurred.
        message: The detailed error message.

    Objectives:
        1.4.1 The field that failed.
        1.4.2 The invalid value.
        1.4.3 The row or replay sample where the error occurred.
    """

    field_name: str
    invalid_value: object
    location: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """
    Represents the complete result of a validation check.

    Attributes:
        issues: A tuple of ValidationIssue instances encountered during validation.

    Objectives:
        1.3 The program must reject the race data if any rule in 1.2 fails.
        1.4 When race data is rejected, the program must show an error message.
        6.8 The program must use validation algorithms to check race data and track data against the rules stated in 1.2 and 2.2.
    """

    issues: tuple[ValidationIssue, ...] = ()

    @property
    def is_valid(self) -> bool:
        return len(self.issues) == 0

    @property
    def error_message(self) -> str:
        if self.is_valid:
            return ""
        return "\n".join(issue.message for issue in self.issues)

    @classmethod
    def valid(cls) -> "ValidationResult":
        return cls(())

    @classmethod
    def invalid(cls, issues: list[ValidationIssue]) -> "ValidationResult":
        return cls(tuple(issues))
