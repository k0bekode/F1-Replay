from datetime import date

import pytest

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.random_race import RandomRaceSection
from f1_replay.ui.screens.recent_sessions import RecentSessionsSection


def _race(name: str, round_number: int) -> RaceSummary:
    return RaceSummary(
        season=2024,
        round_number=round_number,
        event_name=name,
        event_date=date(2024, 3, 2),
        country="Bahrain",
        location="Sakhir",
    )


def test_random_race_section_selects_the_picker_index() -> None:
    races = [_race("First Grand Prix", 1), _race("Second Grand Prix", 2)]
    section = RandomRaceSection(app_settings=AppSettings(), choose_index=lambda race_count: race_count - 1)

    assert section.choose(races) == (1, races[1])


def test_random_race_section_handles_an_empty_schedule() -> None:
    assert RandomRaceSection(app_settings=AppSettings()).choose([]) is None


def test_random_race_section_rejects_an_invalid_picker_index() -> None:
    section = RandomRaceSection(app_settings=AppSettings(), choose_index=lambda _race_count: 2)

    with pytest.raises(ValueError, match="outside the available races"):
        section.choose([_race("Only Grand Prix", 1)])


def test_random_race_section_chooses_a_supported_season() -> None:
    section = RandomRaceSection(app_settings=AppSettings(), choose_index=lambda season_count: season_count - 1)

    assert section.choose_season(2018, 2024) == 2024


def test_random_race_section_rejects_an_invalid_season_range() -> None:
    with pytest.raises(ValueError, match="must not exceed"):
        RandomRaceSection(app_settings=AppSettings()).choose_season(2024, 2018)


def test_random_race_alternatives_are_unique_and_exclude_featured() -> None:
    races = [_race(f"Race {index}", index) for index in range(1, 7)]

    alternatives = RandomRaceSection.alternatives(races, selected_index=2)

    assert len(alternatives) == 3
    assert len(set(alternatives)) == 3
    assert 2 not in alternatives


def test_random_race_alternatives_reject_negative_count() -> None:
    with pytest.raises(ValueError, match="at least 0"):
        RandomRaceSection.alternatives([_race("Race", 1)], 0, count=-1)


def test_recent_sessions_section_provides_its_empty_state() -> None:
    section = RecentSessionsSection()

    assert section.activation_message() == "No saved replay sessions yet."
