"""Build sprint-aware replay playlists from FastF1 event schedules."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

import fastf1

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.models.replay_session import (
    ReplayOptionAvailability,
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayAvailability,
    WeekendReplayPlan,
)


# 
# - __init__.py ("from f1_replay.replay.session_planner import (")
# - app.py ("from f1_replay.replay.session_planner import FastF1ReplaySessionPlanner")


class ReplayPlanUnavailableError(RuntimeError):
    """Raised when the requested session playlist cannot be created."""


ScheduleLoader = Callable[..., Any]


class FastF1ReplaySessionPlanner:
    """Discover Race and Sprint sessions without loading telemetry data."""

    def __init__(self, schedule_loader: ScheduleLoader | None = None) -> None:
        self._schedule_loader = schedule_loader or fastf1.get_event_schedule

    def availability_for(
        self,
        race: RaceSummary,
    ) -> WeekendReplayAvailability:
        """Return popup availability, including user-safe failure details."""

        if race.session_names:
            sessions = self._competitive_sessions_from_names(race.session_names)
        else:
            try:
                schedule = self._schedule_loader(
                    race.season,
                    include_testing=False,
                )
                event = self._find_event(schedule, race.round_number)
                sessions = self._competitive_sessions(event)
            # FastF1 can surface networking, cache and backend-specific errors.
            # None of those implementation details should crash the popup.
            except Exception:  # noqa: BLE001
                return self._unavailable(
                    race,
                    "Replay session information could not be loaded. "
                    "Check your connection and try again.",
                )

            if event is None:
                return self._unavailable(
                    race,
                    "This event was not found in the FastF1 schedule.",
                )

        qualifying_session = sessions.get(ReplaySessionType.QUALIFYING)
        race_session = sessions.get(ReplaySessionType.RACE)
        sprint_session = sessions.get(ReplaySessionType.SPRINT)
        race_reason = "The main race is not listed for this event."
        qualifying_reason = "No Qualifying session is available for this event."
        sprint_reason = "No Sprint is available for this event."

        main_option = self._option(
            ReplayScope.RACE_ONLY,
            (race_session,) if race_session is not None else (),
            race_reason,
        )
        qualifying_option = self._option(
            ReplayScope.QUALIFYING_ONLY,
            (qualifying_session,) if qualifying_session is not None else (),
            qualifying_reason,
        )
        sprint_option = self._option(
            ReplayScope.SPRINT_ONLY,
            (sprint_session,) if sprint_session is not None else (),
            sprint_reason,
        )

        full_sessions: tuple[ReplaySession, ...] = ()
        full_reason = race_reason
        if race_session is not None:
            full_reason = qualifying_reason
            if qualifying_session is not None:
                full_sessions = (
                    (qualifying_session, sprint_session, race_session)
                    if sprint_session is not None
                    else (qualifying_session, race_session)
                )

        full_option = self._option(
            ReplayScope.FULL,
            full_sessions,
            full_reason,
        )
        return WeekendReplayAvailability(
            season=race.season,
            round_number=race.round_number,
            event_name=race.event_name,
            options=(main_option, qualifying_option, sprint_option, full_option),
        )

    def plan_for(
        self,
        race: RaceSummary,
        scope: ReplayScope = ReplayScope.FULL,
    ) -> WeekendReplayPlan:
        """Build an ordered session playlist for an available popup choice."""

        try:
            scope = ReplayScope(scope)
        except ValueError as error:
            raise ReplayPlanUnavailableError("Unknown replay type selected.") from error

        availability = self.availability_for(race)
        option = availability.option_for(scope)
        if not option.is_available:
            reason = option.unavailable_reason or availability.error_message
            raise ReplayPlanUnavailableError(
                reason or "The selected replay type is unavailable."
            )
        return WeekendReplayPlan(
            season=race.season,
            round_number=race.round_number,
            event_name=race.event_name,
            scope=scope,
            sessions=option.sessions,
        )

    @staticmethod
    def _find_event(schedule: Any, round_number: int) -> Any | None:
        for _, event in schedule.iterrows():
            try:
                if int(event["RoundNumber"]) == round_number:
                    return event
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
        return None

    @classmethod
    def _competitive_sessions(
        cls,
        event: Any | None,
    ) -> dict[ReplaySessionType, ReplaySession]:
        if event is None:
            return {}

        sessions: dict[ReplaySessionType, ReplaySession] = {}
        for session_number in range(1, 6):
            try:
                raw_name = event[f"Session{session_number}"]
            except (KeyError, TypeError):
                continue
            name = str(raw_name).strip().casefold()
            if name in (
                "qualifying",
                "qualifying 1",
                "qualifying 2",
                "qualifying 3",
                "q1",
                "q2",
                "q3",
            ):
                session_type = ReplaySessionType.QUALIFYING
            elif name == "sprint":
                session_type = ReplaySessionType.SPRINT
            elif name in ("race", "grand prix"):
                session_type = ReplaySessionType.RACE
            else:
                continue
            sessions.setdefault(
                session_type,
                ReplaySession(
                    session_type=session_type,
                    session_number=session_number,
                    scheduled_start=cls._session_date(event, session_number),
                ),
            )
        return sessions

    @staticmethod
    def _competitive_sessions_from_names(
        session_names: tuple[str, ...],
    ) -> dict[ReplaySessionType, ReplaySession]:
        """Use session metadata already fetched by the race catalogue."""

        sessions: dict[ReplaySessionType, ReplaySession] = {}
        for session_number, raw_name in enumerate(session_names, start=1):
            name = raw_name.strip().casefold()
            if name in (
                "qualifying",
                "qualifying 1",
                "qualifying 2",
                "qualifying 3",
                "q1",
                "q2",
                "q3",
            ):
                session_type = ReplaySessionType.QUALIFYING
            elif name == "sprint":
                session_type = ReplaySessionType.SPRINT
            elif name in ("race", "grand prix"):
                session_type = ReplaySessionType.RACE
            else:
                continue
            sessions.setdefault(
                session_type,
                ReplaySession(session_type, session_number),
            )
        return sessions

    @staticmethod
    def _session_date(event: Any, session_number: int) -> datetime | None:
        for suffix in ("DateUtc", "Date"):
            try:
                value = event[f"Session{session_number}{suffix}"]
            except (KeyError, TypeError):
                continue
            if isinstance(value, datetime):
                return value
            converter = getattr(value, "to_pydatetime", None)
            if callable(converter):
                try:
                    converted = converter()
                except (TypeError, ValueError, OverflowError):
                    continue
                if isinstance(converted, datetime):
                    return converted
        return None

    @staticmethod
    def _option(
        scope: ReplayScope,
        sessions: tuple[ReplaySession, ...],
        unavailable_reason: str,
    ) -> ReplayOptionAvailability:
        if sessions:
            return ReplayOptionAvailability(scope, True, sessions)
        return ReplayOptionAvailability(
            scope,
            False,
            unavailable_reason=unavailable_reason,
        )

    @classmethod
    def _unavailable(
        cls,
        race: RaceSummary,
        message: str,
    ) -> WeekendReplayAvailability:
        return WeekendReplayAvailability(
            season=race.season,
            round_number=race.round_number,
            event_name=race.event_name,
            options=tuple(
                ReplayOptionAvailability(
                    scope,
                    False,
                    unavailable_reason=message,
                )
                for scope in (
                    ReplayScope.RACE_ONLY,
                    ReplayScope.QUALIFYING_ONLY,
                    ReplayScope.SPRINT_ONLY,
                    ReplayScope.FULL,
                )
            ),
            error_message=message,
        )
