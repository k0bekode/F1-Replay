"""Models used to choose the competitive sessions in a replay."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


# 
# - __init__.py ("from f1_replay.models.replay_session import (")
# - app.py ("from f1_replay.models.replay_session import (")
# - load_controller.py ("from f1_replay.models.replay_session import WeekendReplayPlan")
# - management.py ("from f1_replay.models.replay_session import ReplaySession, ReplaySessionType, ReplayScope, WeekendReplayPlan")
# - page_controller.py ("from f1_replay.models.replay_session import ReplaySessionType")
# - replay_loading.py ("from f1_replay.models.replay_session import ReplaySession, WeekendReplayPlan")
# - replay_repository.py ("from f1_replay.models.replay_session import WeekendReplayPlan, ReplaySession")
# - replay_session_loader.py ("from f1_replay.models.replay_session import ReplaySession, WeekendReplayPlan")
# - result_builder.py ("from f1_replay.models.replay_session import ReplaySessionType")
# - session_identity.py ("from f1_replay.models.replay_session import ReplaySessionType")
# - session_planner.py ("from f1_replay.models.replay_session import (")
# - start_race_popup.py ("from f1_replay.models.replay_session import ReplayScope, WeekendReplayAvailability")


class ReplayScope(str, Enum):
    """The competitive sessions requested by the user."""

    RACE_ONLY = "main_race_only"
    QUALIFYING_ONLY = "qualifying_only"
    SPRINT_ONLY = "sprint_only"
    FULL = "full_race"

    @classmethod
    def default(cls) -> ReplayScope:
        """Return the option which should initially be selected by the UI."""
        return cls.FULL


class ReplaySessionType(str, Enum):
    """A race-like FastF1 session supported by the replay."""

    QUALIFYING = "qualifying"
    SPRINT = "sprint"
    RACE = "race"


@dataclass(frozen=True)
class ReplaySession:
    """A single scheduled session that can form part of a replay plan."""

    session_type: ReplaySessionType
    session_number: int
    scheduled_start: datetime | None = None

    @property
    def fastf1_identifier(self) -> str:
        """Return FastF1's stable short identifier for this session."""

        if self.session_type is ReplaySessionType.QUALIFYING:
            return "Q"
        if self.session_type is ReplaySessionType.SPRINT:
            return "S"
        return "R"

    @property
    def display_name(self) -> str:
        if self.session_type is ReplaySessionType.QUALIFYING:
            return "Qualifying"
        if self.session_type is ReplaySessionType.SPRINT:
            return "Sprint"
        return "Grand Prix"
        
    def get_session_key(self, provider: str, season: int, round_number: int):
        from f1_replay.models.session_identity import SessionKey
        return SessionKey(
            provider=provider,
            season=season,
            round_number=round_number,
            session_type=self.session_type,
        )


@dataclass(frozen=True)
class ReplayOptionAvailability:
    """Whether one replay-scope card can be selected in the popup."""

    scope: ReplayScope
    is_available: bool
    sessions: tuple[ReplaySession, ...] = ()
    unavailable_reason: str | None = None

    def __post_init__(self) -> None:
        if self.is_available and not self.sessions:
            raise ValueError("an available replay option needs at least one session")
        if self.is_available and self.unavailable_reason is not None:
            raise ValueError("an available replay option cannot have an error reason")
        if not self.is_available and self.sessions:
            raise ValueError("an unavailable replay option cannot contain sessions")


@dataclass(frozen=True)
class WeekendReplayAvailability:
    """All choices shown by the Start Race popup for one event."""

    season: int
    round_number: int
    event_name: str
    options: tuple[ReplayOptionAvailability, ...]
    error_message: str | None = None

    def option_for(self, scope: ReplayScope) -> ReplayOptionAvailability:
        """Return the popup option for ``scope``."""

        scope = ReplayScope(scope)
        for option in self.options:
            if option.scope is scope:
                return option
        raise ValueError(f"No availability was provided for {scope.value}")

    @property
    def main_race(self) -> ReplayOptionAvailability:
        return self.option_for(ReplayScope.RACE_ONLY)

    @property
    def sprint(self) -> ReplayOptionAvailability:
        return self.option_for(ReplayScope.SPRINT_ONLY)

    @property
    def full_race(self) -> ReplayOptionAvailability:
        return self.option_for(ReplayScope.FULL)

    @property
    def has_sprint(self) -> bool:
        return self.sprint.is_available


@dataclass(frozen=True)
class WeekendReplayPlan:
    """The ordered session playlist passed to the future replay loader."""

    season: int
    round_number: int
    event_name: str
    scope: ReplayScope
    sessions: tuple[ReplaySession, ...]
    save_requested: bool = False
    saved_only: bool = False
    resume_requested: bool = False
    refresh_requested: bool = False

    def __post_init__(self) -> None:
        if not self.sessions:
            raise ValueError("a replay plan needs at least one session")

    @property
    def includes_sprint(self) -> bool:
        return any(
            session.session_type is ReplaySessionType.SPRINT
            for session in self.sessions
        )

    @property
    def includes_main_race(self) -> bool:
        return any(
            session.session_type is ReplaySessionType.RACE for session in self.sessions
        )
