from f1_replay.models.replay_session import (
    ReplayOptionAvailability,
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayAvailability,
)
from f1_replay.ui.app import _plan_from_availability, _replay_ready_message


def availability(*, sprint_available: bool = True) -> WeekendReplayAvailability:
    qualifying = ReplaySession(ReplaySessionType.QUALIFYING, 4)
    sprint = ReplaySession(ReplaySessionType.SPRINT, 3)
    race = ReplaySession(ReplaySessionType.RACE, 5)
    return WeekendReplayAvailability(
        season=2024,
        round_number=6,
        event_name="Miami Grand Prix",
        options=(
            ReplayOptionAvailability(ReplayScope.RACE_ONLY, True, (race,)),
            ReplayOptionAvailability(
                ReplayScope.QUALIFYING_ONLY, True, (qualifying,)
            ),
            ReplayOptionAvailability(
                ReplayScope.SPRINT_ONLY,
                sprint_available,
                (sprint,) if sprint_available else (),
                None if sprint_available else "No Sprint is available.",
            ),
            ReplayOptionAvailability(
                ReplayScope.FULL,
                True,
                (qualifying, sprint, race)
                if sprint_available
                else (qualifying, race),
            ),
        ),
    )


def test_full_selection_hands_off_qualifying_sprint_then_race() -> None:
    plan = _plan_from_availability(availability(), ReplayScope.FULL)

    assert [session.fastf1_identifier for session in plan.sessions] == ["Q", "S", "R"]
    assert _replay_ready_message(plan).startswith(
        "Qualifying + Sprint + Grand Prix"
    )


def test_unavailable_sprint_selection_is_rejected() -> None:
    try:
        _plan_from_availability(
            availability(sprint_available=False),
            ReplayScope.SPRINT_ONLY,
        )
    except ValueError as error:
        assert "No Sprint" in str(error)
    else:
        raise AssertionError("Unavailable Sprint selection should be rejected")


def test_missing_availability_is_rejected() -> None:
    try:
        _plan_from_availability(None, ReplayScope.FULL)
    except ValueError as error:
        assert "unavailable" in str(error)
    else:
        raise AssertionError("Missing availability should be rejected")
