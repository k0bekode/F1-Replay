"""Shared fixtures for the standalone f1r package tests."""

from __future__ import annotations

import numpy as np
import pytest

from f1r import Column, F1RDocument, F1RDriver, F1RGeometry, F1RSession


def _col(values, dtype, valid=None) -> Column:
    v = np.asarray(values, dtype=dtype)
    return Column(v, None if valid is None else np.asarray(valid, dtype="|u1"))


def _driver_meta(code: str, **over) -> dict:
    meta = {
        "driver_id": code, "driver_code": code, "driver_name": f"Driver {code}",
        "team_name": "Team", "team_colour": None, "driver_number": "1",
        "grid_position": None, "pit_lane_start": False, "did_not_start": False,
    }
    meta.update(over)
    return meta


def _session_meta(session_id: str, session_type: str) -> dict:
    return {
        "session_id": session_id,
        "scheduled_session": {"session_type": session_type, "session_number": 1,
                              "scheduled_start": None},
        "source_identity": None,
        "event_name": "Test Grand Prix",
        "duration_seconds": 10.0,
        "lap_count": 2,
        "available_data": ["position", "telemetry"],
        "circuit_name": "Test Circuit",
        "country_name": "Nowhere",
        "circuit_unavailable_reason": None,
        "timing_warnings": [],
        "timebase": {"unit": "seconds", "session_origin_seconds": 1.5, "origin_utc": None},
        "coordinates": {"unit": "provider_units_unknown", "bounds": None},
        "circuit_metadata": None,
    }


def build_sample_document() -> F1RDocument:
    ver_channels = {
        "timestamp": _col([0.0, 1.0, 2.0, 3.0, 4.0], "<f8"),
        "x_coordinate": _col([1.0, 2.0, 3.0, 0.0, 5.0], "<f8", [1, 1, 1, 0, 1]),
        "y_coordinate": _col([1.0, 2.0, 3.0, 0.0, 5.0], "<f8", [1, 1, 1, 0, 1]),
        "speed_kmh": _col([0.0, 100.5, 200.25, 0.0, 250.0], "<f8", [1, 1, 1, 0, 1]),
        "rpm": _col([0, 9000, 11000, 0, 12000], "<i8", [1, 1, 1, 0, 1]),
        "gear": _col([0, 3, 5, 0, 7], "<i8", [1, 1, 1, 0, 1]),
        "throttle_percent": _col([0.0, 50.0, 100.0, 0.0, 99.0], "<f8", [1, 1, 1, 0, 1]),
        "brake_applied": _col([0, 1, 0, 0, 0], "|u1", [1, 1, 1, 0, 1]),
        "drs": _col([0, 0, 8, 0, 12], "<i8", [1, 1, 1, 0, 1]),
        "lap_number": _col([1, 1, 1, 0, 2], "<i8", [1, 1, 1, 0, 1]),
        "race_position": _col([1, 1, 1, 0, 1], "<i8", [1, 1, 1, 0, 1]),
        "last_lap_time_seconds": _col([0.0, 0.0, 0.0, 0.0, 90.123], "<f8", [0, 0, 0, 0, 1]),
        "position_estimated": _col([0, 0, 1, 0, 0], "|u1"),
    }
    dns_channels = {
        "timestamp": _col([], "<f8"),
        "position_estimated": _col([], "|u1"),
    }
    ver = F1RDriver(
        _driver_meta("VER", grid_position=1),
        ver_channels,
        {
            "lap_completions": [{"lap_number": 1, "timestamp": 4.0, "position": 1,
                                 "lap_time_seconds": None, "counts_for_fastest": False}],
            "tyre_updates": [{"timestamp": 0.0, "compound": None, "source": "test"}],
        },
    )
    dns = F1RDriver(_driver_meta("DNS", did_not_start=True), dns_channels, {})
    weather = {
        "timestamp": _col([0.0, 5.0, 9.0], "<f8"),
        "air_temperature_c": _col([20.0, 0.0, 21.0], "<f8", [1, 0, 1]),
    }
    tables = {
        "race_control_events": [
            {"timestamp": 2.0, "category": "Flag", "message": "first", "flag": "YELLOW",
             "scope": "Sector", "sector": 3},
            {"timestamp": 2.0, "category": "Flag", "message": "second", "flag": "CLEAR",
             "scope": "Track", "sector": None},
        ],
        "track_status_events": [{"timestamp": 1.0, "status": "1", "message": ""}],
        "session_status_events": [{"timestamp": 0.0, "status": "Started"}],
    }
    pts = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    geometry = F1RGeometry(
        {"track_width": 12.0, "rotation_degrees": 90.0, "rotation_origin": [0.5, 0.5],
         "corners": [{"label": "1", "point": [1.0, 0.0]}],
         "generation": {"algorithm": None, "version": None}},
        {"source_points": pts, "centre_line": pts + 0.1, "left_edge": pts + 0.2,
         "right_edge": pts + 0.3, "tangent_vectors": pts * 0.5, "normal_vectors": pts * 0.25,
         "cumulative_distances": np.array([0.0, 1.0, 2.0, 3.0])},
    )
    s0 = F1RSession(_session_meta("s0", "qualifying"), [ver, dns], weather, tables, geometry)
    s1 = F1RSession(
        _session_meta("s1", "race"),
        [F1RDriver(_driver_meta("HAM"), {"timestamp": _col([0.0], "<f8"),
                                          "position_estimated": _col([0], "|u1")})],
    )
    header = {
        "event": {"season": 2026, "round_number": 3, "event_name": "Test Grand Prix"},
        "scope": "full_race",
        "provenance": {"data_kind": "synthetic", "sources": [], "processing": [],
                       "data_terms": None, "limitations": []},
        "creator": {"application": "f1r tests", "application_version": "0"},
    }
    return F1RDocument(header, [s0, s1])


@pytest.fixture
def sample_document() -> F1RDocument:
    return build_sample_document()
