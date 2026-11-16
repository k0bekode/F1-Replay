"""Race schedule records loaded from FastF1."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import fastf1

from f1_replay.importers.fastf1_access import AUTH_HELP, configure_cache, is_auth_error


# 
# - race_details.py ("from f1_replay.importers.race_catalog import RaceSummary")
# - race_details.py ("from f1_replay.importers.race_catalog import RaceSummary")
# - race_details_data.py ("from f1_replay.importers.race_catalog import RaceSummary")
# - random_race.py ("from f1_replay.importers.race_catalog import RaceSummary")
# - saved_race_catalog.py ("from f1_replay.importers.race_catalog import RaceSummary, RaceCatalogError")
# - session_planner.py ("from f1_replay.importers.race_catalog import RaceSummary")
# - start_menu.py ("from f1_replay.importers.race_catalog import (")


class RaceCatalogError(RuntimeError):
    """Raised when a race schedule cannot be loaded."""


@dataclass(frozen=True)
class RaceSummary:
    """The schedule information needed by the Start menu."""

    season: int
    round_number: int
    event_name: str
    event_date: date
    country: str
    location: str
    event_format: str | None = None
    session_names: tuple[str, ...] = ()

    @property
    def display_date(self) -> str:
        return self.event_date.strftime("%d %b %Y")


class FastF1RaceCatalog:
    """Load Formula 1 event schedules through FastF1."""

    def __init__(self, cache_directory: str | Path | None = None) -> None:
        self.cache_directory = (
            Path(cache_directory) if cache_directory is not None else None
        )
        self._cache_enabled = False

    def races_for_season(self, season: int) -> list[RaceSummary]:
        if isinstance(season, bool) or not isinstance(season, int):
            raise TypeError("season must be an integer")
        if not 1950 <= season <= datetime.now(UTC).year + 1:
            raise ValueError("season is outside the supported Formula 1 range")

        self._enable_cache()
        try:
            schedule = fastf1.get_event_schedule(season, include_testing=False)
        except Exception as error:
            if is_auth_error(error):
                raise RaceCatalogError(
                    f"FastF1 needs an F1 account sign-in. {AUTH_HELP}"
                ) from error
            raise RaceCatalogError(
                f"FastF1 could not load the {season} race schedule"
            ) from error

        races: list[RaceSummary] = []
        try:
            for _, event in schedule.iterrows():
                round_number = int(event["RoundNumber"])
                if round_number < 1:
                    continue
                event_date = event["EventDate"]
                if hasattr(event_date, "date"):
                    event_date = event_date.date()
                races.append(
                    RaceSummary(
                        season=season,
                        round_number=round_number,
                        event_name=str(event["EventName"]),
                        event_date=event_date,
                        country=str(event["Country"]),
                        location=str(event["Location"]),
                        event_format=self._optional_text(event.get("EventFormat")),
                        session_names=self._session_names(event),
                    )
                )
        except (KeyError, TypeError, ValueError) as error:
            raise RaceCatalogError(
                "FastF1 returned an unexpected schedule format"
            ) from error

        if not races:
            raise RaceCatalogError(f"No Formula 1 races were found for {season}")
        return races

    @classmethod
    def _session_names(cls, event: object) -> tuple[str, ...]:
        """Return the real ordered sessions while ignoring blank/NaN slots."""
        names: list[str] = []
        for number in range(1, 6):
            getter = getattr(event, "get", None)
            value = getter(f"Session{number}") if getter is not None else None
            text = cls._optional_text(value)
            names.append(text or "")
        return tuple(names) if any(names) else ()

    @staticmethod
    def _optional_text(value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.casefold() in {"nan", "nat", "none"}:
            return None
        return text

    def _enable_cache(self) -> None:
        if self.cache_directory is None or self._cache_enabled:
            return
        self.cache_directory.mkdir(parents=True, exist_ok=True)
        try:
            configure_cache(str(self.cache_directory))
        except Exception as error:
            raise RaceCatalogError(
                f"FastF1 cache could not be opened: {self.cache_directory}"
            ) from error
        self._cache_enabled = True
