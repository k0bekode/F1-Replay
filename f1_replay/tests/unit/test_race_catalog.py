from datetime import date

import pytest

from f1_replay.importers.race_catalog import (
    FastF1RaceCatalog,
    RaceCatalogError,
)


class FakeSchedule:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self.rows = rows

    def iterrows(self):
        return iter(enumerate(self.rows))


def test_catalog_converts_fastf1_schedule(monkeypatch: pytest.MonkeyPatch) -> None:
    schedule = FakeSchedule(
        [
            {
                "RoundNumber": 0,
                "EventName": "Pre-Season Testing",
                "EventDate": date(2024, 2, 23),
                "Country": "Bahrain",
                "Location": "Sakhir",
            },
            {
                "RoundNumber": 1,
                "EventName": "Bahrain Grand Prix",
                "EventDate": date(2024, 3, 2),
                "Country": "Bahrain",
                "Location": "Sakhir",
                "EventFormat": "conventional",
                "Session1": "Practice 1",
                "Session2": "Practice 2",
                "Session3": "Practice 3",
                "Session4": "Qualifying",
                "Session5": "Race",
            },
        ]
    )
    monkeypatch.setattr(
        "f1_replay.importers.race_catalog.fastf1.get_event_schedule",
        lambda season, include_testing: schedule,
    )

    races = FastF1RaceCatalog().races_for_season(2024)

    assert len(races) == 1
    assert races[0].round_number == 1
    assert races[0].event_name == "Bahrain Grand Prix"
    assert races[0].display_date == "02 Mar 2024"
    assert races[0].event_format == "conventional"
    assert races[0].session_names == (
        "Practice 1",
        "Practice 2",
        "Practice 3",
        "Qualifying",
        "Race",
    )


def test_catalog_preserves_sprint_sessions_and_ignores_blank_slots(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    schedule = FakeSchedule(
        [
            {
                "RoundNumber": 6,
                "EventName": "Miami Grand Prix",
                "EventDate": date(2024, 5, 5),
                "Country": "United States",
                "Location": "Miami",
                "EventFormat": "sprint_qualifying",
                "Session1": "Practice 1",
                "Session2": "Sprint Qualifying",
                "Session3": "Sprint",
                "Session4": "Qualifying",
                "Session5": "Race",
            }
        ]
    )
    monkeypatch.setattr(
        "f1_replay.importers.race_catalog.fastf1.get_event_schedule",
        lambda season, include_testing: schedule,
    )

    selected = FastF1RaceCatalog().races_for_season(2024)[0]

    assert selected.event_format == "sprint_qualifying"
    assert selected.session_names[-3:] == ("Sprint", "Qualifying", "Race")


def test_catalog_wraps_fastf1_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args, **_kwargs):
        raise ConnectionError("offline")

    monkeypatch.setattr(
        "f1_replay.importers.race_catalog.fastf1.get_event_schedule",
        fail,
    )

    with pytest.raises(RaceCatalogError, match="could not load"):
        FastF1RaceCatalog().races_for_season(2024)


@pytest.mark.parametrize("season", [1949, 9999])
def test_catalog_rejects_unsupported_season(season: int) -> None:
    with pytest.raises(ValueError, match="outside"):
        FastF1RaceCatalog().races_for_season(season)
