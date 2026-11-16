from pathlib import Path

from f1_replay.ui.app_settings import AppSettings


def test_app_settings_save_and_load_round_trip(tmp_path: Path) -> None:
    settings_path = tmp_path / "settings.json"
    project_folder = tmp_path / "project"
    settings = AppSettings(
        project_folder=project_folder,
        fullscreen=True,
        video_background=False,
    )

    settings.save(settings_path)
    loaded = AppSettings.load(settings_path)

    assert loaded == settings


def test_app_settings_load_returns_defaults_for_missing_file(tmp_path: Path) -> None:
    loaded = AppSettings.load(tmp_path / "missing.json")

    assert loaded == AppSettings()

