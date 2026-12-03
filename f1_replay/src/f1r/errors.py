"""Errors raised while reading or writing f1r.v2 documents."""

from __future__ import annotations


class F1RError(Exception):
    """Base class for every f1r error."""


class _PathError(F1RError):
    def __init__(self, message: str, path: str | None = None) -> None:
        self.path = path
        super().__init__(f"{message} (at {path})" if path else message)


class UnsupportedVersionError(F1RError):
    """The file is a format version or uses a feature this reader does not support."""


class MalformedError(_PathError):
    """The container or manifest has the wrong structure."""


class InvalidValueError(_PathError):
    """A value breaks a format rule: non-finite, unordered timestamps, bad validity byte."""


class IntegrityError(F1RError):
    """A part's size or SHA-256 does not match the manifest."""


class LimitError(F1RError):
    """The file exceeds a reader limit."""
