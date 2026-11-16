from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import Mock
from uuid import uuid4
from queue import Queue
from threading import Event

import pytest

import f1_replay.importers.database_first_replay_loader as module
from f1_replay.models.replay_loading import LoadedReplaySession, LoadedWeekendReplay, ReplayLoadError, ReplayRequest, SessionLoadDecision
from f1_replay.models.replay_session import ReplayScope, ReplaySession, ReplaySessionType, WeekendReplayPlan
from f1_replay.errors import DatabaseConnectionError
from f1_replay.replay.commit_gate import CommitGate


@contextmanager
def transaction(*args, **kwargs):
    yield object()


def build_request(mask=0, save=False):
    plan = WeekendReplayPlan(2026,12,"Dutch Grand Prix",ReplayScope.FULL,
        (ReplaySession(ReplaySessionType.QUALIFYING,4),ReplaySession(ReplaySessionType.SPRINT,3),ReplaySession(ReplaySessionType.RACE,5)), save)
    
    decisions = []
    for i, s in enumerate(plan.sessions):
        # mask decides if we want it from 'local' or 'online'
        # if the bit is set, it's missing locally, so we set source='online'.
        source = "online" if (mask & (1 << i)) else "local"
        save_intent = save if source == "online" else False
        key = s.get_session_key("fastf1", 2026, 12)
        decisions.append(SessionLoadDecision(key, source, save_intent))
    return ReplayRequest(uuid4(), plan, tuple(decisions))


def session(scheduled):
    return LoadedReplaySession(scheduled,"Dutch Grand Prix",(),10.0,1,())


@pytest.mark.parametrize("mask", range(8))
@pytest.mark.parametrize("save", (False,True))
def test_every_saved_subset_only_fetches_missing_sessions(monkeypatch, mask, save):
    request = build_request(mask, save)
    plan = request.plan
    repository = Mock()
    # Mock load_session to return a session ONLY if source is 'local' and it isn't "missing"
    def mock_load_session(p, key):
        # find index
        idx = next(i for i, s in enumerate(p.sessions) if s.get_session_key("fastf1", p.season, p.round_number) == key)
        # if the mask bit is NOT set, we pretend it's cached in the database.
        if not (mask & (1 << idx)):
            return session(p.sessions[idx])
        return None
    repository.load_session.side_effect = mock_load_session
    
    monkeypatch.setattr(module,"ReplayRepository",lambda connection: repository)
    monkeypatch.setattr(module,"database_read_transaction",transaction)
    monkeypatch.setattr(module,"database_transaction",transaction)
    monkeypatch.setattr(module,"begin_attempt",lambda *args: "test-token")
    monkeypatch.setattr(module,"mark_saved",lambda *args: None)
    fallback = Mock()
    fallback.load.side_effect = lambda p,progress: LoadedWeekendReplay(p,(session(p.sessions[0]),))
    result = module.DatabaseFirstReplayLoader(None,fallback).load(request)
    
    missing = [s for i,s in enumerate(plan.sessions) if (mask & (1 << i))]
    assert [c.args[0].sessions[0] for c in fallback.load.call_args_list] == missing
    assert repository.save_weekend.call_count == (len(missing) if save else 0)
    assert [s.scheduled_session for s in result.sessions] == list(plan.sessions)


def test_outage_does_not_attempt_save_or_reconnect_for_each_session(monkeypatch):
    connection = Mock(side_effect=DatabaseConnectionError("offline"))
    monkeypatch.setattr(module,"database_read_transaction",connection)
    writer = Mock()
    monkeypatch.setattr(module,"database_transaction",writer)
    fallback = Mock()
    fallback.load.side_effect = lambda p,progress: LoadedWeekendReplay(p,(session(p.sessions[0]),))
    updates=[]
    request = build_request(mask=7, save=True) # all online, save true
    module.DatabaseFirstReplayLoader(None,fallback).load(request,updates.append)
    assert connection.call_count == 1
    writer.assert_not_called()
    assert "not saved" in updates[-1].detail


