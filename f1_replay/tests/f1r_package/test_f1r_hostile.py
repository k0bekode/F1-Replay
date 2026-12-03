"""Hostile or corrupt f1r.v2 files must fail clearly before data is used."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pytest

import f1r
from f1r.errors import (
    IntegrityError,
    LimitError,
    MalformedError,
    UnsupportedVersionError,
)

SPEED = "sessions/0/drivers/0/speed_kmh/000000.npy"


def _members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def _rewrite(path: Path, members: dict[str, bytes], *, extra: list[tuple[str, bytes]] = ()) -> Path:
    out = path.with_name("tampered.f1r")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
        for name, data in extra:
            zf.writestr(name, data)
    return out


def _edit_manifest(members: dict[str, bytes], edit) -> None:
    manifest = json.loads(members["manifest.json"])
    edit(manifest)
    members["manifest.json"] = json.dumps(manifest).encode()


def _fix_hash(members: dict[str, bytes], name: str) -> None:
    def edit(m):
        for part in m["parts"]:
            if part["path"] == name:
                part["sha256"] = hashlib.sha256(members[name]).hexdigest()
                part["size"] = len(members[name])
    _edit_manifest(members, edit)


@pytest.fixture
def clean(sample_document, tmp_path) -> Path:
    return f1r.write_document(sample_document, tmp_path / "clean.f1r")


def test_tampered_member_same_size_raises_integrity_error(clean) -> None:
    members = _members(clean)
    data = bytearray(members[SPEED])
    data[-1] ^= 0xFF
    members[SPEED] = bytes(data)
    bad = _rewrite(clean, members)
    with f1r.open(bad) as doc:
        with pytest.raises(IntegrityError):
            doc.session("s0").driver("VER").read("speed_kmh")
        with pytest.raises(IntegrityError):
            doc.verify()


def test_extra_unlisted_member_rejected(clean) -> None:
    with pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, _members(clean), extra=[("notes.txt", b"hi")]))


def test_path_traversal_member_rejected(clean) -> None:
    with pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, _members(clean), extra=[("../evil.npy", b"x")]))


def test_duplicate_member_rejected(clean) -> None:
    members = _members(clean)
    with pytest.warns(UserWarning), pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, members, extra=[(SPEED, members[SPEED])]))


def test_missing_listed_member_rejected(clean) -> None:
    members = _members(clean)
    del members[SPEED]
    with pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, members))


def test_object_dtype_npy_rejected(clean) -> None:
    members = _members(clean)
    buf = io.BytesIO()
    np.lib.format.write_array(buf, np.array([{"a": 1}] * 5, dtype=object), allow_pickle=True)
    members[SPEED] = buf.getvalue()
    _fix_hash(members, SPEED)
    with f1r.open(_rewrite(clean, members)) as doc, pytest.raises(MalformedError):
        doc.session("s0").driver("VER").read("speed_kmh")


def test_wrong_dtype_npy_rejected(clean) -> None:
    members = _members(clean)
    buf = io.BytesIO()
    np.lib.format.write_array(buf, np.zeros(5, dtype="<f4"))
    members[SPEED] = buf.getvalue()
    _fix_hash(members, SPEED)
    with f1r.open(_rewrite(clean, members)) as doc, pytest.raises(MalformedError):
        doc.session("s0").driver("VER").read("speed_kmh")


@pytest.mark.parametrize(
    "edit",
    [
        lambda m: m.update(format_version="f1r.v3"),
        lambda m: m.update(format_version="f1r.v2.1"),
        lambda m: m.update(format_version="f1r.v1"),
        lambda m: m.update(required_features=["delta-coding"]),
    ],
    ids=["v3", "v2.1", "v1", "unknown-feature"],
)
def test_unknown_version_and_feature(clean, edit) -> None:
    members = _members(clean)
    _edit_manifest(members, edit)
    with pytest.raises(UnsupportedVersionError):
        f1r.open(_rewrite(clean, members))


@pytest.mark.parametrize(
    "raw",
    [b'{"format_version": "f1r.v2", "format_version": "f1r.v2"}', b'{"x": NaN}', b"\xff\xfe"],
    ids=["duplicate-key", "nan", "not-utf8"],
)
def test_bad_manifest_json_rejected(clean, raw) -> None:
    members = _members(clean)
    members["manifest.json"] = raw
    with pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, members))


def test_unknown_core_field_rejected(clean) -> None:
    members = _members(clean)
    _edit_manifest(members, lambda m: m["sessions"][0].update(surprise=1))
    with pytest.raises(MalformedError) as info:
        f1r.open(_rewrite(clean, members))
    assert info.value.path == "sessions[0].surprise"


def test_bad_extension_key_rejected(clean) -> None:
    members = _members(clean)
    _edit_manifest(members, lambda m: m.update(extensions={"nonamespace": 1}))
    with pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, members))


def test_namespaced_extension_accepted(clean) -> None:
    members = _members(clean)
    _edit_manifest(members, lambda m: m.update(extensions={"example.org:note": {"a": 1}}))
    with f1r.open(_rewrite(clean, members)) as doc:
        assert doc.manifest["extensions"] == {"example.org:note": {"a": 1}}


def test_chunk_gap_rejected(clean) -> None:
    members = _members(clean)

    def edit(m):
        m["sessions"][0]["drivers"][0]["channels"]["speed_kmh"]["chunks"][0]["stop"] = 4
    _edit_manifest(members, edit)
    with pytest.raises(MalformedError):
        f1r.open(_rewrite(clean, members))


def test_limits_enforced(clean) -> None:
    with pytest.raises(LimitError):
        f1r.open(clean, limits=f1r.Limits(max_total_uncompressed=100))
    with pytest.raises(LimitError):
        f1r.open(clean, limits=f1r.Limits(max_members=3))


def test_not_a_zip_is_malformed(tmp_path) -> None:
    junk = tmp_path / "junk.f1r"
    junk.write_bytes(b"PK\x03\x04 not really a zip")
    with pytest.raises(MalformedError):
        f1r.open(junk)
