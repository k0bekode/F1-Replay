"""Strict loading and structural validation of manifest.json."""

from __future__ import annotations

import json
from typing import Any

import f1r
from f1r.checks import check_json_finite
from f1r.errors import MalformedError, UnsupportedVersionError
from f1r.registry import (
    DRIVER_CHANNELS,
    DRIVER_TABLES,
    GEOMETRY_ARRAYS,
    SESSION_TABLES,
    WEATHER_CHANNELS,
    ChannelSpec,
)
from f1r.schema import (
    CHUNK_KEYS,
    COLUMN_KEYS,
    CREATOR_KEYS,
    DATA_KINDS,
    DRIVER_META_KEYS,
    DRIVER_STORE_KEYS,
    EVENT_KEYS,
    GEOMETRY_META_KEYS,
    GEOMETRY_STORE_KEYS,
    PART_KEYS,
    PROVENANCE_KEYS,
    ROOT_KEYS,
    SCOPES,
    SESSION_META_KEYS,
    SESSION_STORE_KEYS,
    WEATHER_KEYS,
    require_keys,
)

KNOWN_FEATURES: frozenset[str] = frozenset()


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise MalformedError(f"duplicate key '{key}' in manifest")
        result[key] = value
    return result


def _reject_constant(name: str) -> Any:
    raise MalformedError(f"non-standard JSON constant {name} in manifest")


def load_json(raw: bytes, what: str) -> Any:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as err:
        raise MalformedError(f"{what} is not UTF-8") from err
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_reject_constant)
    except json.JSONDecodeError as err:
        raise MalformedError(f"{what} is not valid JSON: {err}") from err


def load_manifest(raw: bytes) -> dict[str, Any]:
    """Parse and structurally validate a manifest, raising before any data is read."""
    manifest = load_json(raw, "manifest.json")
    if not isinstance(manifest, dict):
        raise MalformedError("manifest must be a JSON object")
    version = manifest.get("format_version")
    if version != f1r.FORMAT_VERSION:
        raise UnsupportedVersionError(
            f"Unsupported format version {version!r}; this reader supports "
            f"{f1r.FORMAT_VERSION!r}."
        )
    features = manifest.get("required_features")
    if not isinstance(features, list) or not all(isinstance(f, str) for f in features):
        raise MalformedError("required_features must be a list of strings",
                             path="required_features")
    unknown = sorted(set(features) - KNOWN_FEATURES)
    if unknown:
        raise UnsupportedVersionError(f"File needs unsupported features: {', '.join(unknown)}")
    validate_manifest(manifest)
    return manifest


def validate_manifest(manifest: dict[str, Any]) -> None:
    """Structural rules shared by the reader (on load) and the writer (before writing)."""
    require_keys(manifest, ROOT_KEYS, "")
    _validate_root(manifest)


def _int(value: Any, path: str, minimum: int | None = None) -> int:
    if type(value) is not int or (minimum is not None and value < minimum):
        raise MalformedError("expected an integer" + (f" >= {minimum}" if minimum is not None else ""),
                             path=path)
    return value


def _str(value: Any, path: str, *, nullable: bool = False) -> None:
    if value is None and nullable:
        return
    if not isinstance(value, str):
        raise MalformedError("expected a string", path=path)


def _validate_root(m: dict[str, Any]) -> None:
    check_json_finite(m, "manifest")
    _int(m["format_revision"], "format_revision", 0)
    if m["storage_profile"] != f1r.STORAGE_PROFILE:
        raise UnsupportedVersionError(f"Unsupported storage profile {m['storage_profile']!r}.")
    _str(m["document_id"], "document_id")
    _str(m["exported_at"], "exported_at")
    require_keys(m["creator"], CREATOR_KEYS, "creator")
    event = require_keys(m["event"], EVENT_KEYS, "event")
    _int(event["season"], "event.season", 1950)
    _int(event["round_number"], "event.round_number", 1)
    _str(event["event_name"], "event.event_name")
    if m["scope"] not in SCOPES:
        raise MalformedError(f"unknown scope {m['scope']!r}", path="scope")
    prov = require_keys(m["provenance"], PROVENANCE_KEYS, "provenance")
    if prov["data_kind"] not in DATA_KINDS:
        raise MalformedError(f"unknown data_kind {prov['data_kind']!r}", path="provenance.data_kind")
    extensions = m["extensions"]
    if not isinstance(extensions, dict):
        raise MalformedError("extensions must be an object", path="extensions")
    for key in extensions:
        if ":" not in key:
            raise MalformedError("extension keys must be namespaced like 'example.org:name'",
                                 path=f"extensions.{key}")
    if not isinstance(m["parts"], list):
        raise MalformedError("parts must be a list", path="parts")
    seen: set[str] = set()
    for i, part in enumerate(m["parts"]):
        require_keys(part, PART_KEYS, f"parts[{i}]")
        _str(part["path"], f"parts[{i}].path")
        _str(part["sha256"], f"parts[{i}].sha256")
        _int(part["size"], f"parts[{i}].size", 0)
        if part["path"] in seen or part["path"] == "manifest.json":
            raise MalformedError(f"duplicate part {part['path']!r}", path=f"parts[{i}]")
        seen.add(part["path"])
    sessions = m["sessions"]
    if not isinstance(sessions, list) or not sessions:
        raise MalformedError("sessions must be a non-empty list", path="sessions")
    ids: set[Any] = set()
    for i, session in enumerate(sessions):
        _validate_session(session, f"sessions[{i}]", seen)
        if session["session_id"] in ids:
            raise MalformedError("duplicate session_id", path=f"sessions[{i}].session_id")
        ids.add(session["session_id"])


