"""Race and circuit metadata shown in the Driver View side rail."""

from __future__ import annotations

import pygame

from f1_replay.models.driver_view import SessionState
from f1_replay.ui.components.driver_view.primitives import LINE, MUTED, WHITE, fit_text
from f1_replay.ui.replay_theme import FontBook


# 
# - session_rail.py ("from f1_replay.ui.components.driver_view.session_details import SessionDetails")


class SessionDetails:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()

    def draw(self, surface, rect, session: SessionState, scale=1.0) -> None:
        x, y = rect.x, rect.y
        for label, text in (
            ("RACE", session.race_name),
            ("CIRCUIT", session.circuit_name),
            ("SESSION", session.session_type),
            ("DATE / TIME", session.date_time),
        ):
            surface.blit(
                self.fonts.get(round(9 * scale)).render(label, True, MUTED), (x, y)
            )
            font = self.fonts.get(round(13 * scale))
            surface.blit(
                font.render(fit_text(font, text, rect.width), True, WHITE),
                (x, y + round(18 * scale)),
            )
            y += round(58 * scale)
            pygame.draw.line(
                surface,
                LINE,
                (x, y - round(8 * scale)),
                (rect.right, y - round(8 * scale)),
            )
