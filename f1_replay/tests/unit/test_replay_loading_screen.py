import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.models.replay_loading import (
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    ReplayLoadError,
    ReplayLoadOutcome,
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
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.replay_loading import ReplayLoadingScreen


class WaitingLoader:
    def load(self, selected_plan, progress=None):
        raise ReplayLoadError("Fixture failure")


class SuccessfulLoader:
    def load(self, request, progress=None):
        for stage in ReplayLoadStage.ordered():
            progress(ReplayLoadProgress(stage, ReplayLoadStageState.ACTIVE))
            progress(ReplayLoadProgress(stage, ReplayLoadStageState.COMPLETE))
        session = LoadedReplaySession(
            request.plan.sessions[0],
            request.plan.event_name,
            (DriverReplaySeries("NOR", "Lando Norris", "McLaren", None, ()),),
            10.0,
            1,
            ("position",),
        )
        return LoadedWeekendReplay(request.plan, (session,))


@pytest.fixture(autouse=True)
def pygame_display():
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


def plan() -> WeekendReplayPlan:
    return WeekendReplayPlan(
        2024,
        6,
        "Miami Grand Prix",
        ReplayScope.RACE_ONLY,
        (ReplaySession(ReplaySessionType.RACE, 5),),
    )


def request() -> ReplayRequest:
    import uuid
    from f1_replay.models.replay_loading import SessionLoadDecision
    p = plan()
    d = SessionLoadDecision(p.sessions[0].get_session_key("fastf1", 2024, 6), "local", False)
    return ReplayRequest(uuid.uuid4(), p, (d,))


def test_global_video_off_uses_static_loading_image() -> None:
    controller = ReplayLoadController(WaitingLoader())
    screen = ReplayLoadingScreen(
        request(),
        controller,
        app_settings=AppSettings(video_background=False),
    )
    try:
        surface = pygame.Surface(screen.DESIGN_SIZE)
        screen.render(surface)

        assert screen._video is None
        assert surface.get_bounding_rect().size == screen.DESIGN_SIZE
    finally:
        screen.close()


def test_retry_reuses_request_and_its_save_decisions():
    from unittest.mock import Mock
    controller = Mock()
    selected = ReplayRequest.from_plan(plan())
    screen = ReplayLoadingScreen(selected, controller,
        app_settings=AppSettings(video_background=False))
    try:
        screen.retry()
        assert controller.start.call_count == 2
        assert all(call.args[0] is selected for call in controller.start.call_args_list)
    finally:
        screen.close()


def test_default_loading_media_prefers_optimized_video() -> None:
    controller = ReplayLoadController(WaitingLoader())
    screen = ReplayLoadingScreen(
        request(),
        controller,
        app_settings=AppSettings(video_background=False),
    )
    try:
        assert screen.video_path.name == "Loading Video.optimized.mp4"
    finally:
        screen.close()


def test_undecodable_video_falls_back_to_still(tmp_path) -> None:
    corrupt_video = tmp_path / "broken.mp4"
    corrupt_video.write_bytes(b"not a video")
    controller = ReplayLoadController(WaitingLoader())
    screen = ReplayLoadingScreen(
        request(),
        controller,
        app_settings=AppSettings(video_background=True),
        video_path=corrupt_video,
    )
    try:
        assert screen._video is None
        assert screen.video_fallback_reason is not None
    finally:
        screen.close()


def test_completed_stages_are_deliberately_held_before_transition() -> None:
    controller = ReplayLoadController(SuccessfulLoader())
    screen = ReplayLoadingScreen(
        request(),
        controller,
        app_settings=AppSettings(video_background=False),
    )
    try:
        for _ in range(1000):
            snapshot = screen.update(0.0)
            if snapshot.outcome is ReplayLoadOutcome.READY:
                break
        else:
            raise AssertionError("background loader did not finish")

        assert not screen.ready_for_transition
        assert (
            screen.presentation_state_for(ReplayLoadStage.FINDING)
            is ReplayLoadStageState.ACTIVE
        )

        for index, stage in enumerate(ReplayLoadStage.ordered()):
            screen.update(screen.MINIMUM_ACTIVE_SECONDS + 0.01)
            assert screen.presentation_state_for(stage) is ReplayLoadStageState.COMPLETE
            assert not screen.ready_for_transition
            screen.update(screen.COMPLETION_DWELL_SECONDS + 0.01)
            if index < len(ReplayLoadStage.ordered()) - 1:
                next_stage = ReplayLoadStage.ordered()[index + 1]
                assert (
                    screen.presentation_state_for(next_stage)
                    is ReplayLoadStageState.ACTIVE
                )
        assert screen.ready_for_transition
    finally:
        screen.close()


def test_completed_tick_uses_green_colour() -> None:
    assert ReplayLoadingScreen.COMPLETE_COLOUR[1] > ReplayLoadingScreen.COMPLETE_COLOUR[0]
    assert ReplayLoadingScreen.COMPLETE_COLOUR[1] > ReplayLoadingScreen.COMPLETE_COLOUR[2]
