"""A short plain-text summary of an .f1r file."""

from __future__ import annotations

import os

from f1r.reader import DEFAULT_LIMITS, Limits, open


def _size(n: int) -> str:
    for unit in ("bytes", "KiB", "MiB"):
        if n < 1024 or unit == "MiB":
            return f"{n} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    raise AssertionError("unreachable")


def info(path: str | os.PathLike[str], *, limits: Limits = DEFAULT_LIMITS) -> str:
    """Describe a file in a few lines. Only reads the manifest, not the data."""
    with open(path, limits=limits) as file:
        manifest = file.manifest
        event = manifest["event"]
        lines = [
            f"{file.path.name}  ({_size(file.path.stat().st_size)}, {manifest['format_version']})",
            f"{event['season']} Round {event['round_number']} {event['event_name']}",
        ]
        for session in manifest["sessions"]:
            count = len(session["drivers"])
            lines.append(
                f"  {session['session_id']}  {session['scheduled_session']['session_type']}"
                f"  {count} driver{'' if count == 1 else 's'}"
                f"  {session['duration_seconds']:.1f} s"
            )
    return "\n".join(lines)
