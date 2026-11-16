"""Last-lap card for Driver View."""

from __future__ import annotations

from f1_replay.models.driver_view import SessionState
from f1_replay.ui.components.driver_view.primitives import MUTED, WHITE, panel, value
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.last_lap_card import LastLapCard")


class LastLapCard:
    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()

    def draw(self, surface, rect, session: SessionState, scale=1.0) -> None:
        panel(surface, rect, border=False)
        title = self.fonts.get(round(12 * scale)).render("LAST LAP", True, MUTED)
        surface.blit(
            title, title.get_rect(midtop=(rect.centerx, rect.y + round(14 * scale)))
        )
        colour = self._lap_colour(session)
        lap = self.fonts.get(round(30 * scale)).render(
            value(session.last_lap), True, colour
        )
        surface.blit(
            lap, lap.get_rect(midtop=(rect.centerx, rect.y + round(55 * scale)))
        )
        delta = self.fonts.get(round(14 * scale)).render(
            value(session.last_lap_delta), True, colour
        )
        surface.blit(
            delta, delta.get_rect(midtop=(rect.centerx, rect.y + round(86 * scale)))
        )

    @staticmethod
    def _lap_colour(session: SessionState) -> tuple[int, int, int]:
        if session.last_lap_is_fastest:
            return (200, 97, 255)
        if session.last_lap_is_personal_best:
            return (0, 225, 55)
        try:
            difference = float(session.last_lap_delta or "")
        except ValueError:
            return MUTED
        if abs(difference) < 0.0005:
            return WHITE
        return (255, 218, 0)
