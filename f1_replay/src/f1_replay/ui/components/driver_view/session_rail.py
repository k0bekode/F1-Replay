"""Layout-only composition of Driver View session-side components."""

from __future__ import annotations

import pygame

from f1_replay.models.driver_view import DriverContextKind, SessionState, TyreState
from f1_replay.ui.components.driver_view.primitives import panel
from f1_replay.ui.components.driver_view.rival_panel import RivalPanel
from f1_replay.ui.components.driver_view.session_details import SessionDetails
from f1_replay.ui.components.driver_view.tyre_life_panel import TyreLifePanel
from f1_replay.ui.components.driver_view.weather_panel import WeatherPanel
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.session_rail import DriverSessionRail")


class DriverSessionRail:
    def __init__(self, fonts: FontBook | None = None) -> None:
        fonts = fonts or FontBook()
        self.session_details = SessionDetails(fonts)
        self.weather = WeatherPanel(fonts)
        self.rival = RivalPanel(fonts)
        self.tyre_life = TyreLifePanel(fonts)

    def draw(self, surface, rect, session: SessionState, tyre: TyreState, scale=1.0):
        panel(surface, rect, border=False)
        padding = round(16 * scale)
        details = pygame.Rect(
            rect.x + padding,
            rect.y + round(14 * scale),
            rect.width - padding * 2,
            round(4 * 58 * scale),
        )
        self.session_details.draw(surface, details, session, scale)
        weather_rect, rival_rect, tyre_rect = self.section_rects(rect, scale)
        self.weather.draw(surface, weather_rect, session, scale)
        self.rival.draw(
            surface,
            rival_rect,
            session.rival,
            session.driver_context,
            session.qualifying,
            scale,
        )
        self.tyre_life.draw(surface, tyre_rect, tyre, scale)

    @staticmethod
    def section_rects(rect: pygame.Rect, scale: float = 1.0):
        x = rect.x + round(16 * scale)
        width = rect.width - round(32 * scale)
        y = rect.y + round((14 + 4 * 58) * scale)
        weather = pygame.Rect(x, y, width, round(150 * scale))
        rival = pygame.Rect(
            x, weather.bottom + round(10 * scale), width, round(124 * scale)
        )
        tyre_top = rival.bottom + round(10 * scale)
        tyre = pygame.Rect(
            x,
            tyre_top,
            width,
            max(1, rect.bottom - round(14 * scale) - tyre_top),
        )
        return weather, rival, tyre

    def hit_test_rival(self, point, rect, session, scale=1.0) -> str | None:
        rival_rect = self.section_rects(rect, scale)[1]
        return (
            session.rival.code
            if session.driver_context.kind is DriverContextKind.RIVAL
            and (not session.qualifying.enabled or session.qualifying.traffic_relevant)
            and rival_rect.collidepoint(point)
            else None
        )
