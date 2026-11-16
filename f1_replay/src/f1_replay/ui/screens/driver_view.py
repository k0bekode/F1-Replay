"""Detailed Driver View with shared replay interactions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import pygame

from f1_replay.models.replay_page import SelectedDriverFrame
from f1_replay.ui.components.driver_view.car_stage import DriverCarStage
from f1_replay.ui.components.driver_view.last_lap_card import LastLapCard
from f1_replay.ui.components.driver_view.replay_footer import DriverReplayFooter
from f1_replay.ui.components.driver_view.sector_times_card import SectorTimesCard
from f1_replay.ui.components.driver_view.session_rail import DriverSessionRail
from f1_replay.ui.components.driver_view.speed_card import DriverSpeedCard
from f1_replay.ui.components.driver_view.telemetry_rail import DriverTelemetryRail
from f1_replay.ui.components.driver_view.trend_graph import DriverTrendGraph
from f1_replay.ui.components.driver_view.tyre_compound_card import TyreCompoundCard
from f1_replay.ui.components.race_replay.selected_driver_summary import (
    SelectedDriverSummary,
)
from f1_replay.ui.components.shared_replay_controls import (
    ReplayControlAction,
    ReplayControls,
    ReplaySeekRequest,
)
from f1_replay.ui.replay_theme import FontBook


# 
# - app.py ("from f1_replay.ui.screens.driver_view import (")


class DriverViewAction(str, Enum):
    BACK = "back"
    PAUSE = "pause"
    OPEN_PAUSE_MENU = "open_pause_menu"
    TOGGLE_PLAYBACK = "toggle_playback"
    RESET = "reset"
    STEP_BACK = "step_back"
    STEP_FORWARD = "step_forward"


@dataclass(frozen=True, slots=True)
class DriverViewSeekRequest:
    timestamp: float
    finished: bool = True


@dataclass(frozen=True, slots=True)
class DriverViewSpeedRequest:
    speed: float


@dataclass(frozen=True, slots=True)
class DriverViewSelectRequest:
    driver_code: str


DriverViewEventResult = (
    DriverViewAction
    | DriverViewSeekRequest
    | DriverViewSpeedRequest
    | DriverViewSelectRequest
    | None
)


class DriverViewScreen:
    DESIGN_SIZE = (1672, 941)
    TELEMETRY_RECT = pygame.Rect(13, 15, 274, 772)
    HEADER_RECT = pygame.Rect(309, 15, 969, 98)
    CAR_RECT = pygame.Rect(310, 129, 968, 325)
    TYRE_RECT = pygame.Rect(310, 465, 285, 121)
    SPEED_RECT = pygame.Rect(613, 465, 379, 121)
    LAP_RECT = pygame.Rect(1010, 465, 268, 121)
    GRAPH_RECT = pygame.Rect(310, 600, 968, 194)
    SESSION_RECT = pygame.Rect(1295, 15, 357, 773)
    FOOTER_RECT = pygame.Rect(0, 795, 1672, 146)

    def __init__(
        self,
        frame,
        *,
        fonts: FontBook | None = None,
        replay_controls: ReplayControls | None = None,
        driver_header: SelectedDriverSummary | None = None,
    ):
        self._frame = frame
        fonts = fonts or FontBook()
        self.fonts = fonts
        self.telemetry_rail = DriverTelemetryRail(fonts)
        self.driver_header = driver_header or SelectedDriverSummary(fonts)
        self.car_stage = DriverCarStage(fonts)
        self.tyre_card = TyreCompoundCard(fonts)
        self.speed_card = DriverSpeedCard(fonts)
        self.sector_times_card = SectorTimesCard(fonts)
        self.last_lap_card = LastLapCard(fonts)
        self.trend_graph = DriverTrendGraph(fonts)
        self.session_rail = DriverSessionRail(fonts)
        self.footer = DriverReplayFooter(fonts, replay_controls)

    @property
    def frame(self):
        return self._frame

    def set_frame(self, frame):
        self._frame = frame

    @staticmethod
    def detail_header_rect(replay_header_rect: pygame.Rect) -> pygame.Rect:
        target = pygame.Rect(
            0,
            0,
            max(1, round(replay_header_rect.width * 0.95)),
            max(1, round(replay_header_rect.height * 0.90)),
        )
        target.midtop = replay_header_rect.midtop
        return target

    def prepare(
        self,
        window_size: tuple[int, int],
        header_rect: pygame.Rect | None = None,
    ) -> None:
        """Warm one-time fonts, images and control surfaces off-screen."""
        stage = pygame.Surface(window_size)
        self.render(stage, header_rect=header_rect)

    def handle_event(
        self, event, window_size, header_rect: pygame.Rect | None = None
    ) -> DriverViewEventResult:
        if event.type == pygame.WINDOWFOCUSLOST:
            self.footer.controls.cancel_interaction()
            self.car_stage.cancel_interaction()
            return None
        if event.type == pygame.KEYDOWN:
            mapping = {
                pygame.K_BACKSPACE: DriverViewAction.BACK,
                pygame.K_d: DriverViewAction.BACK,
                pygame.K_ESCAPE: DriverViewAction.PAUSE,
                pygame.K_p: DriverViewAction.OPEN_PAUSE_MENU,
                pygame.K_SPACE: DriverViewAction.TOGGLE_PLAYBACK,
                pygame.K_HOME: DriverViewAction.RESET,
                pygame.K_LEFT: DriverViewAction.STEP_BACK,
                pygame.K_RIGHT: DriverViewAction.STEP_FORWARD,
            }
            if event.key in mapping:
                self.car_stage.cancel_interaction()
                return mapping[event.key]
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                return DriverViewSpeedRequest(
                    {
                        pygame.K_1: 0.5,
                        pygame.K_2: 1.0,
                        pygame.K_3: 2.0,
                        pygame.K_4: 4.0,
                    }[event.key]
                )
        if event.type in {
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
            pygame.MOUSEMOTION,
            pygame.MOUSEWHEEL,
        }:
            scale, ox, oy = self._layout(window_size)
            if self.car_stage.handle_event(
                event, self._rect(self.CAR_RECT, scale, ox, oy), self._frame.identity
            ):
                return None
            graph_timestamp = self.trend_graph.handle_event(
                event,
                self._rect(self.GRAPH_RECT, scale, ox, oy),
                self._frame,
                scale,
            )
            if graph_timestamp is not None:
                return DriverViewSeekRequest(graph_timestamp)
            footer_result = self.footer.handle_event(
                event,
                self._rect(self.FOOTER_RECT, scale, ox, oy),
                self._frame,
                scale,
            )
            mapped_footer_result = self._map_footer_result(footer_result)
            if mapped_footer_result is not None:
                return mapped_footer_result
        if event.type == pygame.MOUSEBUTTONUP and getattr(event, "button", None) == 1:
            scale, ox, oy = self._layout(window_size)
            pos = event.pos
            resolved_header = header_rect or self._rect(self.HEADER_RECT, scale, ox, oy)
            if resolved_header.collidepoint(pos):
                return DriverViewAction.BACK
            session_rect = self._rect(self.SESSION_RECT, scale, ox, oy)
            rival_code = self.session_rail.hit_test_rival(
                pos,
                session_rect,
                self._frame.session,
                scale,
            )
            if rival_code is not None:
                return DriverViewSelectRequest(rival_code)
            footer = self._rect(self.FOOTER_RECT, scale, ox, oy)
            code = self.footer.hit_test_driver(pos, footer, self._frame, scale)
            if code is not None:
                return DriverViewSelectRequest(code)
        return None

    def _map_footer_result(self, result):
        if isinstance(result, ReplaySeekRequest):
            return DriverViewSeekRequest(result.timestamp, result.finished)
        if not isinstance(result, ReplayControlAction):
            return None
        if result.playback_speed is not None:
            return DriverViewSpeedRequest(result.playback_speed)
        return {
            ReplayControlAction.RESET: DriverViewAction.RESET,
            ReplayControlAction.SEEK_BACKWARD_5: DriverViewAction.STEP_BACK,
            ReplayControlAction.PLAY: DriverViewAction.TOGGLE_PLAYBACK,
            ReplayControlAction.PAUSE: DriverViewAction.PAUSE,
            ReplayControlAction.SEEK_FORWARD_5: DriverViewAction.STEP_FORWARD,
        }.get(result)

    def render(self, surface, header_rect: pygame.Rect | None = None):
        surface.fill((1, 5, 9))
        scale, ox, oy = self._layout(surface.get_size())
        f = self._frame
        self.car_stage.motion.update(f)
        car = self._rect(self.CAR_RECT, scale, ox, oy)
        self.car_stage.draw(surface, car, f.identity, scale)
        self.telemetry_rail.draw(
            surface,
            self._rect(self.TELEMETRY_RECT, scale, ox, oy),
            f.telemetry,
            f.session,
            scale,
        )
        self.driver_header.draw(
            surface,
            header_rect or self._rect(self.HEADER_RECT, scale, ox, oy),
            self._header_frame(f),
            (header_rect.height / 93.0) if header_rect is not None else scale,
            detail=True,
        )
        self.tyre_card.draw(
            surface, self._rect(self.TYRE_RECT, scale, ox, oy), f.tyre, scale
        )
        self.speed_card.draw(
            surface, self._rect(self.SPEED_RECT, scale, ox, oy), f.telemetry, scale
        )
        lap_rect = self._rect(self.LAP_RECT, scale, ox, oy)
        if self._uses_qualifying_layout(f):
            self.sector_times_card.draw(
                surface, lap_rect, f.session.sector_timing, scale
            )
        else:
            self.last_lap_card.draw(surface, lap_rect, f.session, scale)
        self.trend_graph.draw(
            surface,
            self._rect(self.GRAPH_RECT, scale, ox, oy),
            f,
            scale,
        )
        self.session_rail.draw(
            surface,
            self._rect(self.SESSION_RECT, scale, ox, oy),
            f.session,
            f.tyre,
            scale,
        )
        self.footer.draw(surface, self._rect(self.FOOTER_RECT, scale, ox, oy), f, scale)

    @staticmethod
    def _header_frame(frame) -> SelectedDriverFrame:
        if frame.header is not None:
            return frame.header
        return SelectedDriverFrame(
            position=frame.identity.position,
            driver_code=frame.identity.code,
            driver_name=frame.identity.name,
            team_name=frame.identity.team,
            team_colour=frame.identity.team_colour,
            driver_number=frame.identity.number,
            current_lap=frame.session.current_lap,
            total_laps=frame.session.total_laps,
            speed_kmh=frame.telemetry.speed_kmh,
            tyre_compound=frame.tyre.compound or "",
        )

    @staticmethod
    def _uses_qualifying_layout(frame) -> bool:
        return frame.session.session_type.strip().casefold() == "qualifying"

    @classmethod
    def component_rects(cls, size):
        scale, x, y = cls._layout(size)
        return {
            name: cls._rect(rect, scale, x, y)
            for name, rect in (
                ("telemetry", cls.TELEMETRY_RECT),
                ("header", cls.HEADER_RECT),
                ("car", cls.CAR_RECT),
                ("tyre", cls.TYRE_RECT),
                ("speed", cls.SPEED_RECT),
                ("lap", cls.LAP_RECT),
                ("graph", cls.GRAPH_RECT),
                ("session", cls.SESSION_RECT),
                ("footer", cls.FOOTER_RECT),
            )
        }

    @classmethod
    def _layout(cls, size):
        scale = min(size[0] / cls.DESIGN_SIZE[0], size[1] / cls.DESIGN_SIZE[1])
        return (
            scale,
            round((size[0] - cls.DESIGN_SIZE[0] * scale) / 2),
            round((size[1] - cls.DESIGN_SIZE[1] * scale) / 2),
        )

    @staticmethod
    def _rect(rect, scale, ox, oy):
        return pygame.Rect(
            round(ox + rect.x * scale),
            round(oy + rect.y * scale),
            max(1, round(rect.width * scale)),
            max(1, round(rect.height * scale)),
        )
