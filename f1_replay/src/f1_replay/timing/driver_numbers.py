"""Season- and team-aware Formula 1 driver-number lookup."""

from __future__ import annotations

import csv
import unicodedata
from functools import lru_cache
from pathlib import Path

from f1_replay.ui.assets import resolve_asset


# 
# - driver_view_adapter.py ("from f1_replay.timing.driver_numbers import driver_number_for")
# - page_controller.py ("from f1_replay.timing.driver_numbers import driver_number_for")
# - result_builder.py ("from f1_replay.timing.driver_numbers import driver_number_for")


DRIVER_NUMBER_DATA = Path("data") / "f1 driver number data.csv"


def _normalise(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    plain = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join(plain.casefold().replace("-", " ").split())


class DriverNumberRegistry:
    """Read the supplied historical number table and resolve one exact entry."""

    def __init__(self, path: Path) -> None:
        self._entries: dict[tuple[int, str, str], str] = {}
        self._by_driver: dict[tuple[int, str], set[str]] = {}
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                try:
                    season = int(row.get("season", ""))
                except (TypeError, ValueError):
                    continue
                driver = _normalise(row.get("driver", ""))
                team = _normalise(row.get("team", ""))
                number = (row.get("driver_number_at_time") or "").strip()
                if not driver or not team or not number.isdigit():
                    continue
                self._entries[(season, driver, team)] = number
                self._by_driver.setdefault((season, driver), set()).add(number)

    def number_for(self, season: int, driver_name: str, team_name: str) -> str | None:
        driver = _normalise(driver_name)
        team = _normalise(team_name)
        exact = self._entries.get((season, driver, team))
        if exact is not None:
            return exact
        team_matches = {
            number
            for (
                entry_season,
                entry_driver,
                entry_team,
            ), number in self._entries.items()
            if entry_season == season
            and entry_driver == driver
            and (entry_team in team or team in entry_team)
        }
        if len(team_matches) == 1:
            return next(iter(team_matches))
        driver_numbers = self._by_driver.get((season, driver), set())
        return next(iter(driver_numbers)) if len(driver_numbers) == 1 else None


@lru_cache(maxsize=1)
def production_driver_numbers() -> DriverNumberRegistry:
    return DriverNumberRegistry(resolve_asset(DRIVER_NUMBER_DATA))


def driver_number_for(
    season: int,
    driver_name: str,
    team_name: str,
    source_number: str = "",
) -> str:
    """Prefer the supplied table, retaining only a real source number as fallback."""

    resolved = production_driver_numbers().number_for(season, driver_name, team_name)
    if resolved is not None:
        return resolved
    fallback = source_number.strip()
    return fallback if fallback.isdigit() else ""
