"""Stateful timing-tower row movement, separate from tower rendering."""

from __future__ import annotations

from dataclasses import dataclass

from f1_replay.models.replay_page import PositionMovementDirection


# 
# - page_controller.py ("from f1_replay.replay.timing_tower_position_changes import (")


@dataclass(frozen=True, slots=True)
class PositionMovement:
    previous_position: int
    current_position: int
    direction: PositionMovementDirection
    progress: float


@dataclass(slots=True)
class _Animation:
    previous_position: int
    current_position: int
    remaining: float


class TimingTowerPositionChanges:
    """Detect reliable swaps and keep short real-time row animations."""

    def __init__(self, duration_seconds: float = 0.8) -> None:
        self.duration_seconds = duration_seconds
        self._previous: dict[str, int] = {}
        self._eligible: set[str] = set()
        self._animations: dict[str, _Animation] = {}

    def reset(self, positions: dict[str, int], eligible_codes: set[str]) -> None:
        self._previous = dict(positions)
        self._eligible = set(eligible_codes)
        self._animations.clear()

    def update(self, elapsed_seconds: float) -> None:
        expired = []
        for code, animation in self._animations.items():
            animation.remaining = max(0.0, animation.remaining - elapsed_seconds)
            if animation.remaining <= 0:
                expired.append(code)
        for code in expired:
            del self._animations[code]

    def observe(
        self,
        positions: dict[str, int],
        eligible_codes: set[str],
        *,
        allow_animation: bool = True,
    ) -> dict[str, PositionMovement]:
        if not self._previous:
            self.reset(positions, eligible_codes)
            return {}
        changes = {
            code: (self._previous[code], position)
            for code, position in positions.items()
            if code in self._previous
            and code in eligible_codes
            and code in self._eligible
            and self._previous[code] != position
        }
        # Large classification rewrites are feed corrections/restarts rather
        # than readable overtakes, so settle them without animating every row.
        if allow_animation and 0 < len(changes) <= 8:
            for code, (previous, current) in changes.items():
                self._animations[code] = _Animation(
                    previous, current, self.duration_seconds
                )
        self._previous = dict(positions)
        self._eligible = set(eligible_codes)
        return self.active()

    def active(self) -> dict[str, PositionMovement]:
        result = {}
        for code, animation in self._animations.items():
            progress = 1.0 - animation.remaining / self.duration_seconds
            result[code] = PositionMovement(
                animation.previous_position,
                animation.current_position,
                PositionMovementDirection.UP
                if animation.current_position < animation.previous_position
                else PositionMovementDirection.DOWN,
                min(1.0, max(0.0, progress)),
            )
        return result
