"""In-memory model of an f1r.v2 document: plain dicts for metadata, numpy for columns."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass(frozen=True, eq=False)
class Column:
    """One channel: typed values plus a 0/1 validity mask (None when not nullable)."""

    values: np.ndarray
    valid: np.ndarray | None = None


@dataclass(frozen=True, eq=False)
class F1RDriver:
    meta: dict[str, Any]
    channels: dict[str, Column]
    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


@dataclass(frozen=True, eq=False)
class F1RGeometry:
    meta: dict[str, Any]
    arrays: dict[str, np.ndarray]


@dataclass(frozen=True, eq=False)
class F1RSession:
    meta: dict[str, Any]
    drivers: list[F1RDriver]
    weather: dict[str, Column] = field(default_factory=dict)
    tables: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    geometry: F1RGeometry | None = None


@dataclass(frozen=True, eq=False)
class F1RDocument:
    header: dict[str, Any]
    sessions: list[F1RSession]
