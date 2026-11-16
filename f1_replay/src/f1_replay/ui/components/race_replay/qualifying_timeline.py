"""Unlabelled Q1/Q2/Q3 segmentation for the shared replay timeline."""

from __future__ import annotations

import pygame

from f1_replay.models.replay_page import ReplayControlsFrame


# 
# - controls.py ("from f1_replay.ui.components.race_replay.qualifying_timeline import (")


class QualifyingTimeline:
    """Draw three visual pills without changing the linear replay clock."""

    @staticmethod
    def segment_rects(
        timeline: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> tuple[pygame.Rect, ...]:
        if len(frame.timeline_sections) != 3 or frame.duration_seconds <= 0:
            return ()
        gap = max(3, round(6 * scale))
        available = max(3, timeline.width - gap * 2)
        durations = tuple(end - start for start, end in frame.timeline_sections)
        total = sum(durations)
        if total <= 0:
            return ()
        rects = []
        consumed = 0.0
        for index, duration in enumerate(durations):
            left = timeline.left + round(available * consumed / total) + index * gap
            consumed += duration
            right = (
                timeline.right
                if index == 2
                else timeline.left
                + round(available * consumed / total)
                + index * gap
            )
            rects.append(
                pygame.Rect(left, timeline.y, max(1, right - left), timeline.height)
            )
        return tuple(rects)

    @classmethod
    def seek_time(
        cls,
        x: int,
        timeline: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> float:
        segments = cls.segment_rects(timeline, frame, scale)
        if not segments:
            progress = (x - timeline.left) / max(1, timeline.width - 1)
            return max(0.0, min(1.0, progress)) * frame.duration_seconds
        if x <= segments[0].left:
            return frame.timeline_sections[0][0]
        for index, (segment, (start, end)) in enumerate(
            zip(segments, frame.timeline_sections)
        ):
            if segment.left <= x < segment.right or (
                index == 2 and x == segment.right
            ):
                progress = (x - segment.left) / max(1, segment.width - 1)
                return start + max(0.0, min(1.0, progress)) * (end - start)
            if index < 2 and segment.right <= x < segments[index + 1].left:
                midpoint = (segment.right + segments[index + 1].left) / 2
                return end if x < midpoint else frame.timeline_sections[index + 1][0]
        return frame.timeline_sections[-1][1]

    @classmethod
    def handle_x(
        cls,
        timeline: pygame.Rect,
        frame: ReplayControlsFrame,
        scale: float = 1.0,
    ) -> int:
        segments = cls.segment_rects(timeline, frame, scale)
        if not segments:
            progress = (
                0.0
                if not frame.duration_seconds
                else frame.current_timestamp / frame.duration_seconds
            )
            return timeline.x + min(
                timeline.width - 1,
                round(timeline.width * max(0.0, min(1.0, progress))),
            )
        timestamp = frame.current_timestamp
        for index, (segment, (start, end)) in enumerate(
            zip(segments, frame.timeline_sections)
        ):
            if start <= timestamp <= end:
                progress = (timestamp - start) / max(0.001, end - start)
                return segment.left + min(
                    segment.width - 1, round(segment.width * progress)
                )
            if index < 2 and end < timestamp < frame.timeline_sections[index + 1][0]:
                midpoint = (end + frame.timeline_sections[index + 1][0]) / 2
                return segment.right if timestamp < midpoint else segments[index + 1].left
        return segments[0].left if timestamp < frame.timeline_sections[0][0] else segments[-1].right - 1

    @classmethod
    def draw(
        cls,
        surface: pygame.Surface,
        timeline: pygame.Rect,
        frame: ReplayControlsFrame,
        background_colour,
        progress_colour,
        scale: float = 1.0,
    ) -> bool:
        segments = cls.segment_rects(timeline, frame, scale)
        if not segments:
            return False
        radius = timeline.height // 2
        for segment, (start, end) in zip(segments, frame.timeline_sections):
            pygame.draw.rect(
                surface, background_colour, segment, border_radius=radius
            )
            if frame.current_timestamp <= start:
                continue
            proportion = (
                1.0
                if frame.current_timestamp >= end
                else (frame.current_timestamp - start) / max(0.001, end - start)
            )
            width = round(segment.width * max(0.0, min(1.0, proportion)))
            if width:
                pygame.draw.rect(
                    surface,
                    progress_colour,
                    (segment.x, segment.y, max(1, width), segment.height),
                    border_radius=radius,
                )
        return True
