"""The coordinator grants each save permission before the worker commits."""

from queue import Empty
from time import monotonic
from f1_replay.models.replay_loading import ReplayLoadError


# 
# - load_controller.py ("from f1_replay.replay.commit_gate import CommitGate")


class CommitGate:
    def __init__(self, operation_id, messages, replies, cancelled):
        self.operation_id=operation_id
        self.messages=messages
        self.replies=replies
        self.cancelled=cancelled

    def authorise(self):
        if self.cancelled.is_set():
            raise ReplayLoadError("Replay loading was cancelled before saving.")
        self.messages.put(("commit_request",self.operation_id,None))
        deadline=monotonic()+10
        while monotonic()<deadline:
            if self.cancelled.is_set():
                raise ReplayLoadError("Replay loading was cancelled before saving.")
            try:
                permitted=self.replies.get(timeout=0.1)
            except Empty:
                continue
            if permitted:
                return
            break
        raise ReplayLoadError("Saving was not authorised by the replay controller.")

    def completed(self):
        self.messages.put(("commit_finished",self.operation_id,None))
