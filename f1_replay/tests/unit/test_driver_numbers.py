from f1_replay.timing.driver_numbers import driver_number_for


def test_supplied_table_resolves_season_specific_champion_numbers() -> None:
    assert driver_number_for(2026, "Lando Norris", "McLaren", "4") == "1"
    assert driver_number_for(2026, "Max Verstappen", "Red Bull Racing", "1") == "3"
    assert driver_number_for(2024, "Max Verstappen", "Red Bull Racing", "33") == "1"


def test_supplied_table_uses_team_for_substitute_numbers() -> None:
    assert driver_number_for(2024, "Oliver Bearman", "Ferrari") == "38"
    assert driver_number_for(2024, "Oliver Bearman", "Haas") == "50"


def test_lookup_normalises_accents_and_never_uses_position_as_fallback() -> None:
    assert driver_number_for(2018, "Kimi Raikkonen", "Ferrari") == "7"
    assert driver_number_for(2026, "Unknown Driver", "Unknown Team", "P4") == ""
