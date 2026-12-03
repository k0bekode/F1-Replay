from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np

import f1r


def _write(doc, tmp_path: Path, **kw) -> Path:
    return f1r.write_document(doc, tmp_path / "doc.f1r", **kw)


def test_round_trip_document_is_identical(sample_document, tmp_path) -> None:
    back = f1r.read_document(_write(sample_document, tmp_path))
    assert len(back.sessions) == len(sample_document.sessions)
    for s_orig, s_back in zip(sample_document.sessions, back.sessions, strict=True):
        assert s_back.meta == s_orig.meta
        assert s_back.tables == s_orig.tables
        assert [d.meta for d in s_back.drivers] == [d.meta for d in s_orig.drivers]
        for d_orig, d_back in zip(s_orig.drivers, s_back.drivers, strict=True):
            assert set(d_back.channels) == set(d_orig.channels)
            assert d_back.tables == d_orig.tables
            for name, col in d_orig.channels.items():
                got = d_back.channels[name]
                assert got.values.dtype == f1r.registry.DRIVER_CHANNELS[name].dtype
                if col.valid is None:
                    assert got.valid is None
                    assert np.array_equal(got.values, col.values)
                else:
                    assert np.array_equal(got.valid, col.valid)
                    mask = col.valid == 1
                    assert np.array_equal(got.values[mask], col.values[mask])
        assert set(s_back.weather) == set(s_orig.weather)
        if s_orig.geometry is None:
            assert s_back.geometry is None
        else:
            assert s_back.geometry.meta == s_orig.geometry.meta
            for name, arr in s_orig.geometry.arrays.items():
                assert np.array_equal(s_back.geometry.arrays[name], arr)
    assert back.header["event"] == sample_document.header["event"]
    assert back.header["provenance"] == sample_document.header["provenance"]
    rc = back.sessions[0].tables["race_control_events"]
    assert [r["message"] for r in rc] == ["first", "second"]


def test_null_zero_false_stay_distinct(sample_document, tmp_path) -> None:
    with f1r.open(_write(sample_document, tmp_path)) as doc:
        ver = doc.session("s0").driver("VER")
        speed, speed_valid = ver.read("speed_kmh")
        assert speed_valid[0] == 1 and speed[0] == 0.0
        assert speed_valid[3] == 0
        brake, brake_valid = ver.read("brake_applied")
        assert brake_valid[0] == 1 and brake[0] == 0
        ts, ts_valid = ver.read("timestamp")
        assert ts_valid is None
        assert ts.tolist() == [0.0, 1.0, 2.0, 3.0, 4.0]


def test_open_reads_only_manifest_until_asked(sample_document, tmp_path, monkeypatch) -> None:
    path = _write(sample_document, tmp_path)
    opened: list[str] = []
    real_open = zipfile.ZipFile.open

    def spy(self, name, *args, **kwargs):
        opened.append(name if isinstance(name, str) else name.filename)
        return real_open(self, name, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    with f1r.open(path) as doc:
        assert opened == ["manifest.json"]
        assert doc.session_ids == ["s0", "s1"]
        assert doc.session("s0").driver_ids == ["VER", "DNS"]
        doc.session("s0").driver("VER").read("speed_kmh")
    assert opened[1:] == [
        "sessions/0/drivers/0/speed_kmh/000000.npy",
        "sessions/0/drivers/0/speed_kmh/000000.valid.npy",
    ]


def test_multi_chunk_read_equals_single_chunk(sample_document, tmp_path) -> None:
    single = f1r.write_document(sample_document, tmp_path / "one.f1r")
    multi = f1r.write_document(sample_document, tmp_path / "many.f1r", chunk_size=2)
    with f1r.open(single) as a, f1r.open(multi) as b:
        da, db = a.session("s0").driver("VER"), b.session("s0").driver("VER")
        assert da.channels == db.channels
        for name in da.channels:
            va, ma = da.read(name)
            vb, mb = db.read(name)
            assert np.array_equal(va, vb), name
            assert (ma is None and mb is None) or np.array_equal(ma, mb)


def test_dns_driver_reads_empty(sample_document, tmp_path) -> None:
    with f1r.open(_write(sample_document, tmp_path, chunk_size=2)) as doc:
        values, valid = doc.session("s0").driver("DNS").read("timestamp")
        assert values.shape == (0,) and valid is None


def test_weather_tables_and_geometry_readers(sample_document, tmp_path) -> None:
    with f1r.open(_write(sample_document, tmp_path)) as doc:
        s0 = doc.session("s0")
        air, air_valid = s0.weather("air_temperature_c")
        assert air[air_valid == 1].tolist() == [20.0, 21.0]
        assert s0.table("track_status_events") == [{"timestamp": 1.0, "status": "1", "message": ""}]
        assert s0.driver("VER").table("tyre_updates")[0]["compound"] is None
        assert s0.driver("VER").table("pit_visits") == []
        geo = s0.geometry()
        assert geo.arrays["source_points"].shape == (4, 2)
        assert doc.session("s1").geometry() is None
        assert doc.session("s1").table("race_control_events") == []


def test_verify_passes_on_clean_file(sample_document, tmp_path) -> None:
    with f1r.open(_write(sample_document, tmp_path)) as doc:
        doc.verify()
