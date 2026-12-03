from __future__ import annotations

import hashlib
import json
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import f1r
import f1r.writer
from f1r import Column, F1RDocument
from f1r.errors import InvalidValueError, MalformedError


def _manifest(path: Path) -> dict:
    with zipfile.ZipFile(path) as zf:
        return json.loads(zf.read("manifest.json"))


def _with_ver_channel(doc: F1RDocument, name: str, column: Column) -> F1RDocument:
    ver = doc.sessions[0].drivers[0]
    channels = {**ver.channels, name: column}
    sessions = list(doc.sessions)
    sessions[0] = replace(
        sessions[0], drivers=[replace(ver, channels=channels), *sessions[0].drivers[1:]]
    )
    return replace(doc, sessions=sessions)


def test_write_creates_zip_with_manifest_first(sample_document, tmp_path: Path) -> None:
    p = f1r.write_document(sample_document, tmp_path / "a.f1r")
    with zipfile.ZipFile(p) as zf:
        assert zf.namelist()[0] == "manifest.json"
    m = _manifest(p)
    assert m["format_version"] == "f1r.v2"
    assert m["format_revision"] == 0
    assert m["storage_profile"] == "zip-npy-columns-v1"
    assert m["required_features"] == []
    assert m["creator"]["f1r_version"] == f1r.__version__
    assert m["exported_at"].endswith("Z")
    assert m["user_state"] is None and m["extensions"] == {}
    assert len(m["sessions"]) == 2


def test_every_member_listed_in_parts_with_matching_hash(sample_document, tmp_path) -> None:
    p = f1r.write_document(sample_document, tmp_path / "a.f1r")
    m = _manifest(p)
    with zipfile.ZipFile(p) as zf:
        names = set(zf.namelist()) - {"manifest.json"}
        assert names == {part["path"] for part in m["parts"]}
        for part in m["parts"]:
            data = zf.read(part["path"])
            assert hashlib.sha256(data).hexdigest() == part["sha256"]
            assert len(data) == part["size"]
        assert all(i.compress_type == zipfile.ZIP_DEFLATED for i in zf.infolist())


def test_dns_driver_written_with_zero_samples(sample_document, tmp_path) -> None:
    m = _manifest(f1r.write_document(sample_document, tmp_path / "a.f1r"))
    dns = m["sessions"][0]["drivers"][1]
    assert dns["driver_id"] == "DNS"
    assert dns["sample_count"] == 0
    chunks = dns["channels"]["timestamp"]["chunks"]
    assert [(c["start"], c["stop"], c["valid"]) for c in chunks] == [(0, 0, None)]


def test_chunk_size_splits_columns(sample_document, tmp_path) -> None:
    m = _manifest(f1r.write_document(sample_document, tmp_path / "a.f1r", chunk_size=2))
    ver = m["sessions"][0]["drivers"][0]
    for name, column in ver["channels"].items():
        assert [(c["start"], c["stop"]) for c in column["chunks"]] == [(0, 2), (2, 4), (4, 5)], name


def test_masked_slots_written_as_zero(sample_document, tmp_path) -> None:
    speed = sample_document.sessions[0].drivers[0].channels["speed_kmh"]
    poisoned = Column(np.where(speed.valid == 1, speed.values, 999.0), speed.valid)
    doc = _with_ver_channel(sample_document, "speed_kmh", poisoned)
    p = f1r.write_document(doc, tmp_path / "a.f1r")
    member = _manifest(p)["sessions"][0]["drivers"][0]["channels"]["speed_kmh"]["chunks"][0]["values"]
    with zipfile.ZipFile(p) as zf, zf.open(member) as fh:
        written = np.lib.format.read_array(fh, allow_pickle=False)
    assert written[3] == 0.0


@pytest.mark.parametrize(
    ("name", "column", "error"),
    [
        ("speed_kmh", Column(np.array([0.0, np.nan, 1, 1, 1]), np.ones(5, "|u1")), InvalidValueError),
        ("timestamp", Column(np.array([0.0, 1.0, 1.0, 2.0, 3.0])), InvalidValueError),
        ("timestamp", Column(np.array([-1.0, 1.0, 2.0, 3.0, 4.0])), InvalidValueError),
        ("speed_kmh", Column(np.zeros(5), np.array([0, 1, 2, 1, 1], "|u1")), InvalidValueError),
        ("speed_kmh", Column(np.zeros(5)), MalformedError),
        ("speed_kmh", Column(np.zeros(4), np.ones(4, "|u1")), MalformedError),
        ("tyre_temp", Column(np.zeros(5), np.ones(5, "|u1")), MalformedError),
    ],
    ids=["nan", "repeat-ts", "negative-ts", "bad-validity", "missing-validity",
         "wrong-length", "unknown-channel"],
)
def test_rejects_bad_columns(sample_document, tmp_path, name, column, error) -> None:
    with pytest.raises(error):
        f1r.write_document(_with_ver_channel(sample_document, name, column), tmp_path / "a.f1r")
    assert list(tmp_path.iterdir()) == []


def test_failed_write_keeps_previous_file(sample_document, tmp_path, monkeypatch) -> None:
    target = tmp_path / "a.f1r"
    f1r.write_document(sample_document, target)
    before = target.read_bytes()

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(f1r.writer, "_write_members", boom)
    with pytest.raises(OSError):
        f1r.write_document(sample_document, target)
    assert target.read_bytes() == before
    assert list(tmp_path.glob("*.tmp-*")) == []


def test_non_finite_geometry_rejected(sample_document, tmp_path) -> None:
    geo = sample_document.sessions[0].geometry
    bad = replace(geo, arrays={**geo.arrays, "cumulative_distances": np.array([0.0, np.inf, 2, 3])})
    sessions = list(sample_document.sessions)
    sessions[0] = replace(sessions[0], geometry=bad)
    with pytest.raises(InvalidValueError):
        f1r.write_document(replace(sample_document, sessions=sessions), tmp_path / "a.f1r")


def test_non_finite_table_value_rejected(sample_document, tmp_path) -> None:
    sessions = list(sample_document.sessions)
    sessions[0] = replace(sessions[0], tables={"track_status_events": [
        {"timestamp": float("nan"), "status": "1", "message": ""}]})
    with pytest.raises(InvalidValueError):
        f1r.write_document(replace(sample_document, sessions=sessions), tmp_path / "a.f1r")


def test_a_read_document_can_be_written_again(tmp_path, sample_document):
    first = f1r.write_document(sample_document, tmp_path / "a.f1r")
    loaded = f1r.read_document(first)
    second = f1r.read_document(f1r.write_document(loaded, tmp_path / "b.f1r"))
    assert second.header["document_id"] == loaded.header["document_id"]
    assert second.header["event"] == sample_document.header["event"]


def test_writing_a_header_from_another_format_version_is_refused(tmp_path, sample_document):
    loaded = f1r.read_document(f1r.write_document(sample_document, tmp_path / "a.f1r"))
    header = dict(loaded.header, format_version="f1r.v3")
    with pytest.raises(f1r.errors.UnsupportedVersionError):
        f1r.write_document(f1r.F1RDocument(header, loaded.sessions), tmp_path / "b.f1r")
