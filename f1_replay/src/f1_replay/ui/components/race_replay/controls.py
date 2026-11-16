"""Prototype-aligned replay footer with semantic hit testing."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from math import isfinite

import pygame

from f1_replay.models.replay_page import ReplayControlsFrame
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.race_replay.qualifying_timeline import (
    QualifyingTimeline,
)
from f1_replay.ui.replay_theme import (
    ACCENT_RED,
    BORDER,
    PANEL_ALT,
    PRIMARY_TEXT,
    SECONDARY_TEXT,
    FontBook,
)


# 
# - shared_replay_controls.py ("from f1_replay.ui.components.race_replay.controls import (")


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ReplaySeekRequest:
    """Absolute replay time selected by the pointer, not a playback speed."""

    timestamp: float
    finished: bool = False


class ReplayControlAction(str, Enum):
    RESET = "reset"
    SEEK_BACKWARD_5 = "seek_backward_5"
    PLAY = "play"
    PAUSE = "pause"
    SEEK_FORWARD_5 = "seek_forward_5"
    SET_SPEED_0_5 = "set_speed_0_5"
    SET_SPEED_1 = "set_speed_1"
    SET_SPEED_2 = "set_speed_2"
    SET_SPEED_4 = "set_speed_4"

    @property
    def playback_speed(self) -> float | None:
        return {
            ReplayControlAction.SET_SPEED_0_5: 0.5,
            ReplayControlAction.SET_SPEED_1: 1.0,
            ReplayControlAction.SET_SPEED_2: 2.0,
            ReplayControlAction.SET_SPEED_4: 4.0,
        }.get(self)


# All supported transport actions; only one of PLAY/PAUSE is visible at a time.
TRANSPORT = (
    ReplayControlAction.RESET,
    ReplayControlAction.SEEK_BACKWARD_5,
    ReplayControlAction.PLAY,
    ReplayControlAction.PAUSE,
    ReplayControlAction.SEEK_FORWARD_5,
)
SPEEDS = (
    ReplayControlAction.SET_SPEED_0_5,
    ReplayControlAction.SET_SPEED_1,
    ReplayControlAction.SET_SPEED_2,
    ReplayControlAction.SET_SPEED_4,
)
ICON_FILES = {
    ReplayControlAction.RESET: "replay.png",
    ReplayControlAction.SEEK_BACKWARD_5: "fast-backward.png",
    ReplayControlAction.PLAY: "play.png",
    ReplayControlAction.PAUSE: "pause.png",
    ReplayControlAction.SEEK_FORWARD_5: "fast-forward.png",
}


class ReplayControls:
    """Draw a seek bar and large, separately clickable transport controls."""

    def __init__(self, fonts: FontBook | None = None) -> None:
        self._fonts = fonts or FontBook()
        self._icon_sources: dict[ReplayControlAction, pygame.Surface | None] = {}
        self._scaled_icons: dict[tuple[ReplayControlAction, int], pygame.Surface] = {}
        self.is_scrubbing = False
        self._pointer: tuple[int, int] | None = None

    def cancel_interaction(self) -> None:
        self.is_scrubbing = False
        self._pointer = None

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> None:
        if rect.width <= 0 or rect.height <= 0:
            return
        timeline = self.timeline_rect(rect, scale)
        progress = (
            0.0
            if not frame.duration_seconds
            else frame.current_timestamp / frame.duration_seconds
        )
        progress_width = round(timeline.width * max(0.0, min(1.0, progress)))
        segmented = QualifyingTimeline.draw(
            surface, timeline, frame, BORDER, ACCENT_RED, scale
        )
        if not segmented:
            pygame.draw.rect(
                surface, BORDER, timeline, border_radius=timeline.height // 2
            )
            if progress_width:
                pygame.draw.rect(
                    surface,
                    ACCENT_RED,
                    (timeline.x, timeline.y, progress_width, timeline.height),
                    border_radius=timeline.height // 2,
                )
        pygame.draw.circle(
            surface,
            ACCENT_RED,
            (QualifyingTimeline.handle_x(timeline, frame, scale), timeline.centery),
            max(5, round(7 * scale)),
        )
        time_font = self._fonts.get(max(11, round(16 * scale)))
        current = time_font.render(
            self._format_time(frame.current_timestamp), True, SECONDARY_TEXT
        )
        total = time_font.render(
            self._format_time(frame.duration_seconds), True, SECONDARY_TEXT
        )
        time_y = timeline.bottom + max(5, round(7 * scale))
        surface.blit(current, (timeline.x, time_y))
        surface.blit(total, total.get_rect(right=timeline.right, top=time_y))

        regions = self.action_rects(rect, frame, scale)
        for action in self.transport_actions(frame):
            self._draw_transport(surface, regions[action], action, scale)
        divider_x = regions[SPEEDS[0]].left - max(20, round(36 * scale))
        pygame.draw.line(
            surface,
            BORDER,
            (divider_x, timeline.bottom + max(14, round(17 * scale))),
            (divider_x, rect.bottom - max(7, round(10 * scale))),
            max(1, round(scale)),
        )
        self._draw_speeds(surface, regions, frame, scale)

    def handle_event(
        self,
        event: pygame.event.Event,
        rect: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> ReplayControlAction | ReplaySeekRequest | None:
        position = getattr(event, "pos", None)
        if position is None:
            return None
        self._pointer = position
        timeline = self.timeline_rect(rect, scale)
        hit_area = timeline.inflate(0, max(18, round(24 * scale)))
        if (
            event.type == pygame.MOUSEBUTTONDOWN
            and getattr(event, "button", None) == 1
            and hit_area.collidepoint(position)
            and isfinite(frame.duration_seconds)
            and frame.duration_seconds > 0
        ):
            self.is_scrubbing = True
            return ReplaySeekRequest(
                self._seek_time(position[0], timeline, frame, scale)
            )
        if self.is_scrubbing and (
            event.type == pygame.MOUSEMOTION
            or (
                event.type == pygame.MOUSEBUTTONUP
                and getattr(event, "button", None) == 1
            )
        ):
            finished = event.type == pygame.MOUSEBUTTONUP
            self.is_scrubbing = not finished
            return ReplaySeekRequest(
                self._seek_time(position[0], timeline, frame, scale), finished
            )
        if event.type != pygame.MOUSEBUTTONUP or getattr(event, "button", None) != 1:
            return None
        for action, action_rect in self.action_rects(rect, frame, scale).items():
            if action_rect.collidepoint(position):
                return action
        return None

    @staticmethod
    def _seek_time(
        x: int,
        timeline: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> float:
        return QualifyingTimeline.seek_time(x, timeline, frame, scale)

    @staticmethod
    def transport_actions(
        frame: ReplayControlsFrame,
    ) -> tuple[ReplayControlAction, ...]:
        """The shared button shows the next action, not the current state."""
        return (
            ReplayControlAction.RESET,
            ReplayControlAction.SEEK_BACKWARD_5,
            ReplayControlAction.PAUSE if frame.is_playing else ReplayControlAction.PLAY,
            ReplayControlAction.SEEK_FORWARD_5,
        )

    def action_rects(
        self,
        rect: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> dict[ReplayControlAction, pygame.Rect]:
        transport = self.transport_actions(frame)
        padding = max(8, round(14 * scale))
        top = self.timeline_rect(rect, scale).bottom + max(25, round(34 * scale))
        bottom = rect.bottom - padding
        height = max(36, bottom - top)
        transport_width = max(250, round(rect.width * 0.57))
        left = rect.x + padding
        slot_width = transport_width / len(transport)
        target_width = max(38, round(min(slot_width - 5, 104 * scale)))
        regions = {}
        for index, action in enumerate(transport):
            centre_x = round(left + slot_width * (index + 0.5))
            regions[action] = pygame.Rect(
                centre_x - target_width // 2, top, target_width, height
            )

        gap = max(4, round(6 * scale))
        speed_left = left + transport_width + max(58, round(72 * scale))
        available = max(1, rect.right - padding - speed_left)
        speed_width = max(26, (available - gap * 3) // 4)
        speed_height = max(24, round(31 * scale))
        speed_y = bottom - speed_height
        for index, action in enumerate(SPEEDS):
            regions[action] = pygame.Rect(
                speed_left + index * (speed_width + gap),
                speed_y,
                speed_width,
                speed_height,
            )
        return regions

    @staticmethod
    def timeline_rect(rect: pygame.Rect, scale: float = 1.0) -> pygame.Rect:
        padding = max(8, round(14 * scale))
        return pygame.Rect(
            rect.x + padding,
            rect.y + padding,
            max(1, rect.width - 2 * padding),
            max(3, round(4 * scale)),
        )

    def _draw_transport(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        action: ReplayControlAction,
        scale: float,
    ) -> None:
        active = action in (ReplayControlAction.PLAY, ReplayControlAction.PAUSE)
        hovered = self._pointer is not None and rect.collidepoint(self._pointer)
        if active or hovered:
            pygame.draw.rect(
                surface, PANEL_ALT, rect, border_radius=max(4, round(7 * scale))
            )
            pygame.draw.rect(
                surface,
                ACCENT_RED if active else BORDER,
                rect,
                max(1, round(scale)),
                border_radius=max(4, round(7 * scale)),
            )
        icon_rect = self.transport_icon_rect(rect, scale)
        icon = self._icon_for(action, icon_rect.width)
        if icon is not None:
            surface.blit(icon, icon.get_rect(center=icon_rect.center))
        label = self._fonts.get(max(9, round(13 * scale))).render(
            self._label(action),
            True,
            PRIMARY_TEXT if active or hovered else SECONDARY_TEXT,
        )
        surface.blit(
            label,
            label.get_rect(
                centerx=rect.centerx, bottom=rect.bottom - max(3, round(4 * scale))
            ),
        )

    @staticmethod
    def transport_icon_rect(rect: pygame.Rect, scale: float = 1.0) -> pygame.Rect:
        """Keep both icon and label inside the button's actual hit target."""
        label_space = max(20, round(25 * scale))
        area = pygame.Rect(
            rect.x, rect.y, rect.width, max(1, rect.height - label_space)
        )
        size = max(1, min(round(40 * scale), area.height - 6, area.width - 12))
        return pygame.Rect(0, 0, size, size).move(
            area.centerx - size // 2, area.centery - size // 2
        )

    def _icon_for(
        self, action: ReplayControlAction, size: int
    ) -> pygame.Surface | None:
        if action not in self._icon_sources:
            try:
                source = pygame.image.load(
                    str(resolve_asset(f"icons/{ICON_FILES[action]}"))
                )
                # Apply the UI colour to the supplied alpha silhouette. Neither
                # the PNG nor its outline is replaced with generated artwork.
                source.fill((*PRIMARY_TEXT, 0), special_flags=pygame.BLEND_RGB_MAX)
                bounds = source.get_bounding_rect(min_alpha=32)
                self._icon_sources[action] = (
                    source.subsurface(bounds).copy()
                    if bounds.width and bounds.height
                    else None
                )
            except (OSError, pygame.error):
                LOGGER.warning(
                    "Replay icon unavailable: %s", ICON_FILES[action], exc_info=True
                )
                self._icon_sources[action] = None
        source = self._icon_sources[action]
        if source is None:
            return None  # The labelled button remains functional.
        key = (action, size)
        if key not in self._scaled_icons:
            ratio = size / max(source.get_size())
            dimensions = tuple(
                max(1, round(side * ratio)) for side in source.get_size()
            )
            if len(self._scaled_icons) >= 40:
                self._scaled_icons.clear()
            self._scaled_icons[key] = pygame.transform.smoothscale(source, dimensions)
        return self._scaled_icons[key]

    def _draw_speeds(
        self,
        surface: pygame.Surface,
        regions: dict[ReplayControlAction, pygame.Rect],
        frame: ReplayControlsFrame,
        scale: float,
    ) -> None:
        first, last = regions[SPEEDS[0]], regions[SPEEDS[-1]]
        heading = self._fonts.get(round(11 * scale)).render(
            "PLAYBACK SPEED", True, SECONDARY_TEXT
        )
        surface.blit(
            heading,
            heading.get_rect(
                centerx=(first.left + last.right) // 2,
                bottom=first.top - max(4, round(5 * scale)),
            ),
        )
        font = self._fonts.get(max(10, round(15 * scale)))
        for action in SPEEDS:
            item = regions[action]
            pygame.draw.rect(
                surface, PANEL_ALT, item, border_radius=max(5, round(7 * scale))
            )
            pygame.draw.rect(
                surface,
                ACCENT_RED
                if action.playback_speed == frame.playback_speed
                else (
                    SECONDARY_TEXT
                    if self._pointer is not None and item.collidepoint(self._pointer)
                    else BORDER
                ),
                item,
                max(1, round(scale)),
                border_radius=max(5, round(7 * scale)),
            )
            label = font.render(self._label(action), True, PRIMARY_TEXT)
            surface.blit(label, label.get_rect(center=item.center))

    @staticmethod
    def _label(action: ReplayControlAction) -> str:
        return {
            ReplayControlAction.RESET: "RESET",
            ReplayControlAction.SEEK_BACKWARD_5: "BACK 5S",
            ReplayControlAction.PLAY: "PLAY",
            ReplayControlAction.PAUSE: "PAUSE",
            ReplayControlAction.SEEK_FORWARD_5: "FORWARD 5S",
            ReplayControlAction.SET_SPEED_0_5: "0.5X",
            ReplayControlAction.SET_SPEED_1: "1X",
            ReplayControlAction.SET_SPEED_2: "2X",
            ReplayControlAction.SET_SPEED_4: "4X",
        }[action]

    @staticmethod
    def _format_time(seconds: float) -> str:
        # Omit fractions without rounding the display into the next second.
        whole_seconds = int(max(0.0, float(seconds)))
        hours, remainder = divmod(whole_seconds, 3600)
        minutes, seconds_part = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds_part:02d}"
