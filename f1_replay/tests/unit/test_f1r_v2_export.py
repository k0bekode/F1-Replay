"""Export of LoadedWeekendReplay to the f1r.v2 package."""

from __future__ import annotations

import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

import f1r
from f1_replay.export import export_f1r
from f1_replay.models import Circuit, ReplaySessionType
from tests.unit.f1r_v2_fixtures import full_weekend

CIRCUIT = Circuit("silverstone", "Silverstone", "United Kingdom", -100.0, 200.0, -100.0, 200.0, 12.0)


def test_export_writes_v2_zip(tmp_path: Path) -> None:
    path = export_f1r(full_weekend(), tmp_path / "w.f1r")
    assert zipfile.is_zipfile(path)
    with f1r.open(path) as doc:
        m = doc.manifest
        assert m["format_version"] == "f1r.v2"
        assert doc.session_ids == ["s0", "s1"]
        assert m["scope"] == "full_race"
        assert m["event"] == {"season": 2026, "round_number": 12,
                              "event_name": "British Grand Prix"}
        assert m["creator"]["application"] == "F1 Replay"
        s0 = doc.session("s0")
        assert s0.meta["scheduled_session"] == {"session_type": "qualifying",
                                                "session_number": 1,
                                                "scheduled_start": "2026-07-04T15:00:00+00:00"}
        assert s0.meta["timebase"]["session_origin_seconds"] == 3601.25
        assert s0.driver_ids == ["VER", "DNS"]
        assert s0.driver("VER").meta["pit_lane_start"] is True
        assert s0.driver("DNS").sample_count == 0


def test_export_keeps_none_as_null(tmp_path: Path) -> None:
    with f1r.open(export_f1r(full_weekend(), tmp_path / "w.f1r")) as doc:
        ver = doc.session("s1").driver("VER")
        speed, valid = ver.read("speed_kmh")
        assert valid.tolist() == [1, 0, 1]
        assert speed[0] == 0.0
        brake, bvalid = ver.read("brake_applied")
        assert bvalid.tolist() == [1, 0, 1] and brake.tolist()[0] == 0
        est, est_valid = ver.read("position_estimated")
        assert est_valid is None and est.tolist() == [0, 1, 0]
        assert ver.table("timing_updates")[0]["gap_to_leader"] == "+1 LAP"
        assert ver.table("pit_visits")[0]["exit_timestamp"] is None


def test_export_excludes_local_state(tmp_path: Path) -> None:
    path = export_f1r(full_weekend(), tmp_path / "w.f1r")
    with zipfile.ZipFile(path) as zf:
        text = zf.read("manifest.json").decode()
    for word in ("storage_fingerprint", "overlay_revision", "resume_position",
                 "storage_warnings", "storage_session_id", "abc123"):
        assert word not in text


def test_bounds_null_without_circuit_and_copied_with_circuit(tmp_path: Path) -> None:
    with f1r.open(export_f1r(full_weekend(), tmp_path / "a.f1r")) as doc:
        assert doc.session("s0").meta["coordinates"]["bounds"] is None
        assert doc.session("s0").meta["circuit_metadata"] is None
    with f1r.open(export_f1r(full_weekend(), tmp_path / "b.f1r", circuit=CIRCUIT)) as doc:
        meta = doc.session("s1").meta
        assert meta["coordinates"]["bounds"] == {"min_x": -100.0, "max_x": 200.0,
                                                 "min_y": -100.0, "max_y": 200.0}
        assert meta["circuit_metadata"]["circuit_id"] == "silverstone"


def test_bare_session_requires_event(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="event="):
        export_f1r(full_weekend().sessions[0], tmp_path / "s.f1r")


def test_bare_session_scope_from_type(tmp_path: Path) -> None:
    session = full_weekend().sessions[0]
    path = export_f1r(session, tmp_path / "s.f1r", event=(2026, 12, "British Grand Prix"))
    with f1r.open(path) as doc:
        assert doc.manifest["scope"] == "qualifying_only"
    sprint = replace(session, scheduled_session=replace(session.scheduled_session,
                                                        session_type=ReplaySessionType.SPRINT))
    with f1r.open(export_f1r(sprint, tmp_path / "t.f1r", event=(2026, 12, "X"))) as doc:
        assert doc.manifest["scope"] == "sprint_only"


def test_default_provenance_unknown(tmp_path: Path) -> None:
    with f1r.open(export_f1r(full_weekend(), tmp_path / "w.f1r")) as doc:
        assert doc.manifest["provenance"] == {"data_kind": "unknown", "sources": [],
                                              "processing": [], "data_terms": None,
                                              "limitations": []}


def test_supplied_provenance_is_filled(tmp_path: Path) -> None:
    path = export_f1r(full_weekend(), tmp_path / "w.f1r",
                      provenance={"data_kind": "synthetic", "limitations": ["demo"]})
    with f1r.open(path) as doc:
        prov = doc.manifest["provenance"]
        assert prov["data_kind"] == "synthetic" and prov["limitations"] == ["demo"]
        assert prov["sources"] == [] and prov["data_terms"] is None


def test_bad_data_kind_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        export_f1r(full_weekend(), tmp_path / "w.f1r", provenance={"data_kind": "real"})


def test_duplicate_driver_codes_get_unique_ids(tmp_path: Path) -> None:
    weekend = full_weekend()
    s = weekend.sessions[0]
    twin = replace(s.drivers[0], driver_name="Twin")
    weekend = replace(weekend, sessions=(replace(s, drivers=(*s.drivers, twin)), weekend.sessions[1]))
    with f1r.open(export_f1r(weekend, tmp_path / "w.f1r")) as doc:
        s0 = doc.session("s0")
        assert s0.driver_ids == ["VER", "DNS", "VER-2"]
        assert s0.driver("VER-2").meta["driver_code"] == "VER"
