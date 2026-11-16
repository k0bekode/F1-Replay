from dataclasses import replace
from unittest.mock import Mock

import pytest

from f1_replay.importers.request_replay_loader import OnlineRequestReplayLoader
from f1_replay.models.replay_loading import LoadedReplaySession, LoadedWeekendReplay, ReplayLoadError, ReplayRequest
from f1_replay.models.replay_session import ReplayScope, ReplaySession, ReplaySessionType, WeekendReplayPlan


def plan(**flags):
    return WeekendReplayPlan(2026, 12, "Dutch Grand Prix", ReplayScope.FULL,
        tuple(ReplaySession(kind, slot) for kind, slot in (
            (ReplaySessionType.QUALIFYING, 4), (ReplaySessionType.SPRINT, 3),
            (ReplaySessionType.RACE, 5))), **flags)


@pytest.mark.parametrize("flags,source,save", [
    ({}, "prefer_local", False),
    ({"save_requested": True}, "prefer_local", True),
    ({"saved_only": True, "resume_requested": True, "save_requested": True}, "local", False),
    ({"refresh_requested": True, "save_requested": True}, "online", True),
])
def test_launch_policies(flags, source, save):
    request = ReplayRequest.from_plan(plan(**flags))
    assert len(request.decisions) == 3
    assert all(d.source == source and d.save_intent is save for d in request.decisions)
    assert request.request_id != ReplayRequest.from_plan(request.plan).request_id


@pytest.mark.parametrize("change", ["missing", "duplicate", "reordered", "wrong_event"])
def test_invalid_decisions_rejected_before_worker_or_sql(change):
    request = ReplayRequest.from_plan(plan())
    ds = request.decisions
    if change == "missing":
        ds = ds[:-1]
    elif change == "duplicate":
        ds = (ds[0], ds[0], ds[2])
    elif change == "reordered":
        ds = ds[::-1]
    else:
        ds = (replace(ds[0], key=replace(ds[0].key, season=2025)), *ds[1:])
    with pytest.raises(ValueError, match="every planned session"):
        replace(request, decisions=ds)


@pytest.mark.parametrize("save", [False, True])
def test_no_database_adapter_passes_plan_and_reports_unsaved(save):
    request = ReplayRequest.from_plan(plan(save_requested=save))
    replay = LoadedWeekendReplay(request.plan, tuple(
        LoadedReplaySession(s, "Dutch Grand Prix", (), 10.0, 1, ()) for s in request.plan.sessions))
    fallback = Mock()
    fallback.load.return_value = replay
    result = OnlineRequestReplayLoader(fallback).load(request)
    fallback.load.assert_called_once_with(request.plan, None)
    assert bool(result.storage_warnings) is save


def test_saved_only_never_silently_fetches_when_database_unconfigured():
    fallback = Mock()
    with pytest.raises(ReplayLoadError, match="requires PostgreSQL"):
        OnlineRequestReplayLoader(fallback).load(ReplayRequest.from_plan(plan(saved_only=True)))
    fallback.load.assert_not_called()


def test_app_builds_request_adapter_when_no_database_config(tmp_path):
    from f1_replay.ui.app import _build_replay_loader
    from f1_replay.ui.app_settings import AppSettings
    assert isinstance(_build_replay_loader(AppSettings(project_folder=tmp_path)), OnlineRequestReplayLoader)


def test_watch_without_saving_does_not_queue_history(tmp_path):
    from f1_replay.database.history import HistoryWriter
    writer = HistoryWriter()
    controller = Mock()
    controller.replay.plan = plan(save_requested=False)
    try:
        writer.update(controller, tmp_path, force=True)
        assert writer.future is None
        assert not writer.pending
    finally:
        writer.close()
