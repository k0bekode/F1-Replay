"""Replay-aware driver statuses, independent from timing-tower drawing."""

from __future__ import annotations

import re
from dataclasses import dataclass

from f1_replay.models.replay_loading import (
    DriverReplaySeries,
    LoadedReplaySession,
)
from f1_replay.models.replay_page import DriverBadgeKind
from f1_replay.timing.driver_lifecycle import DriverLifecycleState


# 
# - page_controller.py ("from f1_replay.replay.driver_status_manager import DriverStatusManager")


_PRIORITY = (
    DriverBadgeKind.FINISHED,
    DriverBadgeKind.PENALTY,
    DriverBadgeKind.INVESTIGATION,
    DriverBadgeKind.PIT,
    DriverBadgeKind.FASTEST_LAP,
    DriverBadgeKind.STOPPED,
    DriverBadgeKind.NO_DATA,
)

PENALTY_DISPLAY_SECONDS = 8.0


@dataclass(frozen=True, slots=True)
class DriverStatusSnapshot:
    statuses: tuple[DriverBadgeKind, ...] = ()
    visible: DriverBadgeKind | None = None
    reason: str = ""


class DriverStatusManager:
    """Combine lifecycle and race-control evidence at timestamp t."""

    def __init__(self, session: LoadedReplaySession) -> None:
        self._events = session.race_control_events

    def at(
        self,
        driver: DriverReplaySeries,
        lifecycle: DriverLifecycleState,
        timestamp: float,
        *,
        fastest_lap: bool = False,
    ) -> DriverStatusSnapshot:
        statuses: set[DriverBadgeKind] = set()
        reason = ""
        lifecycle_badge = {
            DriverLifecycleState.PITTING: DriverBadgeKind.PIT,
            DriverLifecycleState.FINISHED: DriverBadgeKind.FINISHED,
            DriverLifecycleState.STOPPED: DriverBadgeKind.STOPPED,
            DriverLifecycleState.UNKNOWN: DriverBadgeKind.NO_DATA,
        }.get(lifecycle)
        if lifecycle_badge is not None:
            statuses.add(lifecycle_badge)
        if fastest_lap and lifecycle not in {
            DriverLifecycleState.RETIRED,
            DriverLifecycleState.DNS,
        }:
            statuses.add(DriverBadgeKind.FASTEST_LAP)

        investigated = False
        penalty_started_at: float | None = None
        for event in self._events:
            if event.timestamp > timestamp:
                break
            if not _mentions_driver(event.message, driver):
                continue
            message = event.message.upper()
            if any(
                phrase in message
                for phrase in (
                    "NO FURTHER ACTION",
                    "NO FURTHER INVESTIGATION",
                    "INVESTIGATION COMPLETE",
                    "NO PENALTY",
                )
            ):
                investigated = False
                penalty_started_at = None
            elif "PENALTY" in message:
                if any(phrase in message for phrase in ("SERVED", "CLEARED")):
                    penalty_started_at = None
                else:
                    penalty_started_at = event.timestamp
                    investigated = False
                    reason = event.message
            elif any(
                phrase in message
                for phrase in (
                    "INVESTIGATION",
                    "INVESTIGATED",
                    "UNDER REVIEW",
                    "INCIDENT INVOLVING",
                    "WILL BE INVESTIGATED",
                )
            ) or re.search(r"\bNOTED\b", message):
                investigated = True
                reason = event.message
        penalised = (
            penalty_started_at is not None
            and 0 <= timestamp - penalty_started_at < PENALTY_DISPLAY_SECONDS
        )
        if penalised:
            statuses.add(DriverBadgeKind.PENALTY)
        elif investigated:
            statuses.add(DriverBadgeKind.INVESTIGATION)

        ordered = tuple(kind for kind in _PRIORITY if kind in statuses)
        return DriverStatusSnapshot(ordered, ordered[0] if ordered else None, reason)


def _mentions_driver(message: str, driver: DriverReplaySeries) -> bool:
    upper = message.upper()
    code = driver.driver_code.strip().upper()
    number = driver.driver_number.strip().upper()
    if code and re.search(rf"(?<![A-Z0-9]){re.escape(code)}(?![A-Z0-9])", upper):
        return True
    if not number:
        return False
    return bool(
        re.search(
            rf"\bCARS?\s+(?:\d+\s*(?:,|AND|&|/)\s*)*{re.escape(number)}\b",
            upper,
        )
        or re.search(rf"\b{re.escape(number)}\s*\(", upper)
    )
