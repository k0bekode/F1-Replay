"""Write an F1RDocument as an f1r.v2 ZIP package."""

from __future__ import annotations

import hashlib
import io
import os
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

import f1r
from f1r.checks import check_column, check_float_array, check_json_finite, dump_json
from f1r.document import Column, F1RDocument, F1RDriver, F1RGeometry, F1RSession
from f1r.errors import MalformedError, UnsupportedVersionError
from f1r.manifest import validate_manifest
from f1r.registry import (
    DRIVER_CHANNELS,
    DRIVER_TABLES,
    GEOMETRY_ARRAYS,
    SESSION_TABLES,
    WEATHER_CHANNELS,
    ChannelSpec,
)
from f1r.schema import (
    DRIVER_META_KEYS,
    GEOMETRY_META_KEYS,
    HEADER_OPTIONAL,
    HEADER_REQUIRED,
    SESSION_META_KEYS,
    require_keys,
)

_Members = list[tuple[str, bytes]]


def write_document(document: F1RDocument, path: str | os.PathLike[str], *,
                   chunk_size: int | None = None) -> Path:
    """Validate ``document`` and write it to ``path`` atomically."""
    if chunk_size is not None and chunk_size < 1:
        raise ValueError("chunk_size must be a positive integer")
    target = Path(path)
    temp = target.with_name(f"{target.name}.tmp-{uuid.uuid4().hex[:8]}")
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            _write_members(zf, document, chunk_size)
        os.replace(temp, target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    return target


def _write_members(zf: zipfile.ZipFile, document: F1RDocument,
                   chunk_size: int | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    members: _Members = []
    manifest = _header(document.header)
    manifest["sessions"] = [
        _session(session, index, members, chunk_size)
        for index, session in enumerate(document.sessions)
    ]
    _unique([s["session_id"] for s in manifest["sessions"]], "sessions", "session_id")
    if not manifest["sessions"]:
        raise MalformedError("a document needs at least one session", path="sessions")
    parts = [
        {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        for name, data in members
    ]
    manifest["parts"] = parts
    # Never write a file this package's own reader would reject.
    validate_manifest(manifest)
    zf.writestr("manifest.json", dump_json(manifest, "manifest"))
    for name, data in members:
        zf.writestr(name, data)
    return manifest, parts


# Fields the writer always sets itself. A header from read_document carries
# them; they are accepted (and replaced) only if they match this writer.
_FORMAT_FIELDS = {
    "format_version": f1r.FORMAT_VERSION,
    "format_revision": f1r.FORMAT_REVISION,
    "storage_profile": f1r.STORAGE_PROFILE,
}


def _header(header: dict[str, Any]) -> dict[str, Any]:
    header = dict(header)
    for key, current in _FORMAT_FIELDS.items():
        if key in header and header.pop(key) != current:
            raise UnsupportedVersionError(
                f"header {key} does not match this writer ({current!r})"
            )
    require_keys(header, HEADER_REQUIRED | HEADER_OPTIONAL, "header", HEADER_REQUIRED)
    creator = {k: v for k, v in header["creator"].items() if k != "f1r_version"}
    require_keys(creator, frozenset({"application", "application_version"}), "creator")
    creator["f1r_version"] = f1r.__version__
    exported_at = header.get("exported_at") or (
        datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )
    manifest = {
        "format_version": f1r.FORMAT_VERSION,
        "format_revision": f1r.FORMAT_REVISION,
        "storage_profile": f1r.STORAGE_PROFILE,
        "required_features": list(header.get("required_features") or []),
        "document_id": header.get("document_id") or str(uuid.uuid4()),
        "creator": creator,
        "exported_at": exported_at,
        "event": header["event"],
        "scope": header["scope"],
        "provenance": header["provenance"],
        "sessions": [],
        "parts": [],
        "user_state": header.get("user_state"),
        "extensions": dict(header.get("extensions") or {}),
    }
    check_json_finite(manifest, "header")
    return manifest


def _session(session: F1RSession, index: int, members: _Members,
             chunk_size: int | None) -> dict[str, Any]:
    path = f"sessions[{index}]"
    require_keys(session.meta, SESSION_META_KEYS, path)
    base = f"sessions/{index}"
    entry: dict[str, Any] = dict(session.meta)
    entry["drivers"] = [
        _driver(driver, f"{path}.drivers[{j}]", f"{base}/drivers/{j}", members, chunk_size)
        for j, driver in enumerate(session.drivers)
    ]
    _unique([d["driver_id"] for d in entry["drivers"]], path, "driver_id")
    entry["weather"] = _weather(session.weather, f"{path}.weather", f"{base}/weather",
                                members, chunk_size)
    entry["tables"] = _tables(session.tables, SESSION_TABLES, f"{path}.tables",
                              f"{base}/tables", members)
    entry["geometry"] = (
        None if session.geometry is None
        else _geometry(session.geometry, f"{path}.geometry", f"{base}/geometry", members)
    )
    return entry


def _driver(driver: F1RDriver, path: str, base: str, members: _Members,
            chunk_size: int | None) -> dict[str, Any]:
    require_keys(driver.meta, DRIVER_META_KEYS, path)
    count = _sample_count(driver.channels, path)
    entry: dict[str, Any] = dict(driver.meta)
    entry["sample_count"] = count
    entry["channels"] = _columns(driver.channels, DRIVER_CHANNELS, count, f"{path}.channels",
                                 base, members, chunk_size, strictly_increasing=True)
    entry["tables"] = _tables(driver.tables, DRIVER_TABLES, f"{path}.tables",
                              f"{base}/tables", members)
    return entry


def _weather(weather: dict[str, Column], path: str, base: str, members: _Members,
             chunk_size: int | None) -> dict[str, Any] | None:
    if not weather:
        return None
    count = _sample_count(weather, path)
    return {
        "sample_count": count,
        "channels": _columns(weather, WEATHER_CHANNELS, count, f"{path}.channels", base,
                             members, chunk_size, strictly_increasing=False),
    }


def _sample_count(channels: dict[str, Column], path: str) -> int:
    if "timestamp" not in channels:
        raise MalformedError("missing required channel 'timestamp'", path=path)
    return len(np.asarray(channels["timestamp"].values))


def _columns(channels: dict[str, Column], registry: dict[str, ChannelSpec], count: int,
             path: str, base: str, members: _Members, chunk_size: int | None,
             *, strictly_increasing: bool) -> dict[str, Any]:
    for name in channels:
        if name not in registry:
            raise MalformedError(f"unknown channel '{name}'", path=f"{path}.{name}")
    for name, spec in registry.items():
        if not spec.nullable and name not in channels:
            raise MalformedError(f"missing required channel '{name}'", path=f"{path}.{name}")
    index: dict[str, Any] = {}
    for name, spec in registry.items():
        if name not in channels:
            continue
        column = check_column(spec, channels[name], count, f"{path}.{name}",
                              strictly_increasing=strictly_increasing)
        chunks = []
        for k, (start, stop) in enumerate(_ranges(count, chunk_size)):
            stem = f"{base}/{name}/{k:06d}"
            values_member = f"{stem}.npy"
            members.append((values_member, _npy(column.values[start:stop])))
            valid_member = None
            if column.valid is not None:
                valid_member = f"{stem}.valid.npy"
                members.append((valid_member, _npy(column.valid[start:stop])))
            chunks.append({"start": start, "stop": stop, "values": values_member,
                           "valid": valid_member})
        index[name] = {"dtype": spec.dtype, "nullable": spec.nullable, "unit": spec.unit,
                       "chunks": chunks}
    return index


def _ranges(count: int, chunk_size: int | None) -> list[tuple[int, int]]:
    if count == 0 or chunk_size is None:
        return [(0, count)]
    return [(start, min(start + chunk_size, count)) for start in range(0, count, chunk_size)]


def _tables(tables: dict[str, list[dict[str, Any]]], allowed: tuple[str, ...], path: str,
            base: str, members: _Members) -> dict[str, str]:
    index: dict[str, str] = {}
    for name, rows in tables.items():
        if name not in allowed:
            raise MalformedError(f"unknown table '{name}'", path=f"{path}.{name}")
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise MalformedError("a table must be a list of objects", path=f"{path}.{name}")
        member = f"{base}/{name}.json"
        members.append((member, dump_json(rows, f"{path}.{name}")))
        index[name] = member
    return index


def _geometry(geometry: F1RGeometry, path: str, base: str, members: _Members) -> dict[str, Any]:
    require_keys(geometry.meta, GEOMETRY_META_KEYS, path)
    check_json_finite(geometry.meta, path)
    arrays = geometry.arrays
    for name in arrays:
        if name not in GEOMETRY_ARRAYS:
            raise MalformedError(f"unknown geometry array '{name}'", path=f"{path}.{name}")
    for name in GEOMETRY_ARRAYS:
        if name not in arrays:
            raise MalformedError(f"missing geometry array '{name}'", path=f"{path}.{name}")
    checked = check_geometry_arrays(arrays, path)
    entry: dict[str, Any] = dict(geometry.meta)
    entry["arrays"] = {}
    for name in GEOMETRY_ARRAYS:
        member = f"{base}/{name}.npy"
        members.append((member, _npy(checked[name])))
        entry["arrays"][name] = member
    return entry


def check_geometry_arrays(arrays: dict[str, Any], path: str) -> dict[str, np.ndarray]:
    """Shape rules: source_points (N,2); generated arrays (M,2); distances (M,)."""
    out = {"source_points": check_float_array(arrays["source_points"], (None, 2),
                                              f"{path}.source_points")}
    m = np.asarray(arrays["centre_line"]).shape[0] if np.ndim(arrays["centre_line"]) else 0
    for name in ("centre_line", "left_edge", "right_edge", "tangent_vectors", "normal_vectors"):
        out[name] = check_float_array(arrays[name], (m, 2), f"{path}.{name}")
    out["cumulative_distances"] = check_float_array(arrays["cumulative_distances"], (m,),
                                                    f"{path}.cumulative_distances")
    return out


def _npy(array: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    np.lib.format.write_array(buffer, np.ascontiguousarray(array), allow_pickle=False)
    return buffer.getvalue()


def _unique(values: list[Any], path: str, field: str) -> None:
    seen: set[Any] = set()
    for value in values:
        if value in seen:
            raise MalformedError(f"duplicate {field} '{value}'", path=path)
        seen.add(value)
