from queue import Queue
from threading import Event
import pytest
from f1_replay.replay.commit_gate import CommitGate
from f1_replay.models.replay_loading import ReplayLoadError


def test_cancelled_operation_cannot_request_commit():
    messages,replies,cancelled=Queue(),Queue(),Event()
    cancelled.set()
    gate=CommitGate(7,messages,replies,cancelled)
    with pytest.raises(ReplayLoadError,match="cancelled"):
        gate.authorise()
    assert messages.empty()


def test_commit_requires_authorisation_and_reports_completion():
    messages,replies,cancelled=Queue(),Queue(),Event()
    replies.put(True)
    gate=CommitGate(7,messages,replies,cancelled)
    gate.authorise()
    assert messages.get_nowait()==("commit_request",7,None)
    gate.completed()
    assert messages.get_nowait()==("commit_finished",7,None)
