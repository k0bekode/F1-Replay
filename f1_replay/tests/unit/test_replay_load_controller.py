from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    ReplayLoadError,
    ReplayLoadOutcome,
    ReplayLoadPresentation,
    ReplayLoadProgress,
    ReplayLoadStage,
    ReplayLoadStageState,
    ReplayRequest,
)
from f1_replay.models.replay_session import (
    ReplayScope,
    ReplaySession,
    ReplaySessionType,
    WeekendReplayPlan,
)
from f1_replay.replay.load_controller import ReplayLoadController


def plan() -> WeekendReplayPlan:
    return WeekendReplayPlan(
        2024,
        1,
        "Bahrain Grand Prix",
        ReplayScope.RACE_ONLY,
        (ReplaySession(ReplaySessionType.RACE, 5),),
    )


def request() -> ReplayRequest:
    import uuid
    from f1_replay.models.replay_loading import SessionLoadDecision
    p = plan()
    d = SessionLoadDecision(p.sessions[0].get_session_key("fastf1", 2024, 1), "local", False)
    return ReplayRequest(uuid.uuid4(), p, (d,))


def presentation() -> ReplayLoadPresentation:
    return ReplayLoadPresentation("Find A", "Load B", "Wrap C", "Process D")


def loaded_replay() -> LoadedWeekendReplay:
    session = LoadedReplaySession(
        plan().sessions[0],
        plan().event_name,
        (DriverReplaySeries("VER", "Max Verstappen", "Red Bull", None, ()),),
        10.0,
        1,
        ("position",),
    )
    return LoadedWeekendReplay(plan(), (session,))


class SuccessfulLoader:
    def load(self, selected_plan, progress=None):
        for stage in ReplayLoadStage.ordered():
            progress(ReplayLoadProgress(stage, ReplayLoadStageState.ACTIVE))
            progress(ReplayLoadProgress(stage, ReplayLoadStageState.COMPLETE))
        return loaded_replay()


class FailedLoader:
    def load(self, selected_plan, progress=None):
        progress(
            ReplayLoadProgress(
                ReplayLoadStage.LOADING,
                ReplayLoadStageState.ACTIVE,
            )
        )
        raise ReplayLoadError("Friendly failure")


class ProductionSizedLoader:
    """Return enough unique samples to exercise the process queue hand-off."""

    def load(self, selected_plan, progress=None):
        for stage in ReplayLoadStage.ordered():
            progress(ReplayLoadProgress(stage, ReplayLoadStageState.ACTIVE))
            progress(ReplayLoadProgress(stage, ReplayLoadStageState.COMPLETE))
        samples = tuple(
            DriverReplaySample(
                timestamp=float(index),
                x_coordinate=float(index % 1000),
                y_coordinate=float(index % 700),
                speed_kmh=250.0,
                lap_number=1 + index // 5000,
                race_position=1,
            )
            for index in range(105_000)
        )
        session = LoadedReplaySession(
            plan().sessions[0],
            plan().event_name,
            (
                DriverReplaySeries(
                    "VER",
                    "Max Verstappen",
                    "Red Bull",
                    None,
                    samples,
                ),
            ),
            105_000.0,
            21,
            ("position",),
        )
        return LoadedWeekendReplay(plan(), (session,))


def poll_until_done(controller: ReplayLoadController):
    # Windows spawn imports the test module in a fresh interpreter and can take
    # longer than ten seconds on slower development machines.
    deadline = monotonic() + 45.0
    while monotonic() < deadline:
        snapshot = controller.poll()
        if snapshot.outcome in (ReplayLoadOutcome.READY, ReplayLoadOutcome.FAILED):
            return snapshot
        sleep(0.005)
    raise AssertionError("background loader did not finish")


def test_controller_keeps_labels_stable_and_returns_loaded_result() -> None:
    controller = ReplayLoadController(
        SuccessfulLoader(),
        presentation_factory=presentation,
    )
    try:
        initial = controller.start(request())
        complete = poll_until_done(controller)

        assert complete.outcome is ReplayLoadOutcome.READY
        assert complete.presentation == initial.presentation
        assert complete.loaded_replay is not None
        assert all(
            complete.state_for(stage) is ReplayLoadStageState.COMPLETE
            for stage in ReplayLoadStage.ordered()
        )
    finally:
        controller.close()


def test_controller_exposes_safe_failure_and_retry_uses_new_operation() -> None:
    controller = ReplayLoadController(
        FailedLoader(),
        presentation_factory=presentation,
    )
    try:
        first = controller.start(request())
        failed = poll_until_done(controller)
        retried = controller.start(request())

        assert failed.outcome is ReplayLoadOutcome.FAILED
        assert failed.failure_reason == "Friendly failure"
        assert retried.operation_id > first.operation_id
        assert all(
            retried.state_for(stage) is ReplayLoadStageState.PENDING
            for stage in ReplayLoadStage.ordered()
        )
    finally:
        controller.close()


def test_controller_can_isolate_loader_in_a_process() -> None:
    controller = ReplayLoadController(
        SuccessfulLoader(),
        presentation_factory=presentation,
        isolate_loader=True,
    )
    try:
        controller.start(request())
        complete = poll_until_done(controller)

        assert complete.outcome is ReplayLoadOutcome.READY
        assert complete.loaded_replay == loaded_replay()
    finally:
        controller.close()


def test_isolated_controller_returns_a_production_sized_replay() -> None:
    controller = ReplayLoadController(
        ProductionSizedLoader(),
        presentation_factory=presentation,
        isolate_loader=True,
    )
    try:
        controller.start(request())
        complete = poll_until_done(controller)

        assert complete.outcome is ReplayLoadOutcome.READY
        assert complete.loaded_replay is not None
        assert complete.loaded_replay.sessions[0].sample_count == 105_000
    finally:
        controller.close()
from time import monotonic, sleep
