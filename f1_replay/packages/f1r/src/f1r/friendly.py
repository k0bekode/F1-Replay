"""The easy way to use an .f1r file: ``f1r.load(path)``.

``load`` returns a :class:`Replay`. Index it by session type, id or number
to get a :class:`Session`, and index that by driver code to get a
:class:`Driver`. Channels are attributes of a driver::

    >>> import f1r
    >>> replay = f1r.load("race.f1r")
    >>> ver = replay["race"]["VER"]
    >>> ver.speed_kmh            # numpy array; missing values are masked

A nullable channel is returned as a ``numpy.ma.MaskedArray`` with every
missing sample masked, so a gap is never mistaken for 0. A channel that is
never missing is a plain ``numpy.ndarray``.

These classes wrap the low-level :class:`~f1r.document.F1RDocument`
objects, which stay available as ``.raw``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator

import numpy as np

from f1r.document import Column, F1RDocument, F1RDriver, F1RGeometry, F1RSession
from f1r.reader import DEFAULT_LIMITS, Limits, read_document
from f1r.writer import write_document

if TYPE_CHECKING:
    import pandas


def _array(column: Column) -> np.ndarray:
    """Values with missing samples masked, or the plain array if never missing."""
    if column.valid is None:
        return column.values
    return np.ma.MaskedArray(column.values, mask=column.valid == 0)


def _pandas():
    try:
        import pandas
    except ImportError:
        raise ImportError("to_pandas() needs pandas: pip install f1r[pandas]") from None
    if pandas is None:  # blocked import (sys.modules["pandas"] = None)
        raise ImportError("to_pandas() needs pandas: pip install f1r[pandas]")
    return pandas


def _series(pandas, column: Column):
    """One pandas column: NaN for missing floats, <NA> for missing ints and flags."""
    values = column.values
    if values.dtype.kind == "f":
        out = values.astype("float64", copy=True)
        if column.valid is not None:
            out[column.valid == 0] = np.nan
        return pandas.Series(out)
    dtype = "boolean" if values.dtype.kind in "ub" and values.dtype.itemsize == 1 else "Int64"
    series = pandas.Series(values.astype(bool) if dtype == "boolean" else values, dtype=dtype)
    if column.valid is not None:
        series[column.valid == 0] = pandas.NA
    return series


class Driver:
    """One driver in one session. Channels are attributes: ``driver.speed_kmh``."""

    def __init__(self, raw: F1RDriver) -> None:
        self.raw = raw

    @property
    def code(self) -> str:
        return self.raw.meta["driver_code"]

    @property
    def name(self) -> str | None:
        return self.raw.meta.get("driver_name")

    @property
    def team(self) -> str | None:
        return self.raw.meta.get("team_name")

    @property
    def number(self) -> str | None:
        return self.raw.meta.get("driver_number")

    @property
    def did_not_start(self) -> bool:
        return bool(self.raw.meta.get("did_not_start"))

    @property
    def channels(self) -> list[str]:
        """The channels stored for this driver, e.g. ``speed_kmh`` and ``gear``."""
        return list(self.raw.channels)

    @property
    def laps(self) -> list[dict[str, Any]]:
        """Completed laps (the ``lap_completions`` table)."""
        return self.table("lap_completions")

    def table(self, name: str) -> list[dict[str, Any]]:
        """A driver table such as ``pit_visits``; empty if the file has none."""
        return self.raw.tables.get(name, [])

    def __getitem__(self, channel: str) -> np.ndarray:
        try:
            return _array(self.raw.channels[channel])
        except KeyError:
            raise KeyError(self._missing(channel)) from None

    def __getattr__(self, channel: str) -> np.ndarray:
        if channel.startswith("_") or channel == "raw":
            raise AttributeError(channel)
        try:
            return _array(self.raw.channels[channel])
        except KeyError:
            raise AttributeError(self._missing(channel)) from None

    def _missing(self, channel: str) -> str:
        return (f"{self.code} has no channel {channel!r}. "
                f"Available: {', '.join(self.channels) or 'none'}")

    def __len__(self) -> int:
        timestamp = self.raw.channels.get("timestamp")
        return 0 if timestamp is None else len(timestamp.values)

    def to_pandas(self) -> pandas.DataFrame:
        """One row per sample, one column per channel (needs ``f1r[pandas]``)."""
        pandas = _pandas()
        return pandas.DataFrame(
            {name: _series(pandas, column) for name, column in self.raw.channels.items()}
        )

    def __repr__(self) -> str:
        return f"<Driver {self.code} {self.name} ({self.team}), {len(self)} samples>"


class Session:
    """One session (qualifying, sprint or race). Index it by driver code."""

    def __init__(self, raw: F1RSession) -> None:
        self.raw = raw
        self.drivers = [Driver(d) for d in raw.drivers]

    @property
    def id(self) -> str:
        return self.raw.meta["session_id"]

    @property
    def type(self) -> str:
        """``"qualifying"``, ``"sprint"`` or ``"race"``."""
        return self.raw.meta["scheduled_session"]["session_type"]

    @property
    def event_name(self) -> str:
        return self.raw.meta["event_name"]

    @property
    def circuit(self) -> str | None:
        return self.raw.meta.get("circuit_name")

    @property
    def country(self) -> str | None:
        return self.raw.meta.get("country_name")

    @property
    def duration_seconds(self) -> float:
        return self.raw.meta["duration_seconds"]

    @property
    def lap_count(self) -> int | None:
        return self.raw.meta.get("lap_count")

    @property
    def weather(self) -> dict[str, np.ndarray]:
        """Weather channels, e.g. ``air_temperature_c``; missing values masked."""
        return {name: _array(column) for name, column in self.raw.weather.items()}

    @property
    def race_control(self) -> list[dict[str, Any]]:
        return self.raw.tables.get("race_control_events", [])

    @property
    def track_status(self) -> list[dict[str, Any]]:
        return self.raw.tables.get("track_status_events", [])

    @property
    def track(self) -> F1RGeometry | None:
        """The generated track (centre line, edges, vectors), if the file has one."""
        return self.raw.geometry

    def driver(self, code: str) -> Driver:
        """The driver with this code; case does not matter (``"ver"`` works)."""
        wanted = code.upper()
        for driver in self.drivers:
            if driver.code.upper() == wanted:
                return driver
        codes = ", ".join(d.code for d in self.drivers) or "none"
        raise KeyError(f"No driver {code!r} in {self.type}. Drivers: {codes}")

    def __getitem__(self, code: str) -> Driver:
        return self.driver(code)

    def __iter__(self) -> Iterator[Driver]:
        return iter(self.drivers)

    def __len__(self) -> int:
        return len(self.drivers)

    def to_pandas(self) -> pandas.DataFrame:
        """Every driver's samples stacked, with a ``driver`` column first."""
        pandas = _pandas()
        frames = []
        for driver in self.drivers:
            frame = driver.to_pandas()
            frame.insert(0, "driver", driver.code)
            frames.append(frame)
        frames = [f for f in frames if len(f)]
        if not frames:
            return pandas.DataFrame({"driver": pandas.Series(dtype="object")})
        return pandas.concat(frames, ignore_index=True)

    def __repr__(self) -> str:
        return f"<Session {self.type}: {self.event_name}, {len(self)} drivers>"


