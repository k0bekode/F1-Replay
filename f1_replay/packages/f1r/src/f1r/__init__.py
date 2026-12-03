"""Read and write portable F1 Replay (F1R) files.

An F1R file stores prepared replay data in a versioned ZIP package. Its JSON
manifest describes the event and sessions; typed NumPy arrays store telemetry
and geometry, while JSON members store tables and other metadata. The format
preserves channel values and their validity masks, so a missing value is not
mistaken for zero.

This package provides the format-level API independently of the F1 Replay
application. It depends on NumPy and the Python standard library. Use
:func:`open` to inspect a manifest and read members on demand, or
:func:`read_document` to load and validate the complete file.

The easy way: load a file and use it like any other data library::

    >>> import f1r
    >>> replay = f1r.load("race.f1r")
    >>> replay
    <Replay 2026 R3 Australian Grand Prix: qualifying, race>
    >>> ver = replay["race"]["VER"]
    >>> ver.speed_kmh            # numpy array, missing values masked
    >>> ver.to_pandas()          # needs: pip install f1r[pandas]
    >>> f1r.save(replay, "copy.f1r")

The lower-level API below reads members on demand.

Inspecting a file and reading one channel::

    >>> import f1r
    >>> with f1r.open("race.f1r") as replay:
    ...     event_name = replay.manifest["event"]["event_name"]
    ...     session = replay.session("s0")
    ...     speed, valid = session.driver("VER").read("speed_kmh")
    ...     replay.verify()  # Check every package member.

``speed`` is a NumPy array. ``valid`` is its nullable-value mask, or ``None``
when the channel has no nullable values. The package checks each member's
size and SHA-256 digest when it is read; ``verify()`` checks all members.

Load a complete document and write a validated copy::

    >>> document = f1r.read_document("race.f1r")
    >>> f1r.write_document(document, "race-copy.f1r")

``write_document`` validates the document and replaces the destination
atomically. ``open`` and ``read_document`` support reader resource limits via
the :class:`Limits` argument. Application-level importers may additionally
read legacy ``f1r.v1`` JSON files; this standalone package reads and writes
``f1r.v2`` packages.
"""

from __future__ import annotations

__version__ = "2.1.0.dev0"

FORMAT_VERSION = "f1r.v2"
FORMAT_REVISION = 0
STORAGE_PROFILE = "zip-npy-columns-v1"

from f1r import registry
from f1r.document import (
    Column,
    F1RDocument,
    F1RDriver,
    F1RGeometry,
    F1RSession,
)
from f1r.friendly import Driver, Replay, Session, load, save
from f1r.reader import F1RFile, Limits, open, read_document
from f1r.summary import info
from f1r.writer import write_document

__all__ = [
    "FORMAT_REVISION",
    "FORMAT_VERSION",
    "STORAGE_PROFILE",
    "Column",
    "Driver",
    "F1RDocument",
    "F1RDriver",
    "F1RFile",
    "F1RGeometry",
    "F1RSession",
    "Limits",
    "Replay",
    "Session",
    "__version__",
    "info",
    "load",
    "open",
    "read_document",
    "registry",
    "save",
    "write_document",
]
