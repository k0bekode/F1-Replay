"""Shared visual constants and font caching for replay-page components."""

from __future__ import annotations

from pathlib import Path

import pygame

from f1_replay.ui.assets import resolve_asset


# 
# - car_stage.py ("from f1_replay.ui.replay_theme import FontBook")
# - circuit_renderer.py ("from f1_replay.ui.replay_theme import FontBook")
# - classification_table.py ("from f1_replay.ui.replay_theme import BORDER, PRIMARY_TEXT, SECONDARY_TEXT, FontBook")
# - controls.py ("from f1_replay.ui.replay_theme import (")
# - driver_marker_callout.py ("from f1_replay.ui.replay_theme import PRIMARY_TEXT, FontBook")
# - driver_view.py ("from f1_replay.ui.replay_theme import FontBook")
# - header.py ("from f1_replay.ui.replay_theme import ACCENT_RED, PRIMARY_TEXT, FontBook")
# - hero.py ("from f1_replay.ui.replay_theme import FontBook")
# - last_lap_card.py ("from f1_replay.ui.replay_theme import FontBook")
# - menu.py ("from f1_replay.ui.replay_theme import FontBook")
# - podium.py ("from f1_replay.ui.replay_theme import BORDER, PRIMARY_TEXT, FontBook")
# - race_replay.py ("from f1_replay.ui.replay_theme import BACKGROUND, FontBook")
# - replay_footer.py ("from f1_replay.ui.replay_theme import FontBook")
# - replay_pause.py ("from f1_replay.ui.replay_theme import FontBook")
# - replay_results.py ("from f1_replay.ui.replay_theme import BORDER, FontBook")
# - replay_transition.py ("from f1_replay.ui.replay_theme import ACCENT_RED, BORDER, PRIMARY_TEXT, SECONDARY_TEXT, FontBook")
# - result_actions.py ("from f1_replay.ui.replay_theme import ACCENT_RED, BORDER, PANEL_ALT, PRIMARY_TEXT, FontBook")
# - result_statistics.py ("from f1_replay.ui.replay_theme import BORDER, PRIMARY_TEXT, SECONDARY_TEXT, FontBook")
# - rival_panel.py ("from f1_replay.ui.replay_theme import FontBook")
# - sector_times_card.py ("from f1_replay.ui.replay_theme import FontBook")
# - selected_driver_summary.py ("from f1_replay.ui.replay_theme import FontBook")
# - session_details.py ("from f1_replay.ui.replay_theme import FontBook")
# - session_information.py ("from f1_replay.ui.replay_theme import (")
# - session_rail.py ("from f1_replay.ui.replay_theme import FontBook")
# - speed_card.py ("from f1_replay.ui.replay_theme import FontBook")
# - telemetry_rail.py ("from f1_replay.ui.replay_theme import FontBook")
# - timing_tower.py ("from f1_replay.ui.replay_theme import FontBook")
# - timing_tower_driver_badge.py ("from f1_replay.ui.replay_theme import FontBook")
# - timing_tower_position_marker.py ("from f1_replay.ui.replay_theme import FontBook")
# - timing_tower_race_status.py ("from f1_replay.ui.replay_theme import FontBook")
# - track_viewport.py ("from f1_replay.ui.replay_theme import (")
# - trend_graph.py ("from f1_replay.ui.replay_theme import FontBook")
# - tyre_compound_card.py ("from f1_replay.ui.replay_theme import FontBook")
# - tyre_life_panel.py ("from f1_replay.ui.replay_theme import FontBook")
# - weather_panel.py ("from f1_replay.ui.replay_theme import FontBook")


BACKGROUND = (3, 5, 9)
PANEL = (10, 12, 17)
PANEL_ALT = (16, 18, 24)
BORDER = (52, 55, 63)
PRIMARY_TEXT = (247, 248, 250)
SECONDARY_TEXT = (158, 163, 173)
MUTED_TEXT = (103, 108, 119)
ACCENT_RED = (237, 28, 36)
SUCCESS_GREEN = (36, 205, 104)
WARNING_YELLOW = (255, 204, 0)


def default_font_path() -> Path:
    return resolve_asset(Path("fonts") / "Formula1 Display-Regular.ttf")


class FontBook:
    """Cache scaled Pygame fonts so components do not recreate them per frame."""

    def __init__(self, font_path: str | Path | None = None) -> None:
        self.font_path = Path(font_path) if font_path else default_font_path()
        self._fonts: dict[int, pygame.font.Font] = {}

    def get(self, size: int) -> pygame.font.Font:
        size = max(8, int(size))
        if size not in self._fonts:
            self._fonts[size] = pygame.font.Font(str(self.font_path), size)
        return self._fonts[size]
