"""Value checks shared by the writer (before writing) and reader (after reading)."""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np

from f1r.document import Column
from f1r.errors import InvalidValueError, MalformedError
from f1r.registry import ChannelSpec

_KINDS = {"<f8": "fiub", "<i8": "iub", "|u1": "iub"}


def _as_dtype(values: Any, dtype: str, path: str) -> np.ndarray:
    arr = np.asarray(values)
    if arr.ndim != 1:
        raise MalformedError(f"expected a 1-D array, got shape {arr.shape}", path=path)
    if arr.size and arr.dtype.kind not in _KINDS[dtype]:
        raise MalformedError(f"dtype {arr.dtype} cannot be stored as {dtype}", path=path)
    if dtype != "<f8" and arr.dtype.kind == "f":
        raise MalformedError(f"float values cannot be stored as {dtype}", path=path)
    if dtype != "<f8" and arr.size and arr.dtype.kind in "iu":
        limits = np.iinfo(np.dtype(dtype))
        if int(arr.min()) < limits.min or int(arr.max()) > limits.max:
            raise InvalidValueError(f"integer values do not fit in {dtype}", path=path)
    return arr.astype(dtype, copy=False)


def check_column(spec: ChannelSpec, column: Column, length: int | None, path: str,
                 *, strictly_increasing: bool = True) -> Column:
    """Return the column cast to its registry dtype, with masked slots zeroed.

    Raises MalformedError for structural problems and InvalidValueError for values.
    """
    values = _as_dtype(column.values, spec.dtype, f"{path}.values")
    if length is not None and len(values) != length:
        raise MalformedError(f"expected {length} values, got {len(values)}", path=path)
    valid = None
    if spec.nullable:
        if column.valid is None:
            raise MalformedError("nullable channel needs a validity array", path=path)
        valid = _as_dtype(column.valid, "|u1", f"{path}.valid")
        if len(valid) != len(values):
            raise MalformedError("validity array length differs from values", path=path)
        if np.any(valid > 1):
            raise InvalidValueError("validity bytes must be 0 or 1", path=f"{path}.valid")
        values = np.where(valid == 1, values, 0).astype(spec.dtype, copy=False)
    elif column.valid is not None:
        raise MalformedError("non-nullable channel must not have a validity array", path=path)
    if spec.dtype == "<f8" and not np.all(np.isfinite(values)):
        raise InvalidValueError("values must be finite", path=path)
    if spec.dtype == "|u1" and np.any(values > 1):
        raise InvalidValueError("flag values must be 0 or 1", path=path)
    if spec.name == "timestamp":
        if values.size and values[0] < 0:
            raise InvalidValueError("timestamps must be >= 0", path=path)
        steps = np.diff(values)
        if strictly_increasing and np.any(steps <= 0):
            raise InvalidValueError("timestamps must be strictly increasing", path=path)
        if not strictly_increasing and np.any(steps < 0):
            raise InvalidValueError("timestamps must not decrease", path=path)
    return Column(np.ascontiguousarray(values), None if valid is None else np.ascontiguousarray(valid))


def check_float_array(values: Any, shape: tuple[int | None, ...], path: str) -> np.ndarray:
    """A finite float64 array whose shape matches ``shape`` (None = any length)."""
    arr = np.asarray(values)
    if arr.size and arr.dtype.kind not in "fiu":
        raise MalformedError(f"dtype {arr.dtype} is not numeric", path=path)
    arr = arr.astype("<f8", copy=False)
    if arr.ndim != len(shape) or any(s is not None and s != a for s, a in zip(shape, arr.shape)):
        raise MalformedError(f"expected shape {shape}, got {arr.shape}", path=path)
    if not np.all(np.isfinite(arr)):
        raise InvalidValueError("values must be finite", path=path)
    return np.ascontiguousarray(arr)


def check_json_finite(obj: Any, path: str) -> None:
    """Reject NaN/Infinity anywhere inside a JSON-able value."""
    if isinstance(obj, float) and not math.isfinite(obj):
        raise InvalidValueError("values must be finite", path=path)
    if isinstance(obj, dict):
        for key, value in obj.items():
            check_json_finite(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for index, value in enumerate(obj):
            check_json_finite(value, f"{path}[{index}]")


def dump_json(obj: Any, path: str) -> bytes:
    check_json_finite(obj, path)
    try:
        return json.dumps(obj, allow_nan=False, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as err:
        raise MalformedError(f"cannot encode as JSON: {err}", path=path) from err
