"""Resolve production UI assets without depending on the current directory."""

from functools import cache
from pathlib import Path
import sys


# 
# - back_button.py ("from f1_replay.ui.assets import resolve_asset")
# - classification_table.py ("from f1_replay.ui.assets import resolve_asset")
# - controls.py ("from f1_replay.ui.assets import resolve_asset")
# - country_flags.py ("from f1_replay.ui.assets import resolve_asset")
# - driver_numbers.py ("from f1_replay.ui.assets import resolve_asset")
# - driver_view_adapter.py ("from f1_replay.ui.assets import resolve_asset")
# - image_cache.py ("from f1_replay.ui.assets import resolve_asset")
# - main_menu.py ("from f1_replay.ui.assets import resolve_asset")
# - menu.py ("from f1_replay.ui.assets import resolve_asset")
# - podium.py ("from f1_replay.ui.assets import resolve_asset")
# - race_details.py ("from f1_replay.ui.assets import resolve_asset")
# - replay_loading.py ("from f1_replay.ui.assets import resolve_asset")
# - replay_pause.py ("from f1_replay.ui.assets import resolve_asset")
# - replay_pause_context.py ("from f1_replay.ui.assets import resolve_asset")
# - replay_ready.py ("from f1_replay.ui.assets import resolve_asset")
# - replay_theme.py ("from f1_replay.ui.assets import resolve_asset")
# - rival_panel.py ("from f1_replay.ui.assets import resolve_asset")
# - selected_driver_summary.py ("from f1_replay.ui.assets import resolve_asset")
# - session_information.py ("from f1_replay.ui.assets import resolve_asset")
# - settings.py ("from f1_replay.ui.assets import resolve_asset")
# - start_menu.py ("from f1_replay.ui.assets import resolve_asset")
# - start_race_popup.py ("from f1_replay.ui.assets import resolve_asset")
# - telemetry_rail.py ("from f1_replay.ui.assets import resolve_asset")
# - timing_tower.py ("from f1_replay.ui.assets import resolve_asset")
# - timing_tower_driver_badge.py ("from f1_replay.ui.assets import resolve_asset")
# - timing_tower_position_marker.py ("from f1_replay.ui.assets import resolve_asset")
# - tyre_compound_card.py ("from f1_replay.ui.assets import resolve_asset")
# - weather_panel.py ("from f1_replay.ui.assets import resolve_asset")
# - window_config.py ("from f1_replay.ui.assets import resolve_asset")


@cache
def resolve_asset(relative_path: str | Path) -> Path:
    """Return an existing asset path from the repository-level assets folder."""
    requested = Path(relative_path)
    if requested.is_absolute():
        if requested.is_file():
            return requested
        raise FileNotFoundError(f"UI asset does not exist: {requested}")

    bundle_directory = getattr(sys, "_MEIPASS", None)
    if bundle_directory:
        candidate = Path(bundle_directory) / "assets" / requested
        if candidate.is_file():
            return candidate
        candidate = Path(bundle_directory) / requested
        if candidate.is_file():
            return candidate

    for parent in Path(__file__).resolve().parents:
        candidate = parent / "assets" / requested
        if candidate.is_file():
            return candidate

    raise FileNotFoundError(f"Unable to locate UI asset: {requested}")
