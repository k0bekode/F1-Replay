"""Responsive loading and failure screen for replay-session preparation."""

from __future__ import annotations

from enum import Enum
from math import pi
from pathlib import Path

import pygame

from f1_replay.models.replay_loading import (
    ReplayLoadOutcome,
    ReplayLoadSnapshot,
    ReplayLoadStage,
    ReplayLoadStageState,
    ReplayRequest,
)
from f1_replay.replay.load_controller import ReplayLoadController
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle
from f1_replay.ui.components.video_background import LoopingVideoBackground


# 
# - app.py ("from f1_replay.ui.screens.replay_loading import (")


class ReplayLoadingAction(str, Enum):
    CANCEL = "cancel"
    BACK = "back"
    RETRY = "retry"


class ReplayLoadingScreen:
    """Show media-backed progress without fabricated percentages."""

    DESIGN_SIZE = (1672, 941)
    # Keep the completed green ticks readable without adding a second long
    # wait after the real loader has already finished. Across all four stages
    # a cached replay now needs about four seconds of presentation time.
    MINIMUM_ACTIVE_SECONDS = 0.35
    COMPLETION_DWELL_SECONDS = 0.65
    COMPLETE_COLOUR = (48, 209, 88)
    MEDIA_RECT = pygame.Rect(205, 132, 1262, 566)
    CANCEL_RECT = pygame.Rect(702, 853, 268, 58)
    BACK_RECT = pygame.Rect(557, 853, 268, 58)
    RETRY_RECT = pygame.Rect(847, 853, 268, 58)
    FAILURE_MEDIA_RECT = pygame.Rect(486, 166, 700, 465)
    _STEP_CENTRES = ((258, 775), (639, 775), (1030, 775), (1411, 775))

    def __init__(
        self,
        request: ReplayRequest,
        controller: ReplayLoadController,
        *,
        app_settings: AppSettings,
        font_path: str | Path | None = None,
        video_path: str | Path | None = None,
        still_path: str | Path | None = None,
        failure_path: str | Path | None = None,
    ) -> None:
        self.request = request
        self.controller = controller
        self.app_settings = app_settings
        self.font_path = resolve_asset(
            Path("fonts") / "Formula1 Display-Regular.ttf"
            if font_path is None
            else font_path
        )
        self.still_path = resolve_asset(
            Path("loading") / "Loading Image.png" if still_path is None else still_path
        )
        if video_path is None:
            optimized_video = self.still_path.parent / "Loading Video.optimized.mp4"
            self.video_path = (
                optimized_video
                if optimized_video.is_file()
                else self.still_path.parent / "Loading Video.mp4"
            )
        else:
            self.video_path = Path(video_path)
        if not self.video_path.is_absolute():
            try:
                self.video_path = resolve_asset(self.video_path)
            except FileNotFoundError:
                pass
        self.failure_path = resolve_asset(
            Path("loading") / "failure" / "Failure image.png"
            if failure_path is None
            else failure_path
        )
        self._still = pygame.image.load(str(self.still_path)).convert()
        self._failure = pygame.image.load(str(self.failure_path)).convert()
        self._video: LoopingVideoBackground | None = None
        self._video_fallback_reason: str | None = None
        if app_settings.video_background:
            try:
                self._video = LoopingVideoBackground(self.video_path)
            except (FileNotFoundError, OSError, RuntimeError, pygame.error) as error:
                self._video_fallback_reason = str(error)
        self._font_cache: dict[int, pygame.font.Font] = {}
        self._scaled_media: dict[tuple[str, tuple[int, int]], pygame.Surface] = {}
        self._scaled_video_key: tuple[int, tuple[int, int]] | None = None
        self._scaled_video: pygame.Surface | None = None
        self._animation_time = 0.0
        self._presented_stage_index = 0
        self._presented_stage_state = ReplayLoadStageState.ACTIVE
        self._presented_state_elapsed = 0.0
        self._ready_for_transition = False
        self._storage_warning_acknowledged = False
        style = ButtonStyle(
            normal_background=(7, 9, 13),
            normal_border=(72, 75, 82),
            normal_text=(235, 237, 241),
            active_border=(255, 22, 30),
            active_text=(255, 255, 255),
            animated_fill=(92, 0, 8),
            pressed_fill=(130, 0, 10),
        )
        self._cancel_button = Button("cancel", "CANCEL", tuple(self.CANCEL_RECT), style)
        self._back_button = Button("back", "BACK", tuple(self.BACK_RECT), style)
        self._retry_button = Button("retry", "RETRY", tuple(self.RETRY_RECT), style)
        self._focused_failure_action = ReplayLoadingAction.RETRY
        self._pressed_action: ReplayLoadingAction | None = None
        self.controller.start(self.request)

    @property
    def snapshot(self) -> ReplayLoadSnapshot:
        return self.controller.snapshot

    @property
    def loaded_replay(self):
        return self.snapshot.loaded_replay
    def video_fallback_reason(self) -> str | None:
        return self._video_fallback_reason

    @property
    def ready_for_transition(self) -> bool:
        """Return whether the final green tick has had time to be seen."""
        replay = self.loaded_replay
        needs_ack = replay is not None and bool(replay.storage_warnings)
        return self._ready_for_transition and (not needs_ack or self._storage_warning_acknowledged)

    def update(self, elapsed_seconds: float) -> ReplayLoadSnapshot:
        self._animation_time += elapsed_seconds
        if self._video is not None:
            self._video.update(elapsed_seconds)
        self._cancel_button.update(elapsed_seconds)
        self._back_button.update(elapsed_seconds)
        self._retry_button.update(elapsed_seconds)
        snapshot = self.controller.poll()
        if snapshot.outcome is not ReplayLoadOutcome.FAILED:
            self._advance_presentation(snapshot, elapsed_seconds)
        return snapshot

    def retry(self) -> None:
        self._pressed_action = None
        self._reset_presentation()
        self._storage_warning_acknowledged = False
        self.controller.start(self.request)

    def close(self, *, close_controller: bool = True) -> None:
        if self._video is not None:
            self._video.close()
            self._video = None
        if close_controller:
            self.controller.close()

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> ReplayLoadingAction | None:
        replay = self.loaded_replay
        if replay is not None and replay.storage_warnings:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self._storage_warning_acknowledged = True
                return None
        failure = self.snapshot.outcome is ReplayLoadOutcome.FAILED
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return (
                    ReplayLoadingAction.BACK if failure else ReplayLoadingAction.CANCEL
                )
            if failure and event.key in (
                pygame.K_LEFT,
                pygame.K_a,
                pygame.K_RIGHT,
                pygame.K_d,
                pygame.K_TAB,
            ):
                self._focused_failure_action = (
                    ReplayLoadingAction.BACK
                    if self._focused_failure_action is ReplayLoadingAction.RETRY
                    else ReplayLoadingAction.RETRY
                )
                return None
            if failure and event.key in (
                pygame.K_RETURN,
                pygame.K_KP_ENTER,
                pygame.K_SPACE,
            ):
                return self._focused_failure_action

        if event.type == pygame.MOUSEMOTION:
            action = self._action_at(event.pos, window_size)
            self._set_button_states(action, failure)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._pressed_action = self._action_at(event.pos, window_size)
            self._set_button_states(self._pressed_action, failure, pressed=True)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            action = self._action_at(event.pos, window_size)
            selected = action if action is self._pressed_action else None
            self._pressed_action = None
            self._set_button_states(action, failure)
            return selected
        return None

    def render(self, surface: pygame.Surface) -> None:
        surface.fill((2, 5, 9))
        scale, offset_x, offset_y = self._layout(surface.get_size())
        if self.snapshot.outcome is ReplayLoadOutcome.FAILED:
            self._render_failure(surface, scale, offset_x, offset_y)
        else:
            self._render_loading(surface, scale, offset_x, offset_y)
            replay = self.loaded_replay
            if replay is not None and replay.storage_warnings:
                rect = pygame.Rect(offset_x+90*scale,offset_y+310*scale,1490*scale,160*scale)
                pygame.draw.rect(surface,(15,15,20),rect)
                self._draw_centered_text(surface,replay.storage_warnings[-1],22,360,(255,200,100),scale,offset_x,offset_y)
                self._draw_centered_text(surface,"Enter: watch prepared replay    Esc: go back",24,410,(240,240,240),scale,offset_x,offset_y)
    def _render_loading(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        session_names = " + ".join(
            session.display_name.upper() for session in self.request.plan.sessions
        )
        self._draw_centered_text(
            surface,
            f"LOADING {self.request.plan.event_name.upper()}",
            48,
            61,
            (247, 248, 250),
            scale,
            offset_x,
            offset_y,
        )
        self._draw_centered_text(
            surface,
            session_names,
            24,
            111,
            (180, 184, 193),
            scale,
            offset_x,
            offset_y,
        )
        media_rect = self._scaled_rect(self.MEDIA_RECT, scale, offset_x, offset_y)
        media = self._current_media(media_rect.size)
        surface.blit(media, media.get_rect(center=media_rect.center))
        self._draw_steps(surface, scale, offset_x, offset_y)
        cancel_rect = self._cancel_button.transformed_rect(scale, offset_x, offset_y)
        self._cancel_button.draw(
            surface, cancel_rect, self._font(max(12, round(22 * scale)))
        )

    def _render_failure(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        self._draw_centered_text(
            surface,
            "COULD NOT LOAD",
            55,
            66,
            (255, 246, 246),
            scale,
            offset_x,
            offset_y,
        )
        image_rect = self._scaled_rect(
            self.FAILURE_MEDIA_RECT,
            scale,
            offset_x,
            offset_y,
        )
        failure = self._scaled_contain("failure", self._failure, image_rect.size)
        surface.blit(failure, failure.get_rect(center=image_rect.center))
        reason = self.snapshot.failure_reason or "The replay could not be prepared."
        self._draw_wrapped_centered(
            surface,
            reason,
            pygame.Rect(330, 672, 1012, 100),
            28,
            (226, 228, 233),
            scale,
            offset_x,
            offset_y,
        )
        self._set_button_states(None, True)
        focused = (
            self._back_button
            if self._focused_failure_action is ReplayLoadingAction.BACK
            else self._retry_button
        )
        if self._pressed_action is None:
            focused.set_state(ButtonState.FOCUSED)
        for button in (self._back_button, self._retry_button):
            rect = button.transformed_rect(scale, offset_x, offset_y)
            button.draw(surface, rect, self._font(max(12, round(22 * scale))))

    def _draw_steps(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        panel = self._scaled_rect(
            pygame.Rect(122, 721, 1428, 105),
            scale,
            offset_x,
            offset_y,
        )
        overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(
            overlay,
            (3, 6, 10, 212),
            overlay.get_rect(),
            border_radius=max(8, round(18 * scale)),
        )
        surface.blit(overlay, panel)
        for stage, centre in zip(ReplayLoadStage.ordered(), self._STEP_CENTRES):
            state = self.presentation_state_for(stage)
            cx = round(offset_x + centre[0] * scale)
            cy = round(offset_y + centre[1] * scale)
            radius = max(11, round(17 * scale))
            self._draw_stage_icon(surface, (cx, cy), radius, state, scale)
            label = self.snapshot.presentation.label_for(stage)
            text = self._font(max(11, round(18 * scale))).render(
                label,
                True,
                (246, 247, 249)
                if state is not ReplayLoadStageState.PENDING
                else (145, 149, 158),
            )
            surface.blit(
                text, (cx + radius + round(12 * scale), cy - text.get_height() // 2)
            )

    def _draw_stage_icon(
        self,
        surface: pygame.Surface,
        centre: tuple[int, int],
        radius: int,
        state: ReplayLoadStageState,
        scale: float,
    ) -> None:
        width = max(2, round(3 * scale))
        if state is ReplayLoadStageState.ACTIVE:
            bounds = pygame.Rect(0, 0, radius * 2, radius * 2)
            bounds.center = centre
            start = self._animation_time * 4.2
            pygame.draw.arc(
                surface, (255, 24, 32), bounds, start, start + pi * 1.45, width
            )
            return
        colour = {
            ReplayLoadStageState.PENDING: (103, 107, 115),
            ReplayLoadStageState.COMPLETE: self.COMPLETE_COLOUR,
            ReplayLoadStageState.FAILED: (255, 45, 52),
        }[state]
        pygame.draw.circle(surface, colour, centre, radius, width=width)
        if state is ReplayLoadStageState.COMPLETE:
            points = (
                (centre[0] - radius // 2, centre[1]),
                (centre[0] - radius // 8, centre[1] + radius // 3),
                (centre[0] + radius // 2, centre[1] - radius // 3),
            )
            pygame.draw.lines(surface, colour, False, points, width=width)
        elif state is ReplayLoadStageState.FAILED:
            inset = radius // 2
            pygame.draw.line(
                surface,
                colour,
                (centre[0] - inset, centre[1] - inset),
                (centre[0] + inset, centre[1] + inset),
                width,
            )
            pygame.draw.line(
                surface,
                colour,
                (centre[0] + inset, centre[1] - inset),
                (centre[0] - inset, centre[1] + inset),
                width,
            )

    def presentation_state_for(
        self,
        stage: ReplayLoadStage,
    ) -> ReplayLoadStageState:
        """Return the deliberately paced state currently shown to the user."""
        stage_index = ReplayLoadStage.ordered().index(stage)
        if stage_index < self._presented_stage_index:
            return ReplayLoadStageState.COMPLETE
        if stage_index == self._presented_stage_index:
            return self._presented_stage_state
        return ReplayLoadStageState.PENDING

    def _advance_presentation(
        self,
        snapshot: ReplayLoadSnapshot,
        elapsed_seconds: float,
    ) -> None:
        if self._ready_for_transition:
            return
        self._presented_state_elapsed += max(0.0, elapsed_seconds)
        stages = ReplayLoadStage.ordered()
        current_stage = stages[self._presented_stage_index]
        actual_state = snapshot.state_for(current_stage)

        if self._presented_stage_state is ReplayLoadStageState.ACTIVE:
            completed_in_worker = (
                actual_state is ReplayLoadStageState.COMPLETE
                or snapshot.outcome is ReplayLoadOutcome.READY
            )
            if (
                completed_in_worker
                and self._presented_state_elapsed >= self.MINIMUM_ACTIVE_SECONDS
            ):
                self._presented_stage_state = ReplayLoadStageState.COMPLETE
                self._presented_state_elapsed = 0.0
            return

        if self._presented_state_elapsed < self.COMPLETION_DWELL_SECONDS:
            return
        if self._presented_stage_index == len(stages) - 1:
            self._ready_for_transition = snapshot.outcome is ReplayLoadOutcome.READY
            return
        self._presented_stage_index += 1
        self._presented_stage_state = ReplayLoadStageState.ACTIVE
        self._presented_state_elapsed = 0.0

    def _reset_presentation(self) -> None:
        self._presented_stage_index = 0
        self._presented_stage_state = ReplayLoadStageState.ACTIVE
        self._presented_state_elapsed = 0.0
        self._ready_for_transition = False

    def _current_media(self, target: tuple[int, int]) -> pygame.Surface:
        if self._video is None:
            return self._scaled_contain("still", self._still, target)
        cache_key = (self._video.revision, target)
        if cache_key != self._scaled_video_key:
            self._scaled_video = self._contain_surface(self._video.frame, target)
            self._scaled_video_key = cache_key
        if self._scaled_video is None:
            return self._scaled_contain("still", self._still, target)
        return self._scaled_video

    def _scaled_contain(
        self,
        key: str,
        source: pygame.Surface,
        target: tuple[int, int],
    ) -> pygame.Surface:
        cache_key = (key, target)
        if cache_key not in self._scaled_media:
            self._scaled_media[cache_key] = self._contain_surface(source, target)
        return self._scaled_media[cache_key]

    @staticmethod
    def _contain_surface(
        source: pygame.Surface, target: tuple[int, int]
    ) -> pygame.Surface:
        width, height = source.get_size()
        scale = min(target[0] / width, target[1] / height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        return pygame.transform.smoothscale(source, size).convert()

    def _action_at(
        self,
        position: tuple[int, int],
        window_size: tuple[int, int],
    ) -> ReplayLoadingAction | None:
        scale, offset_x, offset_y = self._layout(window_size)
        if self.snapshot.outcome is ReplayLoadOutcome.FAILED:
            if self._back_button.transformed_rect(
                scale, offset_x, offset_y
            ).collidepoint(position):
                return ReplayLoadingAction.BACK
            if self._retry_button.transformed_rect(
                scale, offset_x, offset_y
            ).collidepoint(position):
                return ReplayLoadingAction.RETRY
            return None
        if self._cancel_button.transformed_rect(scale, offset_x, offset_y).collidepoint(
            position
        ):
            return ReplayLoadingAction.CANCEL
        return None

    def _set_button_states(
        self,
        action: ReplayLoadingAction | None,
        failure: bool,
        *,
        pressed: bool = False,
    ) -> None:
        mapping = {
            ReplayLoadingAction.CANCEL: self._cancel_button,
            ReplayLoadingAction.BACK: self._back_button,
            ReplayLoadingAction.RETRY: self._retry_button,
        }
        visible = (
            (self._back_button, self._retry_button)
            if failure
            else (self._cancel_button,)
        )
        for button in visible:
            button.set_state(ButtonState.NORMAL)
        if action in mapping and mapping[action] in visible:
            mapping[action].set_state(
                ButtonState.PRESSED if pressed else ButtonState.HOVERED
            )

    def _draw_centered_text(
        self,
        surface: pygame.Surface,
        text: str,
        size: int,
        y: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        rendered = self._font(max(10, round(size * scale))).render(text, True, colour)
        rect = rendered.get_rect(
            center=(
                round(offset_x + self.DESIGN_SIZE[0] * scale / 2),
                round(offset_y + y * scale),
            )
        )
        surface.blit(rendered, rect)

    def _draw_wrapped_centered(
        self,
        surface: pygame.Surface,
        text: str,
        design_rect: pygame.Rect,
        size: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        target = self._scaled_rect(design_rect, scale, offset_x, offset_y)
        font = self._font(max(10, round(size * scale)))
        words = text.split()
        lines: list[str] = []
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if line and font.size(candidate)[0] > target.width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        line_height = font.get_linesize()
        y = target.centery - len(lines) * line_height // 2
        for value in lines:
            rendered = font.render(value, True, colour)
            surface.blit(
                rendered,
                rendered.get_rect(center=(target.centerx, y + line_height // 2)),
            )
            y += line_height

    def _font(self, size: int) -> pygame.font.Font:
        if size not in self._font_cache:
            self._font_cache[size] = pygame.font.Font(str(self.font_path), size)
        return self._font_cache[size]

    @classmethod
    def _layout(cls, size: tuple[int, int]) -> tuple[float, int, int]:
        scale = min(size[0] / cls.DESIGN_SIZE[0], size[1] / cls.DESIGN_SIZE[1])
        return (
            scale,
            round((size[0] - cls.DESIGN_SIZE[0] * scale) / 2),
            round((size[1] - cls.DESIGN_SIZE[1] * scale) / 2),
        )

    @staticmethod
    def _scaled_rect(
        rect: pygame.Rect,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> pygame.Rect:
        return pygame.Rect(
            round(offset_x + rect.x * scale),
            round(offset_y + rect.y * scale),
            max(1, round(rect.width * scale)),
            max(1, round(rect.height * scale)),
        )
