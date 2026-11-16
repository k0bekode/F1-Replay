"""Fluid three-sector pills used by the timing tower."""

from __future__ import annotations

import pygame

from f1_replay.models.sector_timing import DriverSectorFrame, SectorPerformance


# 
# - timing_tower.py ("from f1_replay.ui.components.race_replay.sector_progress_pills import (")


COLOURS = {
    SectorPerformance.SESSION_BEST: (191, 82, 255),
    SectorPerformance.PERSONAL_BEST: (38, 202, 101),
    SectorPerformance.MATCHED: (238, 238, 238),
    SectorPerformance.SLOWER: (255, 216, 77),
    SectorPerformance.INVALID: (236, 22, 31),
    SectorPerformance.NOT_SET: (42, 48, 57),
}


class SectorProgressPills:
    @staticmethod
    def pulse_colour(base, pulse: float):
        intensity = 0.58 + 0.42 * max(0.0, min(1.0, pulse))
        return tuple(round(value * intensity) for value in base)

    def draw(self, surface, rect, timing: DriverSectorFrame, pulse: float = 0.0) -> None:
        if not isinstance(surface, pygame.Surface):
            return
        gap = max(2, rect.height // 2)
        width = max(1, (rect.width - gap * 2) // 3)
        radius = max(1, rect.height // 2)
        for index, sector in enumerate(timing.sectors):
            pill = pygame.Rect(rect.x + index * (width + gap), rect.y, width, rect.height)
            pygame.draw.rect(surface, (31, 37, 46), pill, border_radius=radius)
            filled_width = round(pill.width * sector.progress)
            if filled_width:
                fill = pygame.Rect(pill.x, pill.y, max(1, filled_width), pill.height)
                pygame.draw.rect(surface, COLOURS[sector.performance], fill, border_radius=radius)
            if pulse > 0 and sector.number == timing.latest_completed_sector:
                base = COLOURS[timing.latest_completed_performance]
                colour = self.pulse_colour(base, pulse)
                pygame.draw.rect(
                    surface,
                    colour,
                    pill,
                    border_radius=radius,
                )
