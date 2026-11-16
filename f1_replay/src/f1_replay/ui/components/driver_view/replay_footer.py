"""Driver View minimap beside the shared production replay controls."""

from __future__ import annotations

import pygame

from f1_replay.models.driver_view import DriverViewFrame
from f1_replay.models.replay_page import ReplayControlsFrame
from f1_replay.ui.components.driver_view.primitives import MUTED
from f1_replay.ui.components.race_replay.track_viewport import TrackViewport
from f1_replay.ui.components.shared_replay_controls import ReplayControls
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.replay_footer import DriverReplayFooter")


class DriverReplayFooter:
    def __init__(
        self,
        fonts: FontBook | None = None,
        controls: ReplayControls | None = None,
    ):
        self.fonts = fonts or FontBook()
        self.controls = controls or ReplayControls(self.fonts)
        self.minimap = TrackViewport(
            self.fonts,
            marker_radius=3,
            show_selected_callout=False,
            show_pit_lane=False,
            selected_halo_scale=0.45,
            selected_outline_padding=2,
        )

    def minimap_rect(self, rect, scale):
        return pygame.Rect(
            rect.x + round(5 * scale),
            rect.y + round(2 * scale),
            round(360 * scale),
            rect.height - round(6 * scale),
        )

    def controls_rect(self, rect, scale):
        left = rect.x + round(367 * scale)
        return pygame.Rect(left, rect.y, max(1, rect.right - left), rect.height)

    @staticmethod
    def controls_frame(frame: DriverViewFrame) -> ReplayControlsFrame:
        return ReplayControlsFrame(
            current_timestamp=min(frame.elapsed_seconds, frame.duration_seconds),
            duration_seconds=max(frame.elapsed_seconds, frame.duration_seconds),
            playback_speed=frame.playback_speed,
            is_playing=frame.playing,
            timeline_sections=frame.session.qualifying.periods,
        )

    def handle_event(self, event, rect, frame: DriverViewFrame, scale=1.0):
        return self.controls.handle_event(
            event,
            self.controls_rect(rect, scale),
            self.controls_frame(frame),
            scale,
        )

    def hit_test_driver(self, point, rect, frame, scale):
        return (
            None
            if frame.track is None
            else self.minimap.hit_test(
                point, self.minimap_rect(rect, scale), frame.track
            )
        )

    def draw(self, surface, rect, frame: DriverViewFrame, scale=1.0):
        mini = self.minimap_rect(rect, scale)
        if frame.track is None:
            unavailable = self.fonts.get(round(10 * scale)).render(
                "CIRCUIT MAP UNAVAILABLE", True, MUTED
            )
            surface.blit(unavailable, unavailable.get_rect(center=mini.center))
        else:
            self.minimap.draw(surface, mini, frame.track)
        self.controls.draw(
            surface,
            self.controls_rect(rect, scale),
            self.controls_frame(frame),
            scale,
        )
