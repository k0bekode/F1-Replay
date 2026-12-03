"""Regression tests for the final-review findings on f1r.v2."""

from __future__ import annotations

import hashlib
import json
import struct
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import f1r
from f1r import Column
from f1r.errors import IntegrityError, InvalidValueError, MalformedError

SPEED = "sessions/0/drivers/0/speed_kmh/000000.npy"


def _data_span(path: Path, name: str) -> tuple[int, int]:
    """Byte range of a member's compressed data inside the archive."""
    with zipfile.ZipFile(path) as zf:
        info = zf.getinfo(name)
    raw = path.read_bytes()
    name_len, extra_len = struct.unpack("<HH", raw[info.header_offset + 26: info.header_offset + 30])
    start = info.header_offset + 30 + name_len + extra_len
    return start, start + info.compress_size


def test_flipped_compressed_byte_always_raises_integrity_error(sample_document, tmp_path) -> None:
    clean = f1r.write_document(sample_document, tmp_path / "clean.f1r")
    start, stop = _data_span(clean, SPEED)
    original = clean.read_bytes()
    bad = tmp_path / "bad.f1r"
    for offset in range(start, stop):
        data = bytearray(original)
        data[offset] ^= 0xFF
        bad.write_bytes(bytes(data))
        with f1r.open(bad) as doc, pytest.raises(IntegrityError):
            doc.session("s0").driver("VER").read("speed_kmh")


def _rewrite(path: Path, members: dict[str, bytes]) -> Path:
    out = path.with_name("edited.f1r")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return out


def test_npy_header_claiming_huge_shape_rejected(sample_document, tmp_path) -> None:
    clean = f1r.write_document(sample_document, tmp_path / "clean.f1r")
    with zipfile.ZipFile(clean) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    header = "{'descr': '<f8', 'fortran_order': False, 'shape': (100000000000,), }"
    header = header.ljust(118) + "\n"
    members[SPEED] = b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header.encode() + b"\0" * 8
    manifest = json.loads(members["manifest.json"])
    for part in manifest["parts"]:
        if part["path"] == SPEED:
            part["sha256"] = hashlib.sha256(members[SPEED]).hexdigest()
            part["size"] = len(members[SPEED])
    members["manifest.json"] = json.dumps(manifest).encode()
    with f1r.open(_rewrite(clean, members)) as doc, pytest.raises(MalformedError):
        doc.session("s0").driver("VER").read("speed_kmh")


@pytest.mark.parametrize(
    "change",
    [
        lambda h: h["event"].update(round_number=0),
        lambda h: h["event"].update(season=1900),
        lambda h: h.update(scope="weekend"),
        lambda h: h.update(extensions={"nokey": 1}),
        lambda h: h["provenance"].update(data_kind="real"),
    ],
    ids=["round-0", "season-1900", "bad-scope", "bad-extension", "bad-data-kind"],
)
def test_writer_rejects_manifest_its_reader_rejects(sample_document, tmp_path, change) -> None:
    header = json.loads(json.dumps(sample_document.header))
    change(header)
    with pytest.raises(MalformedError):
        f1r.write_document(replace(sample_document, header=header), tmp_path / "x.f1r")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("name", "values", "error"),
    [
        ("brake_applied", np.array([256, 0, 0, 0, 0]), InvalidValueError),
        ("position_estimated", np.array([2, 0, 0, 0, 0]), InvalidValueError),
        ("rpm", np.array([2**63, 0, 0, 0, 0], dtype=np.uint64), InvalidValueError),
    ],
    ids=["u1-wrap", "flag-2", "i8-wrap"],
)
def test_out_of_range_integers_rejected_not_wrapped(sample_document, tmp_path, name, values, error) -> None:
    ver = sample_document.sessions[0].drivers[0]
    valid = None if name == "position_estimated" else np.ones(5, "|u1")
    channels = {**ver.channels, name: Column(values, valid)}
    sessions = list(sample_document.sessions)
    sessions[0] = replace(sessions[0], drivers=[replace(ver, channels=channels),
                                                 *sessions[0].drivers[1:]])
    with pytest.raises(error):
        f1r.write_document(replace(sample_document, sessions=sessions), tmp_path / "x.f1r")
