"""Unit tests for the custom .f1r race file format.

Directly satisfies NEA Section 3.1.11 Objective 11:
- Test 100: Export .f1r file (format version, race metadata, driver metadata, ordered samples).
  Export writes f1r.v2; the remaining v1 tests cover the legacy JSON reader.
- Test 101: Reject wrong extension (.json, .csv, .txt, etc.).
- Test 102: Reject malformed file (truncated JSON, missing mandatory sections).
- Test 103: Validate imported telemetry (breaks each race validation rule separately).
- Test 104: .f1r round trip (export and reimport session; compare metadata, samples, and replay display).
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import f1r
from f1_replay.errors import (
    F1RInvalidExtensionError,
    F1RMalformedFileError,
    F1RValidationError,
)
from f1_replay.export import export_f1r, session_to_f1r_dict
from f1_replay.importers import f1r_dict_to_session, import_f1r
from f1_replay.models import (
    Circuit,
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.ui.screens.race_replay import RaceReplayScreen


def _build_test_session() -> LoadedWeekendReplay:
    """Construct a known valid session fixture for export and round-trip tests."""
    scheduled = ReplaySession(
        session_type=ReplaySessionType.RACE,
        session_number=1,
        scheduled_start=datetime(2026, 7, 5, 14, 0, tzinfo=UTC),
    )

    ver_samples = (
        DriverReplaySample(0.0, 100.0, 200.0, speed_kmh=0.0, lap_number=1, race_position=1),
        DriverReplaySample(1.0, 110.0, 210.0, speed_kmh=150.0, lap_number=1, race_position=1),
        DriverReplaySample(2.0, 120.0, 220.0, speed_kmh=200.0, lap_number=1, race_position=1),
    )
    ham_samples = (
        DriverReplaySample(0.0, 95.0, 195.0, speed_kmh=0.0, lap_number=1, race_position=2),
        DriverReplaySample(1.0, 105.0, 205.0, speed_kmh=148.0, lap_number=1, race_position=2),
        DriverReplaySample(2.0, 118.0, 218.0, speed_kmh=202.0, lap_number=1, race_position=2),
    )

    drivers = (
        DriverReplaySeries(
            driver_code="VER",
            driver_name="Max Verstappen",
            team_name="Red Bull Racing",
            team_colour="3671C6",
            samples=ver_samples,
            grid_position=1,
            driver_number="1",
        ),
        DriverReplaySeries(
            driver_code="HAM",
            driver_name="Lewis Hamilton",
            team_name="Ferrari",
            team_colour="E80020",
            samples=ham_samples,
            grid_position=2,
            driver_number="44",
        ),
    )

    loaded_session = LoadedReplaySession(
        scheduled_session=scheduled,
        event_name="British Grand Prix",
        drivers=drivers,
        duration_seconds=2.0,
        lap_count=52,
        available_data=("position", "telemetry"),
        circuit_name="Silverstone",
        country_name="United Kingdom",
    )

    plan = WeekendReplayPlan(
        season=2026,
        round_number=12,
        event_name="British Grand Prix",
        scope=ReplayScope.RACE_ONLY,
        sessions=(scheduled,),
    )
    return LoadedWeekendReplay(plan=plan, sessions=(loaded_session,))


def _valid_f1r_payload() -> dict[str, Any]:
    """Return a baseline valid dictionary payload for .f1r imports."""
    return {
        "format_version": "f1r.v1",
        "race_metadata": {
            "race_id": "2026_12_race",
            "race_name": "British Grand Prix",
            "season": 2026,
            "round_number": 12,
            "session_type": "race",
            "scheduled_start": "2026-07-05T14:00:00+00:00",
            "duration_seconds": 2.0,
            "lap_count": 52,
        },
        "circuit": {
            "circuit_id": "silverstone",
            "circuit_name": "Silverstone",
            "country": "United Kingdom",
            "min_x": 0.0,
            "max_x": 500.0,
            "min_y": 0.0,
            "max_y": 500.0,
            "default_track_width": 12.0,
        },
        "drivers": [
            {
                "driver_id": "VER",
                "driver_code": "VER",
                "driver_name": "Max Verstappen",
                "team": "Red Bull Racing",
                "team_colour": "3671C6",
                "driver_number": "1",
                "grid_position": 1,
            },
            {
                "driver_id": "HAM",
                "driver_code": "HAM",
                "driver_name": "Lewis Hamilton",
                "team": "Ferrari",
                "team_colour": "E80020",
                "driver_number": "44",
                "grid_position": 2,
            },
        ],
        "samples": [
            {
                "sample_id": "VER_0",
                "driver_id": "VER",
                "driver_code": "VER",
                "lap_number": 1,
                "replay_timestamp": 0.0,
                "x_coordinate": 100.0,
                "y_coordinate": 200.0,
                "speed_kmh": 0.0,
                "race_position": 1,
            },
            {
                "sample_id": "HAM_0",
                "driver_id": "HAM",
                "driver_code": "HAM",
                "lap_number": 1,
                "replay_timestamp": 0.0,
                "x_coordinate": 95.0,
                "y_coordinate": 195.0,
                "speed_kmh": 0.0,
                "race_position": 2,
            },
            {
                "sample_id": "VER_1",
                "driver_id": "VER",
                "driver_code": "VER",
                "lap_number": 1,
                "replay_timestamp": 1.0,
                "x_coordinate": 110.0,
                "y_coordinate": 210.0,
                "speed_kmh": 150.0,
                "race_position": 1,
            },
            {
                "sample_id": "HAM_1",
                "driver_id": "HAM",
                "driver_code": "HAM",
                "lap_number": 1,
                "replay_timestamp": 1.0,
                "x_coordinate": 105.0,
                "y_coordinate": 205.0,
                "speed_kmh": 148.0,
                "race_position": 2,
            },
        ],
    }


# =========================================================================
# Objective 11 - Test 100: Export .f1r file
# =========================================================================

def test_export_f1r_inspect_version_metadata_and_ordered_samples(tmp_path: Path) -> None:
    """Test 100: Export a known session; inspect file version, metadata, and ordered samples."""
    session = _build_test_session()
    export_path = tmp_path / "silverstone_test.f1r"

    result = export_f1r(session, export_path)
    assert result == export_path
    assert export_path.is_file()

    with f1r.open(export_path) as doc:
        manifest = doc.manifest

        # File version inspection
        assert manifest["format_version"] == "f1r.v2"

        # Race metadata inspection
        assert manifest["event"] == {
            "season": 2026, "round_number": 12, "event_name": "British Grand Prix",
        }
        race = doc.session("s0")
        assert race.meta["scheduled_session"]["session_type"] == "race"
        assert race.meta["duration_seconds"] == 2.0
        assert race.meta["lap_count"] == 52

        # Driver metadata inspection
        assert race.driver_ids == ["VER", "HAM"]
        assert race.driver("VER").meta["driver_name"] == "Max Verstappen"
        assert race.driver("HAM").meta["team_name"] == "Ferrari"

        # Ordered samples inspection (each driver's timeline is strictly increasing)
        for code in ("VER", "HAM"):
            timestamps, _ = race.driver(code).read("timestamp")
            assert timestamps.tolist() == [0.0, 1.0, 2.0]


# =========================================================================
# Objective 11 - Test 101: Reject wrong extension
# =========================================================================

@pytest.mark.parametrize("wrong_path", [
    "session.json",
    "session.csv",
    "session.txt",
    "session.f1",
    "session.dat",
    "session",
])
def test_import_f1r_rejects_wrong_extension(tmp_path: Path, wrong_path: str) -> None:
    """Test 101: Attempt imports with extensions other than .f1r."""
    file_path = tmp_path / wrong_path
    file_path.write_text("dummy content", encoding="utf-8")

    with pytest.raises(F1RInvalidExtensionError, match=r"\.f1r"):
        import_f1r(file_path)


def test_export_f1r_rejects_wrong_extension(tmp_path: Path) -> None:
    """Test 101 (export): Reject export targets lacking .f1r extension."""
    session = _build_test_session()
    wrong_export_path = tmp_path / "silverstone.json"

    with pytest.raises(F1RInvalidExtensionError, match=r"\.f1r"):
        export_f1r(session, wrong_export_path)


# =========================================================================
# Objective 11 - Test 102: Reject malformed file
# =========================================================================

def test_import_f1r_rejects_truncated_file(tmp_path: Path) -> None:
    """Test 102: Import truncated files."""
    truncated_path = tmp_path / "truncated.f1r"
    truncated_path.write_text('{"format_version": "f1r.v1", "race_metadata": {', encoding="utf-8")

    with pytest.raises(F1RMalformedFileError, match="Corrupt or truncated"):
        import_f1r(truncated_path)


@pytest.mark.parametrize("missing_section", [
    "format_version",
    "race_metadata",
    "circuit",
    "drivers",
    "samples",
])
def test_import_f1r_rejects_missing_mandatory_sections(missing_section: str) -> None:
    """Test 102: Reject files missing mandatory sections."""
    payload = _valid_f1r_payload()
    del payload[missing_section]

    with pytest.raises(F1RMalformedFileError, match=f"Missing mandatory section.*{missing_section}"):
        f1r_dict_to_session(payload)


def test_import_f1r_rejects_unsupported_version() -> None:
    """Test 102: Reject unsupported format version."""
    payload = _valid_f1r_payload()
    payload["format_version"] = "f2r.v9"

    with pytest.raises(F1RMalformedFileError, match="Unsupported format version"):
        f1r_dict_to_session(payload)


@pytest.mark.parametrize("version", ["f1r.v2", "f1r.v10", "f1r.v1.1", "f1r.", "F1R.V1", " f1r.v1"])
def test_import_f1r_accepts_only_exact_v1_version(version: str) -> None:
    """A newer or look-alike version must not be read as v1."""
    payload = _valid_f1r_payload()
    payload["format_version"] = version

    with pytest.raises(F1RMalformedFileError, match="Unsupported format version"):
        f1r_dict_to_session(payload)


def test_import_f1r_rejects_empty_drivers_list() -> None:
    """Test 102: Reject .f1r file with an empty driver list."""
    payload = _valid_f1r_payload()
    payload["drivers"] = []

    with pytest.raises(F1RMalformedFileError, match="drivers.*cannot be empty"):
        f1r_dict_to_session(payload)


# =========================================================================
# Objective 11 - Test 103: Validate imported telemetry (Rules 1.2.1 - 1.2.7)
# =========================================================================

def test_validate_telemetry_rejects_empty_driver_id() -> None:
    """Test 103 / Rule 1.2.1: Missing driver ID."""
    payload = _valid_f1r_payload()
    payload["samples"][0]["driver_id"] = ""

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "driver_id" in str(exc_info.value)
    assert exc_info.value.validation_result is not None
    assert not exc_info.value.validation_result.is_valid


@pytest.mark.parametrize("invalid_lap", [0, -1, 1.5, "fast"])
def test_validate_telemetry_rejects_invalid_lap_number(invalid_lap: Any) -> None:
    """Test 103 / Rule 1.2.2: Invalid lap number."""
    payload = _valid_f1r_payload()
    payload["samples"][0]["lap_number"] = invalid_lap

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "lap_number" in str(exc_info.value)


@pytest.mark.parametrize("invalid_timestamp", [-1, -0.5, "start"])
def test_validate_telemetry_rejects_invalid_timestamp(invalid_timestamp: Any) -> None:
    """Test 103 / Rule 1.2.3: Invalid replay timestamp."""
    payload = _valid_f1r_payload()
    payload["samples"][0]["replay_timestamp"] = invalid_timestamp

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "replay_timestamp" in str(exc_info.value)


def test_validate_telemetry_rejects_unordered_driver_timestamps() -> None:
    """Test 103 / Rule 1.2.4: Descending or unordered timestamps per driver."""
    payload = _valid_f1r_payload()
    # Add an out-of-order sample for VER: 0s, 2s, 1s
    payload["samples"] = [
        {"sample_id": "V0", "driver_id": "VER", "lap_number": 1, "replay_timestamp": 0.0, "x_coordinate": 100.0, "y_coordinate": 100.0, "speed_kmh": 50.0, "race_position": 1},
        {"sample_id": "V2", "driver_id": "VER", "lap_number": 1, "replay_timestamp": 2.0, "x_coordinate": 120.0, "y_coordinate": 120.0, "speed_kmh": 50.0, "race_position": 1},
        {"sample_id": "V1", "driver_id": "VER", "lap_number": 1, "replay_timestamp": 1.0, "x_coordinate": 110.0, "y_coordinate": 110.0, "speed_kmh": 50.0, "race_position": 1},
    ]

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "ascending order" in str(exc_info.value)


def test_validate_telemetry_rejects_out_of_bounds_coordinates() -> None:
    """Test 103 / Rule 1.2.5: Coordinates outside declared circuit bounds."""
    payload = _valid_f1r_payload()
    # Bounds are 0..500; set coordinate to 501.0
    payload["samples"][0]["x_coordinate"] = 501.0

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "coordinates" in str(exc_info.value)
    assert "circuit coordinate bounds" in str(exc_info.value)


@pytest.mark.parametrize("invalid_speed", [-1.0, -100.0, "fast"])
def test_validate_telemetry_rejects_invalid_speed(invalid_speed: Any) -> None:
    """Test 103 / Rule 1.2.6: Invalid speed."""
    payload = _valid_f1r_payload()
    payload["samples"][0]["speed_kmh"] = invalid_speed

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "speed_kmh" in str(exc_info.value)


@pytest.mark.parametrize("invalid_pos", [0, 3, -1, 1.5, "P1"])
def test_validate_telemetry_rejects_invalid_race_position(invalid_pos: Any) -> None:
    """Test 103 / Rule 1.2.7: Invalid race position (driver count is 2)."""
    payload = _valid_f1r_payload()
    payload["samples"][0]["race_position"] = invalid_pos

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    assert "race_position" in str(exc_info.value)


def test_validation_reports_field_value_and_location() -> None:
    """Test 103 / Objective 1.4: Inspect reported field, value, and sample location."""
    payload = _valid_f1r_payload()
    payload["samples"][1]["speed_kmh"] = -5.0

    with pytest.raises(F1RValidationError) as exc_info:
        f1r_dict_to_session(payload)

    msg = str(exc_info.value)
    assert "sample 2" in msg
    assert "speed_kmh=-5.0" in msg


# =========================================================================
# Objective 11 - Test 104: .f1r round trip
# =========================================================================

def test_f1r_round_trip_equality_and_replay_display(tmp_path: Path) -> None:
    """Test 104: Export and reimport a known session; compare metadata, samples, and replay display."""
    original_replay = _build_test_session()
    original_session = original_replay.sessions[0]

    circuit = Circuit(
        circuit_id="silverstone",
        circuit_name="Silverstone",
        country="United Kingdom",
        min_x=0.0,
        max_x=500.0,
        min_y=0.0,
        max_y=500.0,
        default_track_width=12.0,
    )

    export_path = tmp_path / "round_trip.f1r"
    export_f1r(original_replay, export_path, circuit=circuit)

    # Reimport from .f1r
    reimported_replay = import_f1r(export_path)

    # 1. Compare replay metadata
    assert reimported_replay.plan.event_name == original_replay.plan.event_name
    assert reimported_replay.plan.season == original_replay.plan.season
    assert reimported_replay.plan.round_number == original_replay.plan.round_number
    assert len(reimported_replay.sessions) == 1

    reimported_session = reimported_replay.sessions[0]
    assert reimported_session.event_name == original_session.event_name
    assert reimported_session.circuit_name == "Silverstone"
    assert reimported_session.country_name == "United Kingdom"
    assert reimported_session.lap_count == original_session.lap_count
    assert reimported_session.duration_seconds == original_session.duration_seconds

    # 2. Compare drivers and samples
    assert len(reimported_session.drivers) == len(original_session.drivers)
    for orig_driver, reimp_driver in zip(original_session.drivers, reimported_session.drivers, strict=True):
        assert reimp_driver.driver_code == orig_driver.driver_code
        assert reimp_driver.driver_name == orig_driver.driver_name
        assert reimp_driver.team_name == orig_driver.team_name
        assert len(reimp_driver.samples) == len(orig_driver.samples)
        for orig_sample, reimp_sample in zip(orig_driver.samples, reimp_driver.samples, strict=True):
            assert reimp_sample.timestamp == orig_sample.timestamp
            assert reimp_sample.x_coordinate == orig_sample.x_coordinate
            assert reimp_sample.y_coordinate == orig_sample.y_coordinate
            assert reimp_sample.speed_kmh == orig_sample.speed_kmh
            assert reimp_sample.lap_number == orig_sample.lap_number
            assert reimp_sample.race_position == orig_sample.race_position

    # 3. Verify Replay Screen renders the imported session without error
    screen = RaceReplayScreen(reimported_replay)
    frame = screen.frame
    assert frame is not None
    assert frame.controls.current_timestamp == 0.0
    assert frame.session_information.race_name == "British Grand Prix"
    assert len(frame.timing_tower.rows) == 2
    assert frame.timing_tower.rows[0].driver_code == "VER"
    assert frame.timing_tower.rows[1].driver_code == "HAM"


def test_disk_fixtures_validate_and_reject_correctly() -> None:
    """Ensure the static evidence fixtures on disk in data/fixtures behave as expected."""
    base_data = Path(__file__).resolve().parents[3] / "data" / "fixtures"
    valid_file = base_data / "valid" / "silverstone_replay.f1r"
    if valid_file.is_file():
        replay = import_f1r(valid_file)
        assert replay.plan.event_name == "British Grand Prix"

    invalid_dir = base_data / "invalid"
    if invalid_dir.is_dir():
        # Wrong extension
        with pytest.raises(F1RInvalidExtensionError):
            import_f1r(invalid_dir / "wrong_extension.json")

        # Truncated
        with pytest.raises(F1RMalformedFileError):
            import_f1r(invalid_dir / "truncated.f1r")

        # Missing mandatory section
        with pytest.raises(F1RMalformedFileError):
            import_f1r(invalid_dir / "missing_mandatory.f1r")

        # Telemetry validation violations
        for invalid_telemetry_file in [
            "invalid_empty_driver.f1r",
            "invalid_lap_number.f1r",
            "invalid_negative_timestamp.f1r",
            "invalid_unordered_timestamp.f1r",
            "invalid_out_of_bounds.f1r",
            "invalid_negative_speed.f1r",
            "invalid_race_position.f1r",
        ]:
            file_path = invalid_dir / invalid_telemetry_file
            if file_path.is_file():
                with pytest.raises(F1RValidationError):
                    import_f1r(file_path)