class Replay:
    """A whole .f1r file. Index it by session type, id or number."""

    def __init__(self, raw: F1RDocument) -> None:
        self.raw = raw
        self.sessions = [Session(s) for s in raw.sessions]

    @property
    def season(self) -> int:
        return self.raw.header["event"]["season"]

    @property
    def round(self) -> int:
        return self.raw.header["event"]["round_number"]

    @property
    def event_name(self) -> str:
        return self.raw.header["event"]["event_name"]

    @property
    def drivers(self) -> list[str]:
        """Every driver code in the file, in file order, without repeats."""
        return list(dict.fromkeys(d.code for s in self.sessions for d in s.drivers))

    def session(self, key: str | int) -> Session:
        """A session by number (``0``), id (``"s0"``) or type (``"race"``)."""
        if isinstance(key, int):
            return self.sessions[key]
        for session in self.sessions:
            if session.id == key:
                return session
        for session in self.sessions:
            if session.type.lower() == key.lower():
                return session
        choices = ", ".join(f"{s.type} ({s.id})" for s in self.sessions) or "none"
        raise KeyError(f"No session {key!r}. Sessions: {choices}")

    def __getitem__(self, key: str | int) -> Session:
        return self.session(key)

    def __iter__(self) -> Iterator[Session]:
        return iter(self.sessions)

    def __len__(self) -> int:
        return len(self.sessions)

    def __repr__(self) -> str:
        types = ", ".join(s.type for s in self.sessions)
        return f"<Replay {self.season} R{self.round} {self.event_name}: {types}>"


def load(path: str | os.PathLike[str], *, limits: Limits = DEFAULT_LIMITS) -> Replay:
    """Read and check a whole .f1r file and return it as a :class:`Replay`."""
    return Replay(read_document(path, limits=limits))


def save(replay: Replay | F1RDocument, path: str | os.PathLike[str]) -> Path:
    """Write a :class:`Replay` (or a raw document) to ``path``; returns the path."""
    document = replay.raw if isinstance(replay, Replay) else replay
    return write_document(document, path)
