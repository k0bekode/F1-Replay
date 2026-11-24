"""Load selected-race lap and weather details from the handmade JSON data."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

from f1_replay.importers.race_catalog import RaceSummary


# 
# - race_details.py ("from f1_replay.importers.race_details import (")
# - random_race.py ("from f1_replay.importers.race_details import (")


class RaceDetailsLoadError(RuntimeError):
    """Raised when the local race-details data cannot be read."""


@dataclass(frozen=True)
class RaceSessionDetails:
    total_laps: int | None
    weather_summary: str | None


class HandmadeRaceDetailsProvider:
    """Retrieve lap and weather values from ``data/handmade/track data.json``."""

    RELATIVE_DATA_PATH = Path("data") / "handmade" / "track data.json"

    def __init__(self, data_path: str | Path | None = None) -> None:
        self.data_path = Path(data_path) if data_path is not None else None

    def details_for(self, race: RaceSummary) -> RaceSessionDetails:
        records = self._load_records()
        for record in records:
            if not isinstance(record, dict):
                continue
            if (
                self._normalise_integer(record.get("year")) == race.season
                and self._normalise_integer(record.get("round")) == race.round_number
            ):
                return RaceSessionDetails(
                    total_laps=self._normalise_laps(record.get("laps")),
                    weather_summary=self._normalise_weather(record.get("weather")),
                )
        return RaceSessionDetails(total_laps=None, weather_summary=None)

    def _load_records(self) -> list[object]:
        data_path = self.data_path or self._find_data_path()
        try:
            with data_path.open(encoding="utf-8") as data_file:
                records = json.load(data_file)
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise RaceDetailsLoadError(
                f"Race details could not be loaded from {data_path}"
            ) from error
        if not isinstance(records, list):
            raise RaceDetailsLoadError(f"Race details must be a JSON list: {data_path}")
        return records

    @classmethod
    def _find_data_path(cls) -> Path:
        bundle_directory = getattr(sys, "_MEIPASS", None)
        if bundle_directory:
            candidate = Path(bundle_directory) / cls.RELATIVE_DATA_PATH
            if candidate.is_file():
                return candidate
        for parent in Path(__file__).resolve().parents:
            candidate = parent / cls.RELATIVE_DATA_PATH
            if candidate.is_file():
                return candidate
        raise RaceDetailsLoadError(
            f"Unable to locate {cls.RELATIVE_DATA_PATH.as_posix()}"
        )

    @staticmethod
    def _normalise_integer(value: object) -> int | None:
        if isinstance(value, bool):
            return None
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return None

    @classmethod
    def _normalise_laps(cls, value: object) -> int | None:
        laps = cls._normalise_integer(value)
        return laps if laps is not None and laps > 0 else None

    @staticmethod
    def _normalise_weather(value: object) -> str | None:
        if not isinstance(value, str):
            return None
        weather = value.strip()
        return weather or None
