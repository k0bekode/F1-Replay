"""Shared application error types and formatting."""

from f1_replay.errors.database import (
    DatabaseConfigurationError,
    DatabaseConnectionError,
    DatabaseError,
    DatabaseOperationError,
)
from f1_replay.errors.f1r_errors import (
    F1RFormatError,
    F1RIntegrityError,
    F1RInvalidExtensionError,
    F1RMalformedFileError,
    F1RValidationError,
)


__all__ = [
    "DatabaseConfigurationError",
    "DatabaseConnectionError",
    "DatabaseError",
    "DatabaseOperationError",
    "F1RFormatError",
    "F1RIntegrityError",
    "F1RInvalidExtensionError",
    "F1RMalformedFileError",
    "F1RValidationError",
]

