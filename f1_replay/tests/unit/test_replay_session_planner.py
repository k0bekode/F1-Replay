from datetime import UTC, date, datetime

import pytest

from f1_replay.importers.race_catalog import RaceSummary
from f1_replay.models.replay_session import ReplayScope, ReplaySessionType
from f1_replay.replay.session_planner import (
    FastF1ReplaySessionPlanner,
    ReplayPlanUnavailableError,
)


class FakeSchedule:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self.rows = rows

    def iterrows(self):
        return iter(enumerate(self.rows))


def selected_race(round_number: int = 6) -> RaceSummary:
    return RaceSummary(
        season=2024,
        round_number=round_number,
        event_name="Miami Grand Prix",
        event_date=date(2024, 5, 5),
        country="United States",
        location="Miami",
    )


def planner_for(rows: list[dict[str, object]]) -> FastF1ReplaySessionPlanner:
    def load_schedule(season: int, *, include_testing: bool):
        assert season == 2024
        assert include_testing is False
        return FakeSchedule(rows)

    return FastF1ReplaySessionPlanner(load_schedule)


def conventional_event() -> dict[str, object]:
    return {
        "RoundNumber": 6,
        "Session1": "Practice 1",
        "Session2": "Practice 2",
        "Session3": "Practice 3",
        "Session4": "Qualifying",
        "Session5": "Race",
        "Session5DateUtc": datetime(2024, 5, 5, 20, 0, tzinfo=UTC),
    }


def sprint_event() -> dict[str, object]:
    return {
        "RoundNumber": 6,
        "Session1": "Practice 1",
        "Session2": "Sprint Qualifying",
        "Session3": "Sprint",
        "Session3DateUtc": datetime(2024, 5, 4, 16, 0, tzinfo=UTC),
        "Session4": "Qualifying",
        "Session5": "Race",
        "Session5DateUtc": datetime(2024, 5, 5, 20, 0, tzinfo=UTC),
    }


def test_conventional_weekend_disables_only_sprint_option() -> None:
    availability = planner_for([conventional_event()]).availability_for(
        selected_race()
    )

    assert availability.main_race.is_available
    assert not availability.sprint.is_available
    assert availability.sprint.unavailable_reason == (
        "No Sprint is available for this event."
    )
    assert availability.full_race.is_available
    assert [session.session_type for session in availability.full_race.sessions] == [
        ReplaySessionType.QUALIFYING,
        ReplaySessionType.RACE,
    ]
    assert not availability.has_sprint


def test_sprint_weekend_full_plan_is_qualifying_sprint_then_race() -> None:
    plan = planner_for([sprint_event()]).plan_for(
        selected_race(),
        ReplayScope.FULL,
    )

    assert [session.session_type for session in plan.sessions] == [
        ReplaySessionType.QUALIFYING,
        ReplaySessionType.SPRINT,
        ReplaySessionType.RACE,
    ]
    assert [session.session_number for session in plan.sessions] == [4, 3, 5]
    assert plan.sessions[1].scheduled_start == datetime(
        2024, 5, 4, 16, 0, tzinfo=UTC
    )
    assert plan.includes_sprint
    assert plan.includes_main_race


def test_individual_scopes_create_exactly_one_session_plans() -> None:
    planner = planner_for([sprint_event()])

    race_plan = planner.plan_for(
        selected_race(), ReplayScope.RACE_ONLY
    )
    sprint_plan = planner.plan_for(selected_race(), ReplayScope.SPRINT_ONLY)
    qualifying_plan = planner.plan_for(
        selected_race(), ReplayScope.QUALIFYING_ONLY
    )

    assert [item.session_type for item in race_plan.sessions] == [
        ReplaySessionType.RACE
    ]
    assert [item.session_type for item in sprint_plan.sessions] == [
        ReplaySessionType.SPRINT
    ]
    assert [item.session_type for item in qualifying_plan.sessions] == [
        ReplaySessionType.QUALIFYING
    ]


def test_plan_defaults_to_full_race() -> None:
    plan = planner_for([sprint_event()]).plan_for(selected_race())

    assert plan.scope is ReplayScope.FULL
    assert len(plan.sessions) == 3


def test_embedded_catalogue_sessions_avoid_a_second_schedule_request() -> None:
    def unexpected_request(*_args, **_kwargs):
        raise AssertionError("schedule loader should not be called")

    race = selected_race()
    race = RaceSummary(
        season=race.season,
        round_number=race.round_number,
        event_name=race.event_name,
        event_date=race.event_date,
        country=race.country,
        location=race.location,
        event_format="sprint_qualifying",
        session_names=(
            "Practice 1",
            "Sprint Qualifying",
            "Sprint",
            "Qualifying",
            "Race",
        ),
    )

    availability = FastF1ReplaySessionPlanner(
        unexpected_request
    ).availability_for(race)

    assert availability.has_sprint
    assert availability.full_race.is_available
    assert [item.session_type for item in availability.full_race.sessions] == [
        ReplaySessionType.QUALIFYING,
        ReplaySessionType.SPRINT,
        ReplaySessionType.RACE,
    ]


def test_sprint_detection_uses_session_name_not_event_format_or_slot() -> None:
    old_sprint_format = {
        "RoundNumber": 6,
        "EventFormat": "sprint",
        "Session1": "Practice 1",
        "Session2": "Qualifying",
        "Session3": "Practice 2",
        "Session4": "Sprint",
        "Session5": "Race",
    }

    availability = planner_for([old_sprint_format]).availability_for(
        selected_race()
    )

    assert availability.has_sprint
    assert availability.sprint.sessions[0].session_number == 4


def test_schedule_backend_failure_returns_safe_unavailable_state() -> None:
    def offline(*_args, **_kwargs):
        raise ConnectionError("backend token and internal details")

    availability = FastF1ReplaySessionPlanner(offline).availability_for(
        selected_race()
    )

    assert availability.error_message is not None
    assert "connection" in availability.error_message.casefold()
    assert "backend token" not in availability.error_message
    assert all(not option.is_available for option in availability.options)


def test_event_missing_from_schedule_returns_safe_unavailable_state() -> None:
    availability = planner_for([conventional_event()]).availability_for(
        selected_race(round_number=7)
    )

    assert availability.error_message == (
        "This event was not found in the FastF1 schedule."
    )
    assert all(not option.is_available for option in availability.options)


def test_unavailable_sprint_cannot_be_planned() -> None:
    planner = planner_for([conventional_event()])

    with pytest.raises(ReplayPlanUnavailableError, match="No Sprint"):
        planner.plan_for(selected_race(), ReplayScope.SPRINT_ONLY)


def test_rows_with_invalid_round_values_are_ignored() -> None:
    malformed = {"RoundNumber": "not-a-round", "Session5": "Race"}

    availability = planner_for([malformed]).availability_for(selected_race())

    assert availability.error_message is not None
    assert "not found" in availability.error_message
