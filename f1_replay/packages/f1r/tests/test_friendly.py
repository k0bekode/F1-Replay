"""The easy API: f1r.load -> Replay -> Session -> Driver."""

from __future__ import annotations

import numpy as np
import pytest

import f1r
from f1r import Driver, Session


# ---- Driver -------------------------------------------------------------


def test_driver_metadata(sample_document):
    ver = Driver(sample_document.sessions[0].drivers[0])
    assert (ver.code, ver.name, ver.team, ver.number) == ("VER", "Driver VER", "Team", "1")
    assert ver.did_not_start is False


def test_nullable_channel_is_masked_where_invalid(sample_document):
    speed = Driver(sample_document.sessions[0].drivers[0]).speed_kmh
    assert isinstance(speed, np.ma.MaskedArray)
    assert speed.mask.tolist() == [False, False, False, True, False]
    assert speed.compressed().tolist() == [0.0, 100.5, 200.25, 250.0]


def test_non_nullable_channel_is_plain_array(sample_document):
    t = Driver(sample_document.sessions[0].drivers[0]).timestamp
    assert type(t) is np.ndarray and t.tolist() == [0.0, 1.0, 2.0, 3.0, 4.0]


def test_item_access_matches_attribute(sample_document):
    ver = Driver(sample_document.sessions[0].drivers[0])
    assert ver["gear"].tolist() == ver.gear.tolist()
    assert "speed_kmh" in ver.channels


def test_missing_channel_message_lists_available(sample_document):
    ham = Driver(sample_document.sessions[1].drivers[0])
    with pytest.raises(AttributeError, match="rpm") as err:
        ham.rpm
    assert "timestamp" in str(err.value)


def test_missing_channel_by_item_is_key_error(sample_document):
    with pytest.raises(KeyError, match="rpm"):
        Driver(sample_document.sessions[1].drivers[0])["rpm"]


def test_private_names_are_not_channels(sample_document):
    with pytest.raises(AttributeError):
        Driver(sample_document.sessions[0].drivers[0])._not_a_channel


def test_driver_with_no_samples(sample_document):
    dns = Driver(sample_document.sessions[0].drivers[1])
    assert dns.did_not_start and dns.timestamp.size == 0 and len(dns) == 0


def test_laps_table(sample_document):
    ver = Driver(sample_document.sessions[0].drivers[0])
    assert ver.laps[0]["lap_number"] == 1
    assert ver.table("pit_visits") == []
    assert len(ver) == 5


def test_driver_repr(sample_document):
    assert repr(Driver(sample_document.sessions[0].drivers[0])) == (
        "<Driver VER Driver VER (Team), 5 samples>"
    )


# ---- Session ------------------------------------------------------------


def test_session_basics(sample_document):
    s = Session(sample_document.sessions[0])
    assert (s.id, s.type, s.circuit, s.country, len(s)) == (
        "s0", "qualifying", "Test Circuit", "Nowhere", 2,
    )
    assert (s.event_name, s.duration_seconds, s.lap_count) == ("Test Grand Prix", 10.0, 2)
    assert [d.code for d in s] == ["VER", "DNS"]


def test_driver_lookup_ignores_case(sample_document):
    s = Session(sample_document.sessions[0])
    assert s["ver"].code == "VER" and s.driver("Ver").code == "VER"


def test_unknown_driver_lists_codes(sample_document):
    with pytest.raises(KeyError, match="VER"):
        Session(sample_document.sessions[0])["ZZZ"]


def test_weather_is_masked(sample_document):
    air = Session(sample_document.sessions[0]).weather["air_temperature_c"]
    assert air.mask.tolist() == [False, True, False]


def test_race_control_and_track(sample_document):
    s = Session(sample_document.sessions[0])
    assert s.race_control[0]["flag"] == "YELLOW"
    assert s.track_status[0]["status"] == "1"
    assert s.track.arrays["centre_line"].shape == (4, 2)
    assert Session(sample_document.sessions[1]).track is None
    assert Session(sample_document.sessions[1]).race_control == []


def test_session_repr(sample_document):
    assert repr(Session(sample_document.sessions[0])) == (
        "<Session qualifying: Test Grand Prix, 2 drivers>"
    )


# ---- Replay, load, save -------------------------------------------------


@pytest.fixture
def saved(tmp_path, sample_document):
    return f1r.write_document(sample_document, tmp_path / "t.f1r")


def test_load_and_index(saved):
    replay = f1r.load(saved)
    assert (replay.season, replay.round, replay.event_name, len(replay)) == (
        2026, 3, "Test Grand Prix", 2,
    )
    assert replay["race"].id == "s1" and replay["RACE"].id == "s1"
    assert replay["s0"].type == "qualifying" and replay[1].id == "s1"
    assert replay.session("qualifying").id == "s0"
    assert [s.id for s in replay] == ["s0", "s1"]
    assert replay.drivers == ["VER", "DNS", "HAM"]


def test_unknown_session_lists_choices(saved):
    with pytest.raises(KeyError, match="qualifying"):
        f1r.load(saved)["sprint"]


def test_session_index_out_of_range(saved):
    with pytest.raises(IndexError):
        f1r.load(saved)[5]


def test_save_round_trip(tmp_path, saved):
    replay = f1r.load(saved)
    again = f1r.load(f1r.save(replay, tmp_path / "b.f1r"))
    assert again["s0"]["VER"].speed_kmh.tolist() == replay["s0"]["VER"].speed_kmh.tolist()


def test_save_accepts_a_document(tmp_path, sample_document):
    assert f1r.load(f1r.save(sample_document, tmp_path / "c.f1r")).season == 2026


def test_load_rejects_non_f1r_file(tmp_path):
    bad = tmp_path / "bad.f1r"
    bad.write_text("{}", encoding="utf-8")
    with pytest.raises(f1r.errors.F1RError):
        f1r.load(bad)


def test_replay_repr(saved):
    assert repr(f1r.load(saved)) == "<Replay 2026 R3 Test Grand Prix: qualifying, race>"


def test_raw_objects_are_available(saved):
    replay = f1r.load(saved)
    assert isinstance(replay.raw, f1r.F1RDocument)
    assert isinstance(replay[0].raw, f1r.F1RSession)
    assert isinstance(replay[0]["VER"].raw, f1r.F1RDriver)
