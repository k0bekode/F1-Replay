"""Production Race Replay screen composed from independent UI components."""

from __future__ import annotations

from enum import Enum

import pygame

from f1_replay.models.replay_loading import LoadedWeekendReplay
from f1_replay.replay.page_controller import ReplayPageController
from f1_replay.ui.components.race_replay.selected_driver_summary import (
    SelectedDriverSummary,
)
from f1_replay.ui.components.race_replay.session_information import (
    SessionInformation,
)
from f1_replay.ui.components.race_replay.timing_tower import TimingTower
from f1_replay.ui.components.race_replay.track_viewport import TrackViewport
from f1_replay.ui.components.shared_replay_controls import (
    ReplayControlAction,
    ReplayControls,
    ReplaySeekRequest,
)
from f1_replay.ui.replay_theme import BACKGROUND, FontBook


# 
# - app.py ("from f1_replay.ui.screens.race_replay import RaceReplayAction, RaceReplayScreen")


class RaceReplayAction(str, Enum):
    BACK = "back"
    OPEN_DRIVER_VIEW = "open_driver_view"
    PAUSE = "pause"
    OPEN_PAUSE_MENU = "open_pause_menu"


class RaceReplayScreen:
    """Lay out replay components and translate input into controller commands."""

    # assets/Track.png is the authoritative page design. It intentionally has
    # a different aspect ratio from Driver View and Pause View.
    DESIGN_SIZE = (1536, 1024)
    TIMING_TOWER_RECT = pygame.Rect(8, 12, 274, 998)
    DRIVER_SUMMARY_RECT = pygame.Rect(310, 19, 824, 93)
    SCENE_RECT = pygame.Rect(282, 112, 1254, 746)
    TRACK_RECT = pygame.Rect(292, 122, 866, 726)
    SESSION_INFORMATION_RECT = pygame.Rect(1150, 19, 370, 812)
    CONTROLS_RECT = pygame.Rect(310, 858, 1210, 154)

    def __init__(self, replay: LoadedWeekendReplay) -> None:
        self.controller = ReplayPageController(replay)
        fonts = FontBook()
        self.fonts = fonts
        self.timing_tower = TimingTower(fonts)
        self.selected_driver_summary = SelectedDriverSummary(fonts)
        self.track_viewport = TrackViewport(fonts)
        self.session_information = SessionInformation(fonts)
        self.replay_controls = ReplayControls(fonts)
        self._frame = self.controller.frame()
        self.timing_tower.sync(self._frame.timing_tower)
        self._resume_after_scrub: bool | None = None

    @property
    def frame(self):
        return self._frame

    def driver_summary_rect(self, window_size: tuple[int, int]) -> pygame.Rect:
        scale, offset_x, offset_y = self._layout(window_size)
        return self._transform_rect(
            self.DRIVER_SUMMARY_RECT,
            scale,
            offset_x,
            offset_y,
            self._horizontal_extra(window_size, scale),
        )

    def draw_driver_header(
        self,
        surface: pygame.Surface,
        *,
        detail: bool = False,
        final_metrics_alpha: int = 255,
        rect: pygame.Rect | None = None,
    ) -> None:
        resolved_rect = rect or self.driver_summary_rect(surface.get_size())
        scale = resolved_rect.height / self.DRIVER_SUMMARY_RECT.height
        self.selected_driver_summary.draw(
            surface,
            resolved_rect,
            self._frame.selected_driver,
            scale,
            detail=detail,
            final_metrics_alpha=final_metrics_alpha,
        )

    def update(self, elapsed_seconds: float) -> None:
        self.controller.update(elapsed_seconds)
        self._frame = self.controller.frame()
        self.timing_tower.update(self._frame.timing_tower, elapsed_seconds)

    def _refresh_after_interaction(self) -> None:
        self._frame = self.controller.frame()
        self.timing_tower.sync(self._frame.timing_tower)

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> RaceReplayAction | None:
        if event.type == pygame.WINDOWFOCUSLOST:
            # A lost mouse-up must not leave the page in a captured drag state.
            self.replay_controls.cancel_interaction()
            self._resume_after_scrub = None
            self._refresh_after_interaction()
            return None
        if event.type == pygame.KEYDOWN:
            if self.replay_controls.is_scrubbing:
                if event.key != pygame.K_ESCAPE:
                    return None
                self.replay_controls.cancel_interaction()
                self._resume_after_scrub = None
            action = self._handle_key(event.key)
            self._refresh_after_interaction()
            return action

        scale, offset_x, offset_y = self._layout(window_size)
        horizontal_extra = self._horizontal_extra(window_size, scale)
        controls_rect = self._transform_rect(
            self.CONTROLS_RECT, scale, offset_x, offset_y, horizontal_extra
        )
        control_action = self.replay_controls.handle_event(
            event,
            controls_rect,
            self._frame.controls,
            scale,
        )
        if isinstance(control_action, ReplaySeekRequest):
            if self._resume_after_scrub is None:
                self._resume_after_scrub = self.controller.state.is_playing
                self.controller.pause()
            self.controller.seek_relative(
                control_action.timestamp - self.controller.state.current_timestamp
            )
            if control_action.finished:
                if (
                    self._resume_after_scrub
                    and control_action.timestamp
                    < self.controller.session.duration_seconds
                ):
                    self.controller.play()
                self._resume_after_scrub = None
            self._refresh_after_interaction()
            return None
        if control_action is not None:
            self._apply_control(control_action)
            self._refresh_after_interaction()
            return None

        if event.type == pygame.MOUSEBUTTONUP and getattr(event, "button", None) == 1:
            tower_rect = self._transform_rect(
                self.TIMING_TOWER_RECT, scale, offset_x, offset_y, horizontal_extra
            )
            driver_rect = self._transform_rect(
                self.DRIVER_SUMMARY_RECT, scale, offset_x, offset_y, horizontal_extra
            )
            if driver_rect.collidepoint(event.pos):
                return RaceReplayAction.OPEN_DRIVER_VIEW
            track_rect = self._transform_rect(
                self.TRACK_RECT, scale, offset_x, offset_y, horizontal_extra
            )
            overlay_rects = (
                self._transform_rect(
                    self.SESSION_INFORMATION_RECT,
                    scale,
                    offset_x,
                    offset_y,
                    horizontal_extra,
                ),
            )
            if track_rect.collidepoint(event.pos) and not any(
                rect.collidepoint(event.pos) for rect in overlay_rects
            ):
                driver_code = self.track_viewport.hit_test(
                    event.pos,
                    track_rect,
                    self._frame.track,
                )
                if driver_code is None:
                    self.controller.clear_driver_selection()
                else:
                    self.controller.select_driver(driver_code)
                self._refresh_after_interaction()
        return None

    def render(self, surface: pygame.Surface) -> None:
        surface.fill(BACKGROUND)
        scale, offset_x, offset_y = self._layout(surface.get_size())
        horizontal_extra = self._horizontal_extra(surface.get_size(), scale)
        scene_rect = self._transform_rect(
            self.SCENE_RECT, scale, offset_x, offset_y, horizontal_extra
        )
        self._draw_scene(surface, scene_rect)
        self.track_viewport.draw(
            surface,
            self._transform_rect(
                self.TRACK_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            self._frame.track,
        )
        self.timing_tower.draw(
            surface,
            self._transform_rect(
                self.TIMING_TOWER_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            self._frame.timing_tower,
            scale,
        )
        self.selected_driver_summary.draw(
            surface,
            self.driver_summary_rect(surface.get_size()),
            self._frame.selected_driver,
            scale,
        )
        self.session_information.draw(
            surface,
            self._transform_rect(
                self.SESSION_INFORMATION_RECT,
                scale,
                offset_x,
                offset_y,
                horizontal_extra,
            ),
            self._frame.session_information,
            scale,
        )
        self.replay_controls.draw(
            surface,
            self._transform_rect(
                self.CONTROLS_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            self._frame.controls,
            scale,
        )

    def _handle_key(self, key: int) -> RaceReplayAction | None:
        if key == pygame.K_BACKSPACE:
            return RaceReplayAction.BACK
        if key == pygame.K_ESCAPE:
            return RaceReplayAction.PAUSE
        if key == pygame.K_p:
            return RaceReplayAction.OPEN_PAUSE_MENU
        if key in (pygame.K_d, pygame.K_RETURN):
            return RaceReplayAction.OPEN_DRIVER_VIEW
        if key == pygame.K_SPACE:
            self.controller.toggle_playback()
        elif key == pygame.K_LEFT:
            self.controller.seek_relative(-5.0)
        elif key == pygame.K_RIGHT:
            self.controller.seek_relative(5.0)
        elif key == pygame.K_HOME:
            self.controller.reset()
        elif key == pygame.K_c:
            self.track_viewport.toggle_corners()
        elif key == pygame.K_t:
            self.controller.toggle_timing_mode()
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            self.controller.set_speed(
                {
                    pygame.K_1: 0.5,
                    pygame.K_2: 1.0,
                    pygame.K_3: 2.0,
                    pygame.K_4: 4.0,
                }[key]
            )
        return None

    def _apply_control(self, action: ReplayControlAction) -> None:
        if action is ReplayControlAction.RESET:
            self.controller.reset()
        elif action is ReplayControlAction.SEEK_BACKWARD_5:
            self.controller.seek_relative(-5.0)
        elif action is ReplayControlAction.PLAY:
            self.controller.play()
        elif action is ReplayControlAction.PAUSE:
            self.controller.pause()
        elif action is ReplayControlAction.SEEK_FORWARD_5:
            self.controller.seek_relative(5.0)
        elif action.playback_speed is not None:
            self.controller.set_speed(action.playback_speed)

    @classmethod
    def component_rects(
        cls,
        window_size: tuple[int, int],
    ) -> dict[str, pygame.Rect]:
        scale, offset_x, offset_y = cls._layout(window_size)
        horizontal_extra = cls._horizontal_extra(window_size, scale)
        return {
            "timing_tower": cls._transform_rect(
                cls.TIMING_TOWER_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            "driver_summary": cls._transform_rect(
                cls.DRIVER_SUMMARY_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            "track": cls._transform_rect(
                cls.TRACK_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            "session_information": cls._transform_rect(
                cls.SESSION_INFORMATION_RECT,
                scale,
                offset_x,
                offset_y,
                horizontal_extra,
            ),
            "controls": cls._transform_rect(
                cls.CONTROLS_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
            "scene": cls._transform_rect(
                cls.SCENE_RECT, scale, offset_x, offset_y, horizontal_extra
            ),
        }

    def _draw_scene(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        pygame.draw.rect(surface, (2, 7, 11), rect)

    @classmethod
    def _layout(cls, size: tuple[int, int]) -> tuple[float, int, int]:
        scale = min(size[0] / cls.DESIGN_SIZE[0], size[1] / cls.DESIGN_SIZE[1])
        uses_recovered_width = size[0] / scale > cls.DESIGN_SIZE[0]
        return (
            scale,
            0
            if uses_recovered_width
            else round((size[0] - cls.DESIGN_SIZE[0] * scale) / 2),
            round((size[1] - cls.DESIGN_SIZE[1] * scale) / 2),
        )

    @classmethod
    def _horizontal_extra(cls, size: tuple[int, int], scale: float) -> float:
        """Logical width recovered from 16:9 letterboxing; never compress 3:2."""
        if scale <= 0:
            return 0.0
        return max(0.0, size[0] / scale - cls.DESIGN_SIZE[0])

    @classmethod
    def _transform_rect(
        cls,
        rect: pygame.Rect,
        scale: float,
        offset_x: int,
        offset_y: int,
        horizontal_extra: float = 0.0,
    ) -> pygame.Rect:
        # The tower stays left. Right-rail items move to the right edge. The
        # flexible centre/header/footer regions absorb the recovered width.
        effective = rect.copy()
        if horizontal_extra > 0:
            if rect.x >= cls.SESSION_INFORMATION_RECT.x:
                effective.x += round(horizontal_extra)
            elif rect != cls.TIMING_TOWER_RECT:
                effective.width += round(horizontal_extra)
        return pygame.Rect(
            round(offset_x + effective.x * scale),
            round(offset_y + effective.y * scale),
            max(1, round(effective.width * scale)),
            max(1, round(effective.height * scale)),
        )
