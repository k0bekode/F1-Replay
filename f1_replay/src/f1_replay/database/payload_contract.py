"""Deterministic fingerprints without copying a complete telemetry dataset."""

from dataclasses import fields, is_dataclass
from datetime import datetime, timezone
from enum import Enum
from hashlib import sha256
from math import isfinite
import numpy as np


# 
# - replay_repository.py ("from f1_replay.database.payload_contract import CONTRACT_VERSION, fingerprint, validate_session")


CONTRACT_VERSION = 1


def fingerprint(value) -> str:
    digest = sha256()

    def visit(item):
        if item is None:
            digest.update(b"null;")
        elif isinstance(item, bool):
            digest.update(b"true;" if item else b"false;")
        elif isinstance(item, (int, float, np.integer, np.floating)):
            number = float(item)
            if not isfinite(number):
                raise ValueError("Replay numeric fields must be finite")
            digest.update((number.hex() + ";").encode())
        elif isinstance(item, Enum):
            visit(item.value)
        elif isinstance(item, datetime):
            visit(item.replace(tzinfo=timezone.utc).isoformat() if item.tzinfo is None else item.astimezone(timezone.utc).isoformat())
        elif isinstance(item, str):
            data = item.encode("utf-8")
            digest.update(str(len(data)).encode() + b":" + data)
        elif isinstance(item, np.ndarray):
            visit(item.shape)
            for entry in item.flat:
                visit(entry)
        elif is_dataclass(item):
            for field in fields(item):
                if field.name in {"storage_session_id", 
                                  "storage_fingerprint", 
                                  "overlay_revision", 
                                  "resume_position", 
                                  "resume_driver_code", 
                                  "resume_speed"}:
                    continue
                visit(field.name)
                visit(getattr(item, field.name))
        elif isinstance(item, (tuple, list)):
            digest.update(b"[")
            for entry in item:
                visit(entry)
            digest.update(b"]")
        else:
            raise TypeError(f"Unsupported replay fingerprint type: {type(item).__name__}")

    visit(value)
    return digest.hexdigest()


def validate_session(session):
    if session.duration_seconds < 0:
        raise ValueError("Replay duration cannot be negative")
    codes = set()
    for driver in session.drivers:
        if not driver.driver_code or driver.driver_code in codes:
            raise ValueError("Replay drivers require unique nonempty codes")
        codes.add(driver.driver_code)
        previous = -1.0
        for index, sample in enumerate(driver.samples):
            prefix = f"{driver.driver_code} sample {index}"
            if sample.timestamp <= previous or sample.timestamp > session.duration_seconds:
                raise ValueError(f"{prefix}: timestamp {sample.timestamp} is outside the ordered replay timeline")
            previous = sample.timestamp
            if sample.speed_kmh is not None and sample.speed_kmh < 0:
                raise ValueError(f"{prefix}: speed {sample.speed_kmh} cannot be negative")
            if sample.race_position is not None and not 1 <= sample.race_position <= len(session.drivers):
                raise ValueError(f"{prefix}: position {sample.race_position} is outside driver count")
    # Traversal also rejects NaN and infinity in channels/events/geometry.
    return fingerprint(session)
