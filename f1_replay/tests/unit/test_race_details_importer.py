import json
from datetime import date
from pathlib import Path

import pytest

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.importers.race_details import (
    HandmadeRaceDetailsProvider,
    RaceDetailsLoadError,
)


def race(season: int = 2024, round_number: int = 8) -> RaceSummary:
    return RaceSummary(
        season,
        round_number,
        "Monaco Grand Prix",
        date(season, 5, 26),
        "Monaco",
        "Monte Carlo",
    )


def write_records(path: Path, records: object) -> None:
    path.write_text(json.dumps(records), encoding="utf-8")


def test_provider_matches_year_and_round_from_handmade_json(
    tmp_path: Path,
) -> None:
    data_path = tmp_path / "track data.json"
    write_records(
        data_path,
        [
            {
                "year": 2024,
                "round": 8,
                "grand_prix": "Monaco Grand Prix",
                "laps": 78,
                "weather": "Dry / Sunny / Clear",
            }
        ],
    )

    details = HandmadeRaceDetailsProvider(data_path).details_for(race())

    assert details.total_laps == 78
    assert details.weather_summary == "Dry / Sunny / Clear"


def test_provider_returns_unavailable_values_for_missing_race(
    tmp_path: Path,
) -> None:
    data_path = tmp_path / "track data.json"
    write_records(data_path, [])

    details = HandmadeRaceDetailsProvider(data_path).details_for(race())

    assert details.total_laps is None
    assert details.weather_summary is None


def test_provider_accepts_null_weather_for_future_race(tmp_path: Path) -> None:
    data_path = tmp_path / "track data.json"
    write_records(
        data_path,
        [{"year": 2026, "round": 11, "laps": 70, "weather": None}],
    )

    details = HandmadeRaceDetailsProvider(data_path).details_for(
        race(2026, 11)
    )

    assert details.total_laps == 70
    assert details.weather_summary is None


def test_provider_rejects_non_list_json(tmp_path: Path) -> None:
    data_path = tmp_path / "track data.json"
    write_records(data_path, {"year": 2024})

    with pytest.raises(RaceDetailsLoadError, match="must be a JSON list"):
        HandmadeRaceDetailsProvider(data_path).details_for(race())


def test_default_provider_reads_project_handmade_data() -> None:
    details = HandmadeRaceDetailsProvider().details_for(race())

    assert details.total_laps == 78
    assert details.weather_summary == "Dry / Sunny / Clear"
