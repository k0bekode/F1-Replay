"""Small drawing helpers shared only by Driver View components."""

from __future__ import annotations

import pygame


# 
# - car_stage.py ("from f1_replay.ui.components.driver_view.primitives import MUTED")
# - last_lap_card.py ("from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE, panel, value")
# - replay_footer.py ("from f1_replay.ui.components.driver_view.primitives import MUTED")
# - rival_panel.py ("from f1_replay.ui.components.driver_view.primitives import (")
# - sector_times_card.py ("from f1_replay.ui.components.driver_view.primitives import GREEN, MUTED, RED, WHITE, panel")
# - session_details.py ("from f1_replay.ui.components.driver_view.primitives import LINE, MUTED, WHITE, fit_text")
# - session_rail.py ("from f1_replay.ui.components.driver_view.primitives import panel")
# - speed_card.py ("from f1_replay.ui.components.driver_view.primitives import (")
# - telemetry_rail.py ("from f1_replay.ui.components.driver_view.primitives import (")
# - trend_graph.py ("from f1_replay.ui.components.driver_view.primitives import (")
# - tyre_compound_card.py ("from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE, panel")
# - tyre_life_panel.py ("from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE, panel, value")
# - weather_panel.py ("from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE")


WHITE = (239, 239, 242)
MUTED = (185, 177, 174)
LINE = (44, 47, 53)
PANEL = (4, 9, 14)
RED = (236, 22, 31)
GREEN = (0, 225, 55)


def panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    radius: int = 10,
    *,
    border: bool = True,
) -> None:
    pygame.draw.rect(surface, PANEL, rect, border_radius=radius)
    if border:
        pygame.draw.rect(surface, LINE, rect, 1, border_radius=radius)


def fit_text(font: pygame.font.Font, text: str, width: int) -> str:
    if font.size(text)[0] <= width:
        return text
    suffix = "…"
    while text and font.size(text + suffix)[0] > width:
        text = text[:-1]
    return text + suffix if text else ""


def value(value: object | None, suffix: str = "") -> str:
    return "--" if value is None else f"{value}{suffix}"
