"""Explicit conversion of legacy f1r.v1 files to f1r.v2."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import pytest

import f1r
from f1_replay.errors import F1RMalformedFileError
from f1_replay.export import convert_v1_to_v2, export_f1r
from f1_replay.importers import import_f1r
from tests.unit.f1r_v2_fixtures import full_weekend

V1_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "f1r" / "valid_silverstone.f1r"
LIMITATIONS = [
    "Only the first session of the weekend survives in f1r.v1.",
    ("RPM, gear, throttle, brake, DRS, events, weather, tyres, pit visits and circuit "
     "geometry are absent in f1r.v1."),
    "Zero speed/coordinates and lap or position 1 may be f1r.v1 fill values, not measurements.",
    "The f1r.v1 sector_time field is dropped.",
]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_convert_v1_fixture_to_v2(tmp_path: Path) -> None:
    before = _sha(V1_FIXTURE)
    result = convert_v1_to_v2(V1_FIXTURE, tmp_path / "converted.f1r")
    assert zipfile.is_zipfile(result)
    assert _sha(V1_FIXTURE) == before

    original, converted = import_f1r(V1_FIXTURE), import_f1r(result)
    assert converted.plan.event_name == original.plan.event_name
    for a, b in zip(original.sessions[0].drivers, converted.sessions[0].drivers, strict=True):
        assert a.driver_code == b.driver_code
        assert [s.timestamp for s in a.samples] == [s.timestamp for s in b.samples]

    with f1r.open(result) as doc:
        prov = doc.manifest["provenance"]
        assert prov["data_kind"] == "unknown"
        assert prov["limitations"] == LIMITATIONS
        assert prov["processing"][0]["activity"] == "converted from f1r.v1"
        assert prov["processing"][0]["at"].endswith("Z")
        meta = doc.session("s0").meta
        assert meta["coordinates"]["bounds"] is not None
        assert meta["circuit_metadata"]["circuit_name"]


def test_convert_drops_repeated_v1_timestamps_and_says_so(tmp_path: Path) -> None:
    import json

    payload = json.loads(V1_FIXTURE.read_text(encoding="utf-8"))
    repeat = dict(payload["samples"][0], sample_id="VER_dup", speed_kmh=55.0)
    payload["samples"].insert(1, repeat)
    v1 = tmp_path / "dup.f1r"
    v1.write_text(json.dumps(payload), encoding="utf-8")
    assert import_f1r(v1)  # v1 accepts equal timestamps

    result = convert_v1_to_v2(v1, tmp_path / "dup_v2.f1r")
    ver = import_f1r(result).sessions[0].drivers[0]
    timestamps = [s.timestamp for s in ver.samples]
    assert timestamps == sorted(set(timestamps))
    assert ver.samples[0].speed_kmh == 0.0  # the first sample at that time is kept
    with f1r.open(result) as doc:
        limitations = doc.manifest["provenance"]["limitations"]
    assert limitations[:4] == LIMITATIONS
    assert limitations[4] == ("1 f1r.v1 sample with a repeated timestamp was dropped "
                              "(the first sample at each time is kept).")


def test_convert_rejects_v2_input(tmp_path: Path) -> None:
    v2 = export_f1r(full_weekend(), tmp_path / "already.f1r")
    with pytest.raises(F1RMalformedFileError):
        convert_v1_to_v2(v2, tmp_path / "out.f1r")


def test_convert_rejects_same_path(tmp_path: Path) -> None:
    copy = tmp_path / "v1.f1r"
    copy.write_bytes(V1_FIXTURE.read_bytes())
    with pytest.raises(ValueError):
        convert_v1_to_v2(copy, copy)
    assert copy.read_bytes() == V1_FIXTURE.read_bytes()
