"""Stable ahead/behind focus for the detailed Driver View."""

from __future__ import annotations

from dataclasses import dataclass

from f1_replay.models.driver_view import RivalSide


# 
# - app.py ("from f1_replay.replay.driver_focus_controller import DriverFocusController")
# - driver_view_adapter.py ("from f1_replay.replay.driver_focus_controller import (")


@dataclass(frozen=True, slots=True)
class RivalCandidate:
    code: str
    side: RivalSide
    gap_seconds: float | None
    team_colour: tuple[int, int, int]


class DriverFocusController:
    """Keep a close rival visible through an overtake without flickering."""

    TRIGGER_SECONDS = 0.650
    RELEASE_SECONDS = 1.100
    OVERTAKE_WATCH_SECONDS = 3.0
    TREND_EPSILON_SECONDS = 0.015
    TRANSITION_DISPLAY_SECONDS = 2.0

    def __init__(self) -> None:
        self._driver_code: str | None = None
        self._focused_code: str | None = None
        self._focused_side: RivalSide | None = None
        self._watch_until = 0.0
        self._last_timestamp: float | None = None
        self._observed: dict[str, tuple[float, float | None, RivalSide]] = {}
        self._motion: dict[str, tuple[str, str | None, float]] = {}

    def reset(self) -> None:
        self._focused_code = None
        self._focused_side = None
        self._watch_until = 0.0
        self._last_timestamp = None
        self._observed.clear()
        self._motion.clear()

    def presentation(
        self,
        candidate: RivalCandidate | None,
        timestamp: float,
    ) -> tuple[str, str | None]:
        """Describe real gap movement and overtakes across consecutive frames."""

        if candidate is None:
            return "stable", None
        previous = self._observed.get(candidate.code)
        existing = self._motion.get(candidate.code, ("stable", None, 0.0))
        if previous is not None and timestamp <= previous[0]:
            return existing[0], existing[1] if timestamp <= existing[2] else None

        trend = "stable"
        transition = existing[1] if timestamp <= existing[2] else None
        transition_until = existing[2]
        if previous is not None and timestamp - previous[0] <= 6.0:
            _, previous_gap, previous_side = previous
            if previous_side is not candidate.side:
                transition = (
                    "OVERTAKE"
                    if candidate.side is RivalSide.AHEAD
                    else "POSITION GAINED"
                )
                transition_until = timestamp + self.TRANSITION_DISPLAY_SECONDS
            elif previous_gap is not None and candidate.gap_seconds is not None:
                change = candidate.gap_seconds - previous_gap
                if change < -self.TREND_EPSILON_SECONDS:
                    trend = "closing"
                elif change > self.TREND_EPSILON_SECONDS:
                    trend = "opening"

        self._observed[candidate.code] = (
            timestamp,
            candidate.gap_seconds,
            candidate.side,
        )
        self._motion[candidate.code] = (trend, transition, transition_until)
        return trend, transition

    def choose(
        self,
        driver_code: str,
        timestamp: float,
        ahead: RivalCandidate | None,
        behind: RivalCandidate | None,
    ) -> tuple[RivalCandidate | None, bool]:
        if self._driver_code != driver_code:
            self._driver_code = driver_code
            self.reset()
        if self._last_timestamp is not None and (
            timestamp < self._last_timestamp or timestamp - self._last_timestamp > 6.0
        ):
            self.reset()
        self._last_timestamp = timestamp
        candidates = {
            candidate.code: candidate for candidate in (ahead, behind) if candidate
        }

        focused = candidates.get(self._focused_code or "")
        if focused is not None:
            if (
                self._focused_side is not None
                and focused.side is not self._focused_side
            ):
                self._watch_until = timestamp + self.OVERTAKE_WATCH_SECONDS
            self._focused_side = focused.side
            close_enough = (
                focused.gap_seconds is not None
                and focused.gap_seconds <= self.RELEASE_SECONDS
            )
            if close_enough or timestamp < self._watch_until:
                return focused, True
            self._focused_code = None
            self._focused_side = None

        close = [
            candidate
            for candidate in (behind, ahead)
            if candidate is not None
            and candidate.gap_seconds is not None
            and candidate.gap_seconds <= self.TRIGGER_SECONDS
        ]
        if close:
            focused = min(close, key=lambda candidate: candidate.gap_seconds or 0.0)
            self._focused_code = focused.code
            self._focused_side = focused.side
            return focused, True
        return behind or ahead, False
