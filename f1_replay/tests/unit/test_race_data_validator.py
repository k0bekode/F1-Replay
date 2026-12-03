import pytest

from f1_replay.models import Circuit, ReplaySample
from f1_replay.validation import validate_race_samples


@pytest.fixture
def circuit() -> Circuit:
    return Circuit("silverstone", "Silverstone", "United Kingdom", 0, 1000, 0, 1000, 12)


def test_valid_samples_are_accepted(circuit: Circuit) -> None:
    samples = [
        make_sample("VER", 1, 0.0, 100.0, 200.0, 0.0, 1),
        make_sample("VER", 1, 1.0, 110.0, 210.0, 150.0, 1),
        make_sample("HAM", 1, 0.0, 120.0, 220.0, 0.0, 2),
    ]

    result = validate_race_samples(samples, circuit, driver_count=2)

    assert result.is_valid, result.error_message


def test_boundary_values_are_accepted(circuit: Circuit) -> None:
    samples = [
        make_sample("VER", 1, 0.0, 0.0, 0.0, 0.0, 1),
        make_sample("HAM", 1, 0.0, 1000.0, 1000.0, 0.0, 2),
    ]

    result = validate_race_samples(samples, circuit, driver_count=2)

    assert result.is_valid, result.error_message


def test_invalid_sample_reports_field_value_and_location(circuit: Circuit) -> None:
    samples = [
        make_sample("", 0, -1.0, 1001.0, 200.0, -5.0, 3),
    ]

    result = validate_race_samples(samples, circuit, driver_count=2)

    assert not result.is_valid
    assert "sample 1" in result.error_message
    assert "driver_id" in result.error_message
    assert "speed_kmh=-5.0" in result.error_message
    assert "race_position=3" in result.error_message


def test_descending_timestamps_per_driver_are_rejected(circuit: Circuit) -> None:
    samples = [
        make_sample("VER", 1, 5.0, 100.0, 200.0, 150.0, 1),
        make_sample("VER", 1, 4.0, 120.0, 220.0, 151.0, 1),
    ]

    result = validate_race_samples(samples, circuit, driver_count=1)

    assert not result.is_valid
    assert "ascending order" in result.error_message


def test_equal_timestamps_across_drivers_are_accepted(circuit: Circuit) -> None:
    samples = [
        make_sample("VER", 1, 1.0, 100.0, 200.0, 150.0, 1),
        make_sample("HAM", 1, 1.0, 110.0, 210.0, 150.0, 2),
    ]

    assert validate_race_samples(samples, circuit, driver_count=2).is_valid


def make_sample(
    driver_id: str,
    lap_number: int,
    replay_timestamp: float,
    x_coordinate: float,
    y_coordinate: float,
    speed_kmh: float,
    race_position: int,
) -> ReplaySample:
    return ReplaySample(
        sample_id=f"{driver_id}-{replay_timestamp}",
        race_entry_id=f"entry-{driver_id}",
        driver_id=driver_id,
        driver_code=driver_id,
        lap_number=lap_number,
        replay_timestamp=replay_timestamp,
        x_coordinate=x_coordinate,
        y_coordinate=y_coordinate,
        speed_kmh=speed_kmh,
        race_position=race_position,
    )