def test_corrupt_saved_data_does_not_silently_download(monkeypatch):
    monkeypatch.setattr(module,"database_read_transaction",transaction)
    repository=Mock()
    repository.load_session.side_effect=ValueError("bad fingerprint")
    monkeypatch.setattr(module,"ReplayRepository",lambda connection:repository)
    fallback=Mock()
    with pytest.raises(ReplayLoadError,match="damaged"):
        module.DatabaseFirstReplayLoader(None,fallback).load(build_request(mask=0, save=False)) # all local
    fallback.load.assert_not_called()


@pytest.mark.parametrize("save", [False, True])
def test_ui_prefer_local_request_reuses_sprint_and_fetches_only_missing(monkeypatch, save):
    request = ReplayRequest.from_plan(build_request(save=save).plan)
    repository = Mock()
    repository.load_session.side_effect = lambda p, key: (
        session(p.sessions[1]) if key.session_type is ReplaySessionType.SPRINT else None)
    monkeypatch.setattr(module, "ReplayRepository", lambda connection: repository)
    monkeypatch.setattr(module, "database_read_transaction", transaction)
    writer = Mock(side_effect=transaction)
    monkeypatch.setattr(module, "database_transaction", writer)
    monkeypatch.setattr(module, "begin_attempt", lambda *args: "token")
    monkeypatch.setattr(module, "mark_saved", lambda *args: None)
    fallback = Mock()
    fallback.load.side_effect = lambda p, progress: LoadedWeekendReplay(p, (session(p.sessions[0]),))
    result = module.DatabaseFirstReplayLoader(None, fallback).load(request)
    assert [c.args[0].sessions[0].session_type for c in fallback.load.call_args_list] == [
        ReplaySessionType.QUALIFYING, ReplaySessionType.RACE]
    assert [s.scheduled_session for s in result.sessions] == list(request.plan.sessions)
    assert writer.call_count == (2 if save else 0)


def test_explicit_local_miss_never_silently_downloads(monkeypatch):
    monkeypatch.setattr(module, "database_read_transaction", transaction)
    repository = Mock()
    repository.load_session.return_value = None
    monkeypatch.setattr(module, "ReplayRepository", lambda connection: repository)
    fallback = Mock()
    with pytest.raises(ReplayLoadError, match="unavailable"):
        module.DatabaseFirstReplayLoader(None, fallback).load(build_request())
    fallback.load.assert_not_called()


@pytest.mark.parametrize("permitted", [True, False])
def test_real_commit_gate_controls_loader_transaction(monkeypatch, permitted):
    request = build_request(mask=7, save=True)
    scheduled = request.plan.sessions[0]
    request = replace(request, plan=replace(request.plan, sessions=(scheduled,)),
                      decisions=(request.decisions[0],))
    outcomes = []

    @contextmanager
    def write_transaction(*args, **kwargs):
        try:
            yield object()
        except Exception:
            outcomes.append("rollback")
            raise
        else:
            outcomes.append("commit")

    repository = Mock()
    repository.save_weekend.side_effect = lambda loaded, **kwargs: loaded
    monkeypatch.setattr(module, "ReplayRepository", lambda connection: repository)
    monkeypatch.setattr(module, "database_read_transaction", transaction)
    monkeypatch.setattr(module, "database_transaction", write_transaction)
    monkeypatch.setattr(module, "begin_attempt", lambda *args: "token")
    monkeypatch.setattr(module, "mark_saved", lambda *args: None)
    fallback = Mock()
    fallback.load.side_effect = lambda plan, progress: LoadedWeekendReplay(
        plan, (session(plan.sessions[0]),))
    messages, replies = Queue(), Queue()
    replies.put(permitted)
    gate = CommitGate(7, messages, replies, Event())
    loader = module.DatabaseFirstReplayLoader(None, fallback)

    if permitted:
        loaded = loader.load_with_commit_gate(request, None, gate)
        assert loaded.sessions[0].scheduled_session == scheduled
        assert outcomes == ["commit"]
    else:
        with pytest.raises(ReplayLoadError, match="not authorised"):
            loader.load_with_commit_gate(request, None, gate)
        assert outcomes == ["rollback"]
    assert messages.get_nowait() == ("commit_request", 7, None)
    if permitted:
        assert messages.get_nowait() == ("commit_finished", 7, None)
    assert messages.empty()
