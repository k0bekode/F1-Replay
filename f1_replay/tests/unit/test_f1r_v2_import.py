"""Import of f1r.v2 packages back into LoadedWeekendReplay, with v1 still supported."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest

from f1_replay.errors import F1RMalformedFileError, F1RValidationError
from f1_replay.errors.f1r_errors import F1RIntegrityError
from f1_replay.export import export_f1r
from f1_replay.importers import import_f1r
from f1_replay.models import Circuit
from tests.unit.f1r_v2_fixtures import full_weekend

V1_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "f1r" / "valid_silverstone.f1r"
CIRCUIT = Circuit("silverstone", "Silverstone", "United Kingdom", -100.0, 200.0, -100.0, 200.0, 12.0)
TS = "sessions/1/drivers/0/timestamp/000000.npy"
EXCLUDED = {"storage_session_id", "storage_fingerprint", "overlay_revision", "resume_position",
            "resume_driver_code", "resume_speed"}


def _assert_same(a, b, path="") -> None:
    """Field-by-field equality, with numpy arrays compared by value."""
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        assert np.array_equal(np.asarray(a), np.asarray(b)), path
    elif hasattr(a, "__dataclass_fields__"):
        assert type(a) is type(b), path
        for f in fields(a):
            _assert_same(getattr(a, f.name), getattr(b, f.name), f"{path}.{f.name}")
    elif isinstance(a, (tuple, list)):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            _assert_same(x, y, f"{path}[{i}]")
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


def test_full_weekend_round_trip_every_field(tmp_path: Path) -> None:
    original = full_weekend()
    back = import_f1r(export_f1r(original, tmp_path / "w.f1r"))
    _assert_same(back.plan, replace(original.plan))
    assert len(back.sessions) == 2
    for orig, got in zip(original.sessions, back.sessions, strict=True):
        for f in fields(orig):
            if f.name in EXCLUDED:
                continue
            _assert_same(getattr(orig, f.name), getattr(got, f.name), f.name)
        assert got.storage_session_id is None and got.overlay_revision == 0
        assert got.resume_position == 0.0 and got.resume_driver_code is None
    assert back.storage_warnings == ()


def _weekend_with_ver_sample(**changes):
    weekend = full_weekend()
    race = weekend.sessions[1]
    ver = race.drivers[0]
    samples = (replace(ver.samples[0], **changes), *ver.samples[1:])
    race = replace(race, drivers=(replace(ver, samples=samples), *race.drivers[1:]))
    return replace(weekend, sessions=(weekend.sessions[0], race))


@pytest.mark.parametrize(
    "changes",
    [{"lap_number": 0}, {"speed_kmh": -1.0}, {"race_position": 3},
     {"x_coordinate": 500.0}, {"y_coordinate": -500.0}],
    ids=["lap-0", "negative-speed", "position-too-high", "x-out-of-bounds", "y-out-of-bounds"],
)
def test_v2_domain_violations_raise_validation_error(tmp_path, changes) -> None:
    path = export_f1r(_weekend_with_ver_sample(**changes), tmp_path / "bad.f1r", circuit=CIRCUIT)
    with pytest.raises(F1RValidationError) as info:
        import_f1r(path)
    assert info.value.validation_result is not None
    assert "sessions[1].drivers[0].samples[0]" in str(info.value)


def test_empty_driver_code_raises_validation_error(tmp_path) -> None:
    weekend = full_weekend()
    race = weekend.sessions[1]
    race = replace(race, drivers=(replace(race.drivers[0], driver_code=""), race.drivers[1]))
    path = export_f1r(replace(weekend, sessions=(weekend.sessions[0], race)), tmp_path / "e.f1r")
    with pytest.raises(F1RValidationError):
        import_f1r(path)


def test_out_of_bounds_allowed_when_no_bounds(tmp_path) -> None:
    path = export_f1r(_weekend_with_ver_sample(x_coordinate=1e6), tmp_path / "ok.f1r")
    assert import_f1r(path).sessions[1].drivers[0].samples[0].x_coordinate == 1e6


def test_validate_false_skips_domain_checks(tmp_path) -> None:
    path = export_f1r(_weekend_with_ver_sample(speed_kmh=-1.0), tmp_path / "bad.f1r")
    replay = import_f1r(path, validate=False)
    assert replay.sessions[1].drivers[0].samples[0].speed_kmh == -1.0


def _rewrite_timestamps(path: Path, values) -> Path:
    with zipfile.ZipFile(path) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    buf = io.BytesIO()
    np.lib.format.write_array(buf, np.asarray(values, dtype="<f8"))
    members[TS] = buf.getvalue()
    manifest = json.loads(members["manifest.json"])
    for part in manifest["parts"]:
        if part["path"] == TS:
            part["sha256"] = hashlib.sha256(members[TS]).hexdigest()
            part["size"] = len(members[TS])
    members["manifest.json"] = json.dumps(manifest).encode()
    out = path.with_name("edited.f1r")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return out


@pytest.mark.parametrize("timestamps", [[-1.0, 0.5, 1.25], [0.0, 1.25, 0.5]],
                         ids=["negative", "unordered"])
def test_bad_timestamps_raise_validation_error(tmp_path, timestamps) -> None:
    path = _rewrite_timestamps(export_f1r(full_weekend(), tmp_path / "w.f1r"), timestamps)
    with pytest.raises(F1RValidationError):
        import_f1r(path)


def test_tampered_v2_raises_integrity_error(tmp_path) -> None:
    path = export_f1r(full_weekend(), tmp_path / "w.f1r")
    with zipfile.ZipFile(path) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    data = bytearray(members[TS])
    data[-1] ^= 0x01
    members[TS] = bytes(data)
    out = tmp_path / "t.f1r"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, blob in members.items():
            zf.writestr(name, blob)
    with pytest.raises(F1RIntegrityError) as info:
        import_f1r(out)
    assert isinstance(info.value, F1RMalformedFileError)


def test_truncated_v2_zip_is_malformed(tmp_path) -> None:
    path = export_f1r(full_weekend(), tmp_path / "w.f1r")
    data = path.read_bytes()
    cut = tmp_path / "cut.f1r"
    cut.write_bytes(data[: len(data) // 2])
    with pytest.raises(F1RMalformedFileError):
        import_f1r(cut)


def test_unsupported_v2_version_is_malformed(tmp_path) -> None:
    path = export_f1r(full_weekend(), tmp_path / "w.f1r")
    with zipfile.ZipFile(path) as zf:
        members = {n: zf.read(n) for n in zf.namelist()}
    manifest = json.loads(members["manifest.json"])
    manifest["format_version"] = "f1r.v3"
    members["manifest.json"] = json.dumps(manifest).encode()
    out = tmp_path / "v3.f1r"
    with zipfile.ZipFile(out, "w") as zf:
        for name, blob in members.items():
            zf.writestr(name, blob)
    with pytest.raises(F1RMalformedFileError, match="f1r.v3"):
        import_f1r(out)


def test_json_claiming_v2_explains_zip(tmp_path) -> None:
    fake = tmp_path / "fake.f1r"
    fake.write_text(json.dumps({"format_version": "f1r.v2"}), encoding="utf-8")
    with pytest.raises(F1RMalformedFileError, match="ZIP"):
        import_f1r(fake)


def test_uppercase_extension_and_leading_whitespace_v1(tmp_path) -> None:
    upper = export_f1r(full_weekend(), tmp_path / "w.f1r").rename(tmp_path / "W.F1R")
    assert len(import_f1r(upper).sessions) == 2
    spaced = tmp_path / "spaced.f1r"
    spaced.write_text("\n  " + V1_FIXTURE.read_text(encoding="utf-8"), encoding="utf-8")
    assert import_f1r(spaced).plan.event_name == "British Grand Prix"


def test_v1_fixture_still_imports() -> None:
    replay = import_f1r(V1_FIXTURE)
    assert replay.plan.event_name == "British Grand Prix"
    assert len(replay.sessions) == 1
