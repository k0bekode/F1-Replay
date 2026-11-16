from datetime import date

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.random_race import RandomRaceMetadata, RandomRaceSection


def test_local_metadata_works_without_database(tmp_path):
    path = tmp_path / "data" / "handmade"
    path.mkdir(parents=True)
    (path / "track data.json").write_text('[{"year":2024,"round":1,"laps":57,"weather":"Dry"}]')
    section = RandomRaceSection(AppSettings(project_folder=tmp_path))
    race = RaceSummary(2024, 1, "Bahrain", date(2024, 3, 2), "Bahrain", "Sakhir")
    try:
        section.prepare([race])
        assert section.get_stats_for(race).state == "loading"
        section._futures[(2024, 1)].result(timeout=2)
        section.update()
        result = section.get_stats_for(race)
        assert result.laps_text == "57"
        assert result.weather_text == "Dry"
        other = RaceSummary(2024, 2, "Saudi", date(2024, 3, 9), "Saudi Arabia", "Jeddah")
        assert section.get_stats_for(other).lap_count is None
    finally:
        section.close()


def test_partial_metadata_does_not_format_none_as_temperature():
    result = RandomRaceMetadata(lap_count=57, state="error")
    assert result.laps_text == "57"
    assert result.weather_text == "Unavailable (R)"
    assert RandomRaceMetadata(avg_temperature=23.456).weather_text == "23.5°C"


def test_failed_metadata_can_be_retried(tmp_path):
    section = RandomRaceSection(AppSettings(project_folder=tmp_path))
    race = RaceSummary(2024, 1, "Bahrain", date(2024, 3, 2), "Bahrain", "Sakhir")
    try:
        section.prepare([race])
        section._futures[(2024, 1)].result(timeout=2)
        section.update()
        assert section.get_stats_for(race).state == "error"
        path = tmp_path / "data" / "handmade"
        path.mkdir(parents=True)
        (path / "track data.json").write_text('[{"year":2024,"round":1,"laps":57}]')
        section.prepare([race])
        section._futures[(2024, 1)].result(timeout=2)
        section.update()
        assert section.get_stats_for(race).laps_text == "57"
    finally:
        section.close()


def test_database_outage_preserves_local_laps(tmp_path, monkeypatch):
    import f1_replay.ui.screens.random_race as module
    path = tmp_path / "data" / "handmade"
    path.mkdir(parents=True)
    (path / "track data.json").write_text('[{"year":2024,"round":1,"laps":57}]')
    (tmp_path / "database").mkdir()
    (tmp_path / "database" / "connection.json").write_text('{}')
    def unavailable(*args):
        raise OSError("offline")
    monkeypatch.setattr(module.DatabaseConfig, "from_file", unavailable)
    section = RandomRaceSection(AppSettings(project_folder=tmp_path))
    try:
        race = RaceSummary(2024, 1, "Bahrain", date(2024, 3, 2), "Bahrain", "Sakhir")
        result = section._load_metadata(race)
        assert result.laps_text == "57"
        assert result.weather_text == "Unavailable (R)"
    finally:
        section.close()
