"""Random-race section state and selection behaviour."""

import random
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from f1_replay.database import DatabaseConfig, database_read_transaction
from f1_replay.database.query_repository import QueryRepository
from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.importers.race_details import (
    HandmadeRaceDetailsProvider,
    RaceDetailsLoadError,
)
from f1_replay.ui.app_settings import AppSettings


# 
# - start_menu.py ("from f1_replay.ui.screens.random_race import RandomRaceMetadata, RandomRaceSection")


@dataclass(frozen=True)
class RandomRaceMetadata:
    lap_count: int | None = None
    weather_summary: str | None = None
    avg_temperature: float | None = None
    state: str = "unavailable"

    @property
    def laps_text(self):
        return str(self.lap_count) if self.lap_count is not None else self.placeholder

    @property
    def weather_text(self):
        if self.weather_summary:
            return self.weather_summary
        if self.avg_temperature is not None:
            return f"{self.avg_temperature:.1f}°C"
        return self.placeholder

    @property
    def placeholder(self):
        return {"loading": "Loading...", "error": "Unavailable (R)"}.get(self.state, "N/A")


class RandomRaceSection:
    """Own the behaviour that is specific to the random-race section."""

    title = "RANDOM RACE"
    subtitle = "Let us pick a race for you from any supported season."
    

    def __init__(
        self,
        app_settings: AppSettings,
        choose_index: Callable[[int], int] | None = None,
    ) -> None:
        self._app_settings = app_settings
        self._choose_index = choose_index or random.randrange
        self._stats_cache = {}
        self._futures = {}
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="random-metadata")
    
    def choose(self, races: Sequence[RaceSummary]) -> tuple[int, RaceSummary] | None:
        """Return a randomly selected race and its index."""
        if not races:
            return None
        index = self._choose_index(len(races))
        if not 0 <= index < len(races):
            raise ValueError("Random race index is outside the available races")
        return index, races[index]

    def choose_season(self, minimum: int, maximum: int) -> int:
        """Return a random season inside the inclusive supported range."""
        if minimum > maximum:
            raise ValueError("minimum season must not exceed maximum season")
        return minimum + self._choose_index(maximum - minimum + 1)
    
    def prepare(self, races):
        """Schedule reads on selection changes, never during rendering."""
        wanted = {(race.season, race.round_number) for race in races}
        for key, future in list(self._futures.items()):
            if key not in wanted and future.cancel():
                del self._futures[key]
                self._stats_cache.pop(key, None)
        for race in races:
            key = (race.season, race.round_number)
            cached = self._stats_cache.get(key)
            if key not in self._futures and (cached is None or cached.state == "error"):
                self._stats_cache[key] = RandomRaceMetadata(state="loading")
                self._futures[key] = self._executor.submit(self._load_metadata, race)

    def update(self):
        for key, future in list(self._futures.items()):
            if future.done():
                try:
                    self._stats_cache[key] = future.result()
                except (OSError, RuntimeError, ValueError, TypeError):
                    self._stats_cache[key] = RandomRaceMetadata(state="error")
                del self._futures[key]

    def close(self):
        self._executor.shutdown(wait=False, cancel_futures=True)

    def get_stats_for(self, race):
        return self._stats_cache.get((race.season, race.round_number), RandomRaceMetadata())

    def _load_metadata(self, race):
        folder = self._app_settings.project_folder
        path = folder / HandmadeRaceDetailsProvider.RELATIVE_DATA_PATH if folder else None
        laps = weather = temperature = None
        failed = False
        try:
            details = HandmadeRaceDetailsProvider(path).details_for(race)
            laps, weather = details.total_laps, details.weather_summary
        except RaceDetailsLoadError:
            failed = True
        if (laps is None or weather is None) and folder is not None:
            config_path = folder / "database" / "connection.json"
            if config_path.is_file():
                try:
                    config = DatabaseConfig.from_file(config_path)
                    with database_read_transaction(config, statement_timeout_ms=5000) as connection:
                        stats = QueryRepository(connection).race_weather(race.season, race.round_number)
                    if stats is not None:
                        laps = laps if laps is not None else stats.lap_count
                        temperature = stats.avg_temperature
                except (OSError, RuntimeError, ValueError, TypeError):
                    failed = True
        return RandomRaceMetadata(laps, weather, temperature, "error" if failed else "ready")

    @staticmethod
    def alternatives(races: Sequence[RaceSummary], selected_index: int, count: int = 3) -> list[int]:
        """Return unique random alternatives that exclude the featured race."""
        if count < 0:
            raise ValueError("count must be at least 0")
        if not 0 <= selected_index < len(races):
            raise ValueError("Selected race index is outside the available races")
        candidates = [index for index in range(len(races)) if index != selected_index]
        return random.sample(candidates, min(count, len(candidates)))
