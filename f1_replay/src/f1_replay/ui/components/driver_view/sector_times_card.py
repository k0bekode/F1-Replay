"""Shared live sector card for race, sprint, and qualifying Driver View."""

from __future__ import annotations

from math import sin

import pygame

from f1_replay.models.sector_timing import DriverSectorFrame, SectorPerformance
from f1_replay.ui.components.driver_view.primitives import GREEN, MUTED, RED, WHITE, panel
from f1_replay.ui.replay_theme import FontBook


# 
# - driver_view.py ("from f1_replay.ui.components.driver_view.sector_times_card import SectorTimesCard")


class SectorTimesCard:
    PURPLE = (200, 97, 255)
    YELLOW = (255, 218, 0)

    def __init__(self, fonts: FontBook | None = None) -> None:
        self.fonts = fonts or FontBook()
        self._token = ""
        self._pulse_started_ms = 0

    def draw(self, surface, rect, timing: DriverSectorFrame, scale=1.0) -> None:
        panel(surface, rect, border=False)
        if timing.latest_completion_token != self._token:
            if self._token:
                self._pulse_started_ms = pygame.time.get_ticks()
            self._token = timing.latest_completion_token
        title = self.fonts.get(round(12 * scale)).render("SECTOR TIMES", True, MUTED)
        surface.blit(title, title.get_rect(midtop=(rect.centerx, rect.y + round(9 * scale))))
        column_width = rect.width / 3
        age = (pygame.time.get_ticks() - self._pulse_started_ms) / 1000.0
        pulse_sector = timing.latest_completed_sector if 0 <= age < 1.0 else None
        if pulse_sector is not None and not timing.sectors[pulse_sector - 1].completed:
            pulse_sector = None
        pulse = 0.5 + 0.5 * abs(sin(age * 18.0)) if pulse_sector else 0.0
        for index, sector in enumerate(timing.sectors):
            x = round(rect.x + column_width * (index + 0.5))
            colour = self._colour(sector.performance)
            if pulse and sector.number == pulse_sector:
                intensity = 0.58 + 0.42 * pulse
                colour = tuple(round(channel * intensity) for channel in colour)
            label_colour = self.label_colour(sector, pulse_sector, colour)
            label = self.fonts.get(round(10 * scale)).render(f"S{sector.number}", True, label_colour)
            surface.blit(label, label.get_rect(midtop=(x, rect.y + round(31 * scale))))
            value = sector.official_time_seconds if sector.completed else sector.elapsed_seconds
            text = "--.---" if value is None else f"{value:.3f}"
            timing_image = self.fonts.get(round(18 * scale)).render(text, True, colour)
            surface.blit(timing_image, timing_image.get_rect(midtop=(x, rect.y + round(52 * scale))))
            delta = self._delta(sector.delta_seconds, value)
            delta_image = self.fonts.get(round(9 * scale)).render(delta, True, colour)
            surface.blit(delta_image, delta_image.get_rect(midtop=(x, rect.y + round(82 * scale))))

    @classmethod
    def _colour(cls, performance):
        return {
            SectorPerformance.SESSION_BEST: cls.PURPLE,
            SectorPerformance.PERSONAL_BEST: GREEN,
            SectorPerformance.MATCHED: WHITE,
            SectorPerformance.SLOWER: cls.YELLOW,
            SectorPerformance.INVALID: RED,
        }.get(performance, MUTED)

    @staticmethod
    def label_colour(sector, pulse_sector, display_colour):
        return (
            display_colour
            if sector.active or sector.completed or sector.number == pulse_sector
            else MUTED
        )

    @staticmethod
    def _delta(delta, value):
        if delta is None:
            return "NO PREVIOUS" if value is not None else ""
        return "0.000" if abs(delta) < 0.0005 else f"{delta:+.3f}"
