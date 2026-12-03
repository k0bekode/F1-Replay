"""Errors raised during .f1r custom format import, export, and validation."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from f1_replay.validation.validation_result import ValidationResult


class F1RFormatError(Exception):
    """Base error for .f1r custom format processing."""


class F1RInvalidExtensionError(F1RFormatError):
    """Raised when an imported file does not have the .f1r extension."""


class F1RMalformedFileError(F1RFormatError):
    """Raised when a .f1r file contains invalid syntax, missing sections, or bad structure."""


class F1RIntegrityError(F1RMalformedFileError):
    """Raised when a part of an f1r.v2 package does not match its SHA-256 or size."""


class F1RValidationError(F1RFormatError):
    """Raised when .f1r telemetry or circuit data fails validation rules."""

    def __init__(self, message: str, validation_result: ValidationResult | None = None) -> None:
        super().__init__(message)
        self.validation_result = validation_result
