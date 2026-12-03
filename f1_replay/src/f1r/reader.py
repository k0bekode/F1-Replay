"""Read f1r.v2 packages: manifest first, then only the members a caller asks for."""

from __future__ import annotations

import hashlib
import io
import math
import os
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from f1r.checks import check_column
from f1r.document import Column, F1RDocument, F1RDriver, F1RGeometry, F1RSession
from f1r.errors import IntegrityError, LimitError, MalformedError
from f1r.manifest import load_json, load_manifest
from f1r.registry import DRIVER_CHANNELS, GEOMETRY_ARRAYS, WEATHER_CHANNELS, ChannelSpec
from f1r.schema import (
    DRIVER_META_KEYS,
    GEOMETRY_META_KEYS,
    ROOT_KEYS,
    SESSION_META_KEYS,
)

_HEADER_KEYS = ROOT_KEYS - {"sessions", "parts"}


@dataclass(frozen=True)
class Limits:
    """Reader-owned resource limits; a file cannot raise them."""

    max_file_bytes: int = 2**31
    max_total_uncompressed: int = 2**32
    max_members: int = 200_000
    max_manifest_bytes: int = 64 * 2**20


DEFAULT_LIMITS = Limits()


def _safe_name(name: str) -> bool:
    return (
        bool(name) and not name.startswith("/") and "\\" not in name and ":" not in name
        and all(part not in ("", ".", "..") for part in name.split("/"))
    )


