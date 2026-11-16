"""Stable cross-fade between the main replay and detailed Driver View."""

from __future__ import annotations

from enum import Enum

import pygame


# 
# - app.py ("from f1_replay.ui.replay_driver_transition import (")


class ReplayDriverTransitionDirection(str, Enum):
    OPEN = "open"
    CLOSE = "close"


class ReplayDriverTransition:
    """Fade page content around one stationary, cross-fading driver header."""

    DURATION_SECONDS = 0.72

    def __init__(self, direction: ReplayDriverTransitionDirection) -> None:
        self.direction = direction
        self.elapsed_seconds = 0.0

    @property
    def progress(self) -> float:
        return max(0.0, min(self.elapsed_seconds / self.DURATION_SECONDS, 1.0))

    @property
    def complete(self) -> bool:
        return self.progress >= 1.0

    def update(self, elapsed_seconds: float) -> None:
        self.elapsed_seconds = min(
            self.DURATION_SECONDS,
            self.elapsed_seconds + max(0.0, elapsed_seconds),
        )

    def render(self, surface, race_replay, driver_view) -> None:
        progress = self.progress
        opening = self.direction is ReplayDriverTransitionDirection.OPEN
        first_half = progress < 0.5
        show_driver_page = first_half is not opening
        page_alpha = (1.0 - progress * 2.0) if first_half else (progress - 0.5) * 2.0

        stage = pygame.Surface(surface.get_size())
        replay_header_rect = race_replay.driver_summary_rect(surface.get_size())
        detail_header_rect = driver_view.detail_header_rect(replay_header_rect)
        header_progress = progress if opening else 1.0 - progress
        header_rect = self._lerp_rect(
            replay_header_rect,
            detail_header_rect,
            header_progress,
        )
        if show_driver_page:
            driver_view.render(stage, header_rect=header_rect)
        else:
            race_replay.render(stage)
        pygame.draw.rect(
            stage,
            (0, 0, 0),
            replay_header_rect.union(detail_header_rect),
        )

        surface.fill((0, 0, 0))
        stage.set_alpha(round(255 * max(0.0, min(page_alpha, 1.0))))
        surface.blit(stage, (0, 0))

        detail_header = show_driver_page
        metric_alpha = round(255 * page_alpha)
        race_replay.draw_driver_header(
            surface,
            detail=detail_header,
            final_metrics_alpha=metric_alpha,
            rect=header_rect,
        )

    @staticmethod
    def _lerp_rect(start: pygame.Rect, end: pygame.Rect, amount: float) -> pygame.Rect:
        amount = max(0.0, min(float(amount), 1.0))
        return pygame.Rect(
            round(start.x + (end.x - start.x) * amount),
            round(start.y + (end.y - start.y) * amount),
            max(1, round(start.width + (end.width - start.width) * amount)),
            max(1, round(start.height + (end.height - start.height) * amount)),
        )