def _validate_session(s: Any, path: str, parts: set[str]) -> None:
    require_keys(s, SESSION_META_KEYS | SESSION_STORE_KEYS, path)
    _str(s["session_id"], f"{path}.session_id")
    if not isinstance(s["drivers"], list):
        raise MalformedError("drivers must be a list", path=f"{path}.drivers")
    ids: set[Any] = set()
    for j, driver in enumerate(s["drivers"]):
        dpath = f"{path}.drivers[{j}]"
        require_keys(driver, DRIVER_META_KEYS | DRIVER_STORE_KEYS, dpath)
        _str(driver["driver_id"], f"{dpath}.driver_id")
        if driver["driver_id"] in ids:
            raise MalformedError("duplicate driver_id", path=f"{dpath}.driver_id")
        ids.add(driver["driver_id"])
        count = _int(driver["sample_count"], f"{dpath}.sample_count", 0)
        _validate_columns(driver["channels"], DRIVER_CHANNELS, count, f"{dpath}.channels", parts)
        _validate_tables(driver["tables"], DRIVER_TABLES, f"{dpath}.tables", parts)
    weather = s["weather"]
    if weather is not None:
        require_keys(weather, WEATHER_KEYS, f"{path}.weather")
        count = _int(weather["sample_count"], f"{path}.weather.sample_count", 0)
        _validate_columns(weather["channels"], WEATHER_CHANNELS, count,
                          f"{path}.weather.channels", parts)
    _validate_tables(s["tables"], SESSION_TABLES, f"{path}.tables", parts)
    geometry = s["geometry"]
    if geometry is not None:
        gpath = f"{path}.geometry"
        require_keys(geometry, GEOMETRY_META_KEYS | GEOMETRY_STORE_KEYS, gpath)
        arrays = require_keys(geometry["arrays"], frozenset(GEOMETRY_ARRAYS), f"{gpath}.arrays")
        for name, member in arrays.items():
            _member(member, f"{gpath}.arrays.{name}", parts)


def _member(name: Any, path: str, parts: set[str]) -> None:
    if not isinstance(name, str) or name not in parts:
        raise MalformedError("member is not listed in parts", path=path)


def _validate_tables(tables: Any, allowed: tuple[str, ...], path: str, parts: set[str]) -> None:
    require_keys(tables, frozenset(allowed), path, frozenset())
    for name, member in tables.items():
        _member(member, f"{path}.{name}", parts)


def _validate_columns(columns: Any, registry: dict[str, ChannelSpec], count: int, path: str,
                      parts: set[str]) -> None:
    required = frozenset(n for n, spec in registry.items() if not spec.nullable)
    require_keys(columns, frozenset(registry), path, required)
    for name, column in columns.items():
        cpath = f"{path}.{name}"
        spec = registry[name]
        require_keys(column, COLUMN_KEYS, cpath)
        if column["dtype"] != spec.dtype or column["nullable"] is not spec.nullable:
            raise MalformedError(f"dtype/nullable must be {spec.dtype}/{spec.nullable}", path=cpath)
        chunks = column["chunks"]
        if not isinstance(chunks, list) or not chunks:
            raise MalformedError("chunks must be a non-empty list", path=f"{cpath}.chunks")
        expected_start = 0
        for k, chunk in enumerate(chunks):
            kpath = f"{cpath}.chunks[{k}]"
            require_keys(chunk, CHUNK_KEYS, kpath)
            start = _int(chunk["start"], f"{kpath}.start", 0)
            stop = _int(chunk["stop"], f"{kpath}.stop", 0)
            if start != expected_start or stop < start or (stop == start and count != 0):
                raise MalformedError("chunks must be contiguous and cover every sample", path=kpath)
            expected_start = stop
            _member(chunk["values"], f"{kpath}.values", parts)
            if spec.nullable:
                _member(chunk["valid"], f"{kpath}.valid", parts)
            elif chunk["valid"] is not None:
                raise MalformedError("non-nullable channel has a validity member", path=kpath)
        if expected_start != count:
            raise MalformedError(f"chunks cover {expected_start} of {count} samples", path=cpath)
