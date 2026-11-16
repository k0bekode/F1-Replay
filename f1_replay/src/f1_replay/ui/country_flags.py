"""Single source of truth for country flag assets used by the UI."""

from pathlib import Path
from typing import ClassVar

from f1_replay.ui.assets import resolve_asset


# 
# - race_details.py ("from f1_replay.ui.country_flags import CountryFlags")
# - replay_pause.py ("from f1_replay.ui.country_flags import CountryFlags")
# - start_menu.py ("from f1_replay.ui.country_flags import CountryFlags")


class CountryFlags:
    """Resolve country names to SVG files in ``assets/flags/countries``."""

    ALIASES: ClassVar[dict[str, str]] = {
        "great britain": "United Kingdom",
        "uk": "United Kingdom",
        "uae": "United Arab Emirates",
        "usa": "United States",
        "united states of america": "United States",
    }

    @classmethod
    def asset_for(cls, country: str) -> Path | None:
        cleaned = country.strip()
        filename = cls.ALIASES.get(cleaned.casefold(), cleaned)
        try:
            return resolve_asset(Path("flags") / "countries" / f"{filename}.svg")
        except FileNotFoundError:
            return None
