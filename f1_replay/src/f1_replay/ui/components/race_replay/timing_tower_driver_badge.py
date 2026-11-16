"""Dedicated timing-tower driver badge renderer using assets/status."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pygame

from f1_replay.models.replay_page import DriverBadgeKind
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.replay_theme import FontBook


# 
# - timing_tower.py ("from f1_replay.ui.components.race_replay.timing_tower_driver_badge import (")


_ASSETS = {
    DriverBadgeKind.PIT: "Pit - timeing_tower.png",
    DriverBadgeKind.INVESTIGATION: "Investigation - timeing_tower.png",
    DriverBadgeKind.PENALTY: "Penalty- timeing_tower.png",
    DriverBadgeKind.FASTEST_LAP: "Fastest Lap - timeing_tower.png",
    DriverBadgeKind.FINISHED: "Flag - timing_tower.png",
}
_LABELS = {
    DriverBadgeKind.PENALTY: "PEN",
    DriverBadgeKind.INVESTIGATION: "INV",
    DriverBadgeKind.PIT: "PIT",
    DriverBadgeKind.FINISHED: "FIN",
    DriverBadgeKind.FASTEST_LAP: "FL",
    DriverBadgeKind.STOPPED: "STOP",
    DriverBadgeKind.NO_DATA: "N/D",
}
_COLOURS = {
    DriverBadgeKind.PENALTY: (255, 50, 50),
    DriverBadgeKind.INVESTIGATION: (255, 213, 0),
    DriverBadgeKind.PIT: (235, 235, 235),
    DriverBadgeKind.FINISHED: (235, 235, 235),
    DriverBadgeKind.FASTEST_LAP: (194, 84, 255),
    DriverBadgeKind.STOPPED: (190, 194, 202),
    DriverBadgeKind.NO_DATA: (135, 140, 150),
}

_RETRACT_SECONDS = 0.28
_EXTEND_SECONDS = 0.32


@dataclass(frozen=True, slots=True)
class AnimatedDriverBadge:
    badge: DriverBadgeKind | None
    reveal: float = 0.0


@dataclass(slots=True)
class _BadgeAnimationState:
    settled: DriverBadgeKind | None
    target: DriverBadgeKind | None
    outgoing: DriverBadgeKind | None
    started_at: float


class TimingTowerBadgeAnimator:
    """Retract the old badge before extending its priority replacement."""

    def __init__(self) -> None:
        self._states: dict[str, _BadgeAnimationState] = {}

    def resolve(
        self,
        driver_code: str,
        target: DriverBadgeKind | None,
        now: float,
    ) -> AnimatedDriverBadge:
        state = self._states.get(driver_code)
        if state is None:
            self._states[driver_code] = _BadgeAnimationState(target, target, None, now)
            return AnimatedDriverBadge(target, 1.0 if target is not None else 0.0)
        if target != state.target:
            state.outgoing = state.settled
            state.target = target
            state.started_at = now

        age = max(0.0, now - state.started_at)
        if state.outgoing is not None and age < _RETRACT_SECONDS:
            return AnimatedDriverBadge(
                state.outgoing,
                1.0 - age / _RETRACT_SECONDS,
            )
        incoming_age = age - (_RETRACT_SECONDS if state.outgoing is not None else 0.0)
        if state.target is not None and incoming_age < _EXTEND_SECONDS:
            return AnimatedDriverBadge(
                state.target,
                max(0.0, incoming_age / _EXTEND_SECONDS),
            )
        state.settled = state.target
        state.outgoing = None
        return AnimatedDriverBadge(
            state.settled,
            1.0 if state.settled is not None else 0.0,
        )


class TimingTowerDriverBadge:
    """Load, clean, cache and draw the highest-priority driver badge."""

    def __init__(self, fonts: FontBook | None = None) -> None:
        self._fonts = fonts or FontBook()
        self._sources: dict[DriverBadgeKind, pygame.Surface | None] = {}
        self._scaled: dict[tuple[DriverBadgeKind, int, int], pygame.Surface | None] = {}

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        badge: DriverBadgeKind | None,
        *,
        reveal: float = 1.0,
        edge_x: int | None = None,
    ) -> None:
        reveal = min(1.0, max(0.0, reveal))
        if (
            badge is None
            or badge not in _ASSETS
            or rect.width < 1
            or rect.height < 1
            or reveal <= 0
        ):
            return
        badge_surface = pygame.Surface(rect.size, pygame.SRCALPHA)
        image = self._image(badge, rect.width, rect.height)
        if image is not None:
            badge_surface.blit(
                image, image.get_rect(center=badge_surface.get_rect().center)
            )
        else:
            size = max(7, min(rect.height - 2, round(rect.width * 0.34)))
            font = self._fonts.get(size)
            label = font.render(_LABELS[badge], True, _COLOURS[badge])
            if label.get_width() > rect.width:
                ratio = rect.width / label.get_width()
                label = pygame.transform.smoothscale(
                    label, (rect.width, max(1, round(label.get_height() * ratio)))
                )
            badge_surface.blit(
                label, label.get_rect(center=badge_surface.get_rect().center)
            )

        target_left = rect.x
        hidden_distance = rect.width + max(0, rect.x - (edge_x or rect.x))
        left = target_left - round((1.0 - reveal) * hidden_distance)
        previous_clip = surface.get_clip()
        if edge_x is not None:
            surface.set_clip(
                previous_clip.clip(
                    pygame.Rect(
                        edge_x,
                        rect.y,
                        max(0, surface.get_width() - edge_x),
                        rect.height,
                    )
                )
            )
        surface.blit(badge_surface, (left, rect.y))
        surface.set_clip(previous_clip)

    def _image(
        self, badge: DriverBadgeKind, maximum_width: int, maximum_height: int
    ) -> pygame.Surface | None:
        key = (badge, maximum_width, maximum_height)
        if key in self._scaled:
            return self._scaled[key]
        source = self._source(badge)
        if source is None:
            self._scaled[key] = None
            return None
        ratio = min(
            maximum_width / source.get_width(), maximum_height / source.get_height()
        )
        image = pygame.transform.smoothscale(
            source,
            (
                max(1, round(source.get_width() * ratio)),
                max(1, round(source.get_height() * ratio)),
            ),
        )
        self._scaled[key] = image
        return image

    def _source(self, badge: DriverBadgeKind) -> pygame.Surface | None:
        if badge in self._sources:
            return self._sources[badge]
        filename = _ASSETS.get(badge)
        if filename is None:
            self._sources[badge] = None
            return None
        try:
            # Preserve the supplied badge background: it is part of the
            # timing-tower design, not removable image padding.
            source = pygame.image.load(
                str(resolve_asset(Path("status") / filename))
            ).convert_alpha()
        except (FileNotFoundError, OSError, pygame.error):
            source = None
        self._sources[badge] = source
        return source
