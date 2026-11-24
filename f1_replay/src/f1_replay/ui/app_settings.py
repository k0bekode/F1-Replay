"""Persistent local UI preferences for F1 Replay."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path


# 
# - app.py ("from f1_replay.ui.app_settings import AppSettings")
# - race_details.py ("from f1_replay.ui.app_settings import AppSettings")
# - random_race.py ("from f1_replay.ui.app_settings import AppSettings")
# - recent_sessions.py ("from f1_replay.ui.app_settings import AppSettings")
# - replay_loading.py ("from f1_replay.ui.app_settings import AppSettings")
# - settings.py ("from f1_replay.ui.app_settings import AppSettings")
# - start_menu.py ("from f1_replay.ui.app_settings import AppSettings")


def default_settings_path() -> Path:
    """Return the per-user settings path for lightweight app preferences."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "F1Replay" / "settings.json"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "F1Replay" / "settings.json"
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "F1Replay" / "settings.json"


@dataclass
class AppSettings:
    """Settings that are safe to persist outside PostgreSQL."""

    project_folder: Path | None = None
    fullscreen: bool = False
    video_background: bool = True

    @classmethod
    def load(cls, path: str | Path | None = None) -> AppSettings:
        target_path = default_settings_path() if path is None else Path(path)
        if not target_path.exists():
            return cls()

        try:
            data = json.loads(target_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()

        if not isinstance(data, dict):
            return cls()

        project_folder = data.get("project_folder")
        return cls(
            project_folder=Path(project_folder) if project_folder else None,
            fullscreen=bool(data.get("fullscreen", False)),
            video_background=bool(data.get("video_background", True)),
        )

    def save(self, path: str | Path | None = None) -> None:
        target_path = default_settings_path() if path is None else Path(path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "project_folder": str(self.project_folder) if self.project_folder else None,
            "fullscreen": self.fullscreen,
            "video_background": self.video_background,
        }
        target_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