class F1RFile:
    """An open f1r.v2 package. Use as a context manager."""

    def __init__(self, path: str | os.PathLike[str], limits: Limits = DEFAULT_LIMITS) -> None:
        self.path = Path(path)
        self.limits = limits
        size = self.path.stat().st_size
        if size > limits.max_file_bytes:
            raise LimitError(f"file is {size} bytes; limit is {limits.max_file_bytes}")
        try:
            self._zip = zipfile.ZipFile(self.path)
        except zipfile.BadZipFile as err:
            raise MalformedError(f"not a valid ZIP package: {err}") from err
        try:
            self.manifest = self._open_manifest()
        except BaseException:
            self._zip.close()
            raise
        self._sessions = {s["session_id"]: i for i, s in enumerate(self.manifest["sessions"])}

    def _open_manifest(self) -> dict[str, Any]:
        infos = self._zip.infolist()
        if len(infos) > self.limits.max_members:
            raise LimitError(f"{len(infos)} members; limit is {self.limits.max_members}")
        names: set[str] = set()
        for info in infos:
            if not _safe_name(info.filename) or info.is_dir():
                raise MalformedError(f"unsafe member name {info.filename!r}")
            if info.filename in names:
                raise MalformedError(f"duplicate member {info.filename!r}")
            if info.flag_bits & 0x1:
                raise MalformedError(f"encrypted member {info.filename!r}")
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise MalformedError(f"unsupported compression in {info.filename!r}")
            names.add(info.filename)
        if "manifest.json" not in names:
            raise MalformedError("missing manifest.json")
        manifest = load_manifest(self._read_capped("manifest.json", self.limits.max_manifest_bytes))
        self._parts = {p["path"]: p for p in manifest["parts"]}
        extra = names - set(self._parts) - {"manifest.json"}
        if extra:
            raise MalformedError(f"member not listed in the manifest: {min(extra)!r}")
        missing = set(self._parts) - names
        if missing:
            raise MalformedError(f"listed part is missing: {min(missing)!r}")
        total = sum(p["size"] for p in manifest["parts"])
        if total > self.limits.max_total_uncompressed:
            raise LimitError(f"{total} uncompressed bytes; limit is "
                             f"{self.limits.max_total_uncompressed}")
        for info in infos:
            if info.filename != "manifest.json" and info.file_size != self._parts[info.filename]["size"]:
                raise IntegrityError(f"size of {info.filename!r} differs from the manifest")
        return manifest

    def _read_capped(self, name: str, cap: int) -> bytes:
        try:
            with self._zip.open(name) as fh:
                data = fh.read(cap + 1)
        except (zipfile.BadZipFile, zlib.error, OSError, EOFError) as err:
            if name in self._parts_or_empty():
                # A listed part that fails CRC or decompression is corrupt data.
                raise IntegrityError(f"member {name!r} is corrupt: {err}") from err
            raise MalformedError(f"cannot read member {name!r}: {err}") from err
        if len(data) > cap:
            raise LimitError(f"member {name!r} is larger than {cap} bytes")
        return data

    def _parts_or_empty(self) -> dict[str, dict[str, Any]]:
        return getattr(self, "_parts", {})

    def read_member(self, name: str) -> bytes:
        """Read one listed member, checking its size and SHA-256 before returning it."""
        part = self._parts.get(name)
        if part is None:
            raise MalformedError(f"member {name!r} is not listed in the manifest")
        data = self._read_capped(name, part["size"])
        if len(data) != part["size"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
            raise IntegrityError(f"member {name!r} does not match its SHA-256 in the manifest")
        return data

    def read_npy(self, name: str, path: str) -> np.ndarray:
        """Decode a .npy member, checking its header against its real size first."""
        data = self.read_member(name)
        buffer = io.BytesIO(data)
        try:
            version = np.lib.format.read_magic(buffer)
            if version == (1, 0):
                shape, fortran_order, dtype = np.lib.format.read_array_header_1_0(buffer)
            elif version in ((2, 0), (3, 0)):
                shape, fortran_order, dtype = np.lib.format.read_array_header_2_0(buffer)
            else:
                raise ValueError(f"unsupported .npy version {version}")
        except (ValueError, OSError, SyntaxError) as err:
            raise MalformedError(f"invalid .npy member: {err}", path=path) from err
        if dtype.hasobject or fortran_order:
            raise MalformedError("object or Fortran-ordered arrays are not allowed", path=path)
        count = math.prod(shape)
        offset = buffer.tell()
        if count * dtype.itemsize != len(data) - offset:
            raise MalformedError(
                f".npy header declares shape {shape} but the member holds "
                f"{len(data) - offset} data bytes", path=path)
        return np.frombuffer(data, dtype=dtype, count=count, offset=offset).reshape(shape).copy()

    def read_json_member(self, name: str) -> Any:
        return load_json(self.read_member(name), name)

    @property
    def session_ids(self) -> list[str]:
        return list(self._sessions)

    def session(self, session_id: str) -> SessionReader:
        if session_id not in self._sessions:
            raise KeyError(session_id)
        index = self._sessions[session_id]
        return SessionReader(self, self.manifest["sessions"][index], f"sessions[{index}]")

    def verify(self) -> None:
        """Check the SHA-256 of every part."""
        for name in self._parts:
            self.read_member(name)

    def close(self) -> None:
        self._zip.close()

    def __enter__(self) -> F1RFile:  # noqa: PYI034
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _read_column(file: F1RFile, entry: dict[str, Any], spec: ChannelSpec, count: int,
                 path: str, *, strictly_increasing: bool) -> Column:
    values_parts, valid_parts = [], []
    for k, chunk in enumerate(entry["chunks"]):
        length = chunk["stop"] - chunk["start"]
        kpath = f"{path}.chunks[{k}]"
        values = file.read_npy(chunk["values"], kpath)
        _check_npy(values, spec.dtype, (length,), kpath)
        values_parts.append(values)
        if chunk["valid"] is not None:
            valid = file.read_npy(chunk["valid"], kpath)
            _check_npy(valid, "|u1", (length,), kpath)
            valid_parts.append(valid)
    column = Column(
        np.concatenate(values_parts) if len(values_parts) > 1 else values_parts[0],
        None if not valid_parts else (
            np.concatenate(valid_parts) if len(valid_parts) > 1 else valid_parts[0]),
    )
    return check_column(spec, column, count, path, strictly_increasing=strictly_increasing)


def _check_npy(array: np.ndarray, dtype: str, shape: tuple[int | None, ...], path: str) -> None:
    if array.dtype.str != dtype and not (dtype == "|u1" and array.dtype.str == "|u1"):
        raise MalformedError(f"expected dtype {dtype}, got {array.dtype.str}", path=path)
    if array.ndim != len(shape) or any(s is not None and s != a for s, a in zip(shape, array.shape)):
        raise MalformedError(f"expected shape {shape}, got {array.shape}", path=path)


class SessionReader:
    def __init__(self, file: F1RFile, entry: dict[str, Any], path: str) -> None:
        self._file, self._entry, self._path = file, entry, path
        self._drivers = {d["driver_id"]: j for j, d in enumerate(entry["drivers"])}

    @property
    def meta(self) -> dict[str, Any]:
        return {k: self._entry[k] for k in SESSION_META_KEYS}

    @property
    def driver_ids(self) -> list[str]:
        return list(self._drivers)

    def driver(self, driver_id: str) -> DriverReader:
        if driver_id not in self._drivers:
            raise KeyError(driver_id)
        j = self._drivers[driver_id]
        return DriverReader(self._file, self._entry["drivers"][j], f"{self._path}.drivers[{j}]")

    @property
    def weather_channels(self) -> list[str]:
        weather = self._entry["weather"]
        return [] if weather is None else list(weather["channels"])

    def weather(self, channel: str) -> tuple[np.ndarray, np.ndarray | None]:
        weather = self._entry["weather"]
        if weather is None or channel not in weather["channels"]:
            raise KeyError(channel)
        column = _read_column(self._file, weather["channels"][channel], WEATHER_CHANNELS[channel],
                              weather["sample_count"], f"{self._path}.weather.channels.{channel}",
                              strictly_increasing=False)
        return column.values, column.valid

    def table(self, name: str) -> list[dict[str, Any]]:
        return _read_table(self._file, self._entry["tables"], name, f"{self._path}.tables")

    def geometry(self) -> F1RGeometry | None:
        from f1r.writer import check_geometry_arrays

        geometry = self._entry["geometry"]
        if geometry is None:
            return None
        gpath = f"{self._path}.geometry"
        arrays = {
            name: self._file.read_npy(geometry["arrays"][name], f"{gpath}.arrays.{name}")
            for name in GEOMETRY_ARRAYS
        }
        for name, arr in arrays.items():
            if arr.dtype.str != "<f8":
                raise MalformedError(f"expected dtype <f8, got {arr.dtype.str}",
                                     path=f"{gpath}.arrays.{name}")
        return F1RGeometry({k: geometry[k] for k in GEOMETRY_META_KEYS},
                           check_geometry_arrays(arrays, gpath))


def _read_table(file: F1RFile, index: dict[str, str], name: str, path: str) -> list[dict[str, Any]]:
    if name not in index:
        return []
    rows = file.read_json_member(index[name])
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise MalformedError("a table must be a list of objects", path=f"{path}.{name}")
    return rows


class DriverReader:
    def __init__(self, file: F1RFile, entry: dict[str, Any], path: str) -> None:
        self._file, self._entry, self._path = file, entry, path

    @property
    def meta(self) -> dict[str, Any]:
        return {k: self._entry[k] for k in DRIVER_META_KEYS}

    @property
    def sample_count(self) -> int:
        return self._entry["sample_count"]

    @property
    def channels(self) -> list[str]:
        return list(self._entry["channels"])

    def read(self, channel: str) -> tuple[np.ndarray, np.ndarray | None]:
        """Return (values, validity); validity is None for non-nullable channels."""
        if channel not in self._entry["channels"]:
            raise KeyError(channel)
        column = _read_column(self._file, self._entry["channels"][channel],
                              DRIVER_CHANNELS[channel], self.sample_count,
                              f"{self._path}.channels.{channel}", strictly_increasing=True)
        return column.values, column.valid

    @property
    def table_names(self) -> list[str]:
        return list(self._entry["tables"])

    def table(self, name: str) -> list[dict[str, Any]]:
        return _read_table(self._file, self._entry["tables"], name, f"{self._path}.tables")


def open(path: str | os.PathLike[str], *, limits: Limits = DEFAULT_LIMITS) -> F1RFile:
    """Open a package and validate its manifest; members are read on demand."""
    return F1RFile(path, limits)


def read_document(path: str | os.PathLike[str], *, limits: Limits = DEFAULT_LIMITS) -> F1RDocument:
    """Read and validate every part of a package."""
    with F1RFile(path, limits) as file:
        file.verify()
        sessions = []
        for sid in file.session_ids:
            s = file.session(sid)
            drivers = []
            for did in s.driver_ids:
                d = s.driver(did)
                drivers.append(F1RDriver(
                    d.meta,
                    {name: Column(*d.read(name)) for name in d.channels},
                    {name: d.table(name) for name in d.table_names},
                ))
            weather = {name: Column(*s.weather(name)) for name in s.weather_channels}
            tables = {name: s.table(name) for name in s._entry["tables"]}
            sessions.append(F1RSession(s.meta, drivers, weather, tables, s.geometry()))
        header = {k: file.manifest[k] for k in _HEADER_KEYS}
        return F1RDocument(header, sessions)
