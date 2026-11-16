from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from f1_replay.database.replay_repository import ReplayRepository
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)


@pytest.fixture
def plan():
    return WeekendReplayPlan(
        season=2026,
        round_number=12,
        event_name="Dutch Grand Prix",
        scope=ReplayScope.FULL,
        sessions=(
            ReplaySession(ReplaySessionType.QUALIFYING, 4),
            ReplaySession(ReplaySessionType.SPRINT, 3),
            ReplaySession(ReplaySessionType.RACE, 5),
        ),
    )


def test_loads_only_requested_session(plan):
    repository = ReplayRepository(Mock())
    sprint = plan.sessions[1]
    sprint_key = sprint.get_session_key("fastf1", plan.season, plan.round_number)
    saved_session = object()
    repository.load_weekend = Mock(
        return_value=SimpleNamespace(sessions=(saved_session,))
    )

    result = repository.load_session(plan, sprint_key)

    assert result is saved_session
    repository.load_weekend.assert_called_once_with(
        replace(plan, sessions=(sprint,))
    )
    assert len(plan.sessions) == 3


def test_missing_session_returns_none(plan):
    repository = ReplayRepository(Mock())
    repository.load_weekend = Mock(return_value=None)
    sprint_key = plan.sessions[1].get_session_key("fastf1", plan.season, plan.round_number)

    assert repository.load_session(plan, sprint_key) is None

def test_empty_returned_sessions_raises_error(plan):
    repository = ReplayRepository(Mock())
    repository.load_weekend = Mock(
        return_value=SimpleNamespace(sessions=())
    )
    qualifying_key = plan.sessions[0].get_session_key("fastf1", plan.season, plan.round_number)

    with pytest.raises(ValueError, match="Expected exactly one"):
        repository.load_session(plan, qualifying_key)


def test_rejects_session_outside_plan(plan):
    from dataclasses import replace
    race_only_plan = replace(plan, sessions=(plan.sessions[2],))
    repository = ReplayRepository(Mock())
    repository.load_weekend = Mock()
    other_session = ReplaySession(ReplaySessionType.SPRINT, 99)
    other_key = other_session.get_session_key("fastf1", race_only_plan.season, race_only_plan.round_number)

    with pytest.raises(ValueError, match="must belong"):
        repository.load_session(race_only_plan, other_key)

    repository.load_weekend.assert_not_called()


def test_database_error_is_not_treated_as_missing(plan):
    repository = ReplayRepository(Mock())
    repository.load_weekend = Mock(
        side_effect=RuntimeError("Simulated database failure")
    )
    sprint_key = plan.sessions[1].get_session_key("fastf1", plan.season, plan.round_number)

    with pytest.raises(RuntimeError, match="Simulated database failure"):
        repository.load_session(plan, sprint_key)

