from dataclasses import replace
import pytest
from f1_replay.replay.result_artifact import read_result, write_result
from f1_replay.models.replay_loading import LoadedReplaySession, LoadedWeekendReplay
from f1_replay.models.replay_session import ReplayScope, ReplaySession, ReplaySessionType, WeekendReplayPlan


def test_signed_handoff_rejects_wrong_key_and_corruption(tmp_path):
    scheduled=ReplaySession(ReplaySessionType.RACE,5)
    plan=WeekendReplayPlan(2026,12,"Dutch",ReplayScope.RACE_ONLY,(scheduled,))
    replay=LoadedWeekendReplay(plan,(LoadedReplaySession(scheduled,"Dutch",(),10,1,()),))
    key=b"test-only-private-key"
    signature=write_result(str(tmp_path),key,replay)
    assert read_result(str(tmp_path),key,signature)==replay
    with pytest.raises(ValueError,match="authentication"):
        read_result(str(tmp_path),b"wrong-key",signature)
    with (tmp_path/"result.bin").open("ab") as stream:
        stream.write(b"corrupt")
    with pytest.raises(ValueError,match="authentication"):
        read_result(str(tmp_path),key,signature)
