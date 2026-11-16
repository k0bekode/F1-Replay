from datetime import UTC, datetime

import pytest

from f1_replay.models.replay_loading import LoadedReplaySession, LoadedWeekendReplay
from f1_replay.models.replay_session import (
    ReplayOptionAvailability,
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)


def test_full_race_is_the_default_scope() -> None:
    assert ReplayScope.default() is ReplayScope.FULL


def test_session_exposes_stable_fastf1_identifiers() -> None:
    sprint = ReplaySession(ReplaySessionType.SPRINT, 2)
    race = ReplaySession(
        ReplaySessionType.RACE,
        5,
        datetime(2024, 5, 26, 13, 0, tzinfo=UTC),
    )

    assert sprint.fastf1_identifier == "S"
    assert sprint.display_name == "Sprint"
    assert race.fastf1_identifier == "R"
    assert race.display_name == "Grand Prix"


def test_available_option_requires_at_least_one_session() -> None:
    with pytest.raises(ValueError, match="at least one session"):
        ReplayOptionAvailability(ReplayScope.FULL, True)


def test_replay_plan_reports_included_session_types() -> None:
    plan = WeekendReplayPlan(
        season=2024,
        round_number=6,
        event_name="Miami Grand Prix",
        scope=ReplayScope.FULL,
        sessions=(
            ReplaySession(ReplaySessionType.SPRINT, 3),
            ReplaySession(ReplaySessionType.RACE, 5),
        ),
    )

    assert plan.includes_sprint
    assert plan.includes_main_race


def test_loaded_weekend_rejects_a_session_with_the_wrong_identity() -> None:
    planned = ReplaySession(ReplaySessionType.RACE, 5)
    incorrectly_loaded = ReplaySession(ReplaySessionType.QUALIFYING, 4)
    replay_plan = WeekendReplayPlan(
        2024,
        6,
        "Miami Grand Prix",
        ReplayScope.RACE_ONLY,
        (planned,),
    )
    loaded = LoadedReplaySession(
        incorrectly_loaded,
        "Miami Grand Prix",
        (),
        1.0,
        1,
        (),
    )

    with pytest.raises(ValueError, match="identities must match"):
        LoadedWeekendReplay(replay_plan, (loaded,))
