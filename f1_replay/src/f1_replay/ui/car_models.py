"""Season-specific car assets; never substitute a different team's chassis."""

from pathlib import Path

from f1_replay.ui.assets import resolve_asset


def car_model_for(team: str, season: int) -> Path | None:
    if season != 2026:
        return None
    name = " ".join(team.casefold().replace("-", " ").split())
    teams = {
        "audi": "audi-r26", "cadillac": "cadillac-mac-26",
        "ferrari": "ferrari-sf-26", "mclaren": "mclaren-mcl40",
        "mercedes": "mercedes-w17", "red bull": "redbull-rb22",
        "redbull": "redbull-rb22",
    }
    for token, asset in teams.items():
        if token in name:
            try:
                return resolve_asset(f"cars/2026/{asset}.glb")
            except FileNotFoundError:
                return None
    return None
