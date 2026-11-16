from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from f1_replay.database.payload_contract import fingerprint
from f1_replay.database.replay_repository import ReplayRepository, _verify_saved_session
from f1_replay.models.replay_loading import LoadedReplaySession
from f1_replay.models.replay_session import ReplaySession, ReplaySessionType


def session(start):
    return LoadedReplaySession(ReplaySession(ReplaySessionType.RACE, 5, start),
                               'Test race', (), 10.0, 1, ())


def test_legacy_local_interpretation_recovers_only_original_timestamp():
    original = session(datetime(2026, 8, 23, 13))
    restored = session(datetime(2026, 8, 23, 13, tzinfo=timezone(timedelta(hours=1))))
    corrected = _verify_saved_session(restored, fingerprint(original))
    assert corrected.scheduled_session.scheduled_start == datetime(2026, 8, 23, 13, tzinfo=timezone.utc)
    assert fingerprint(corrected) == fingerprint(original)


def test_changed_replay_content_still_rejected_with_legacy_timestamp():
    original = session(datetime(2026, 8, 23, 13))
    changed = replace(session(datetime(2026, 8, 23, 13, tzinfo=timezone(timedelta(hours=1)))), duration_seconds=11)
    with pytest.raises(ValueError, match='fingerprint mismatch'):
        _verify_saved_session(changed, fingerprint(original))


def test_correct_aware_timestamp_is_not_reinterpreted():
    original = session(datetime(2026, 8, 23, 13, tzinfo=timezone.utc))
    restored = session(datetime(2026, 8, 23, 14, tzinfo=timezone(timedelta(hours=1))))
    assert _verify_saved_session(restored, fingerprint(original)) is restored


@pytest.mark.parametrize('start, expected', [
    (datetime(2026, 8, 23, 13), datetime(2026, 8, 23, 13, tzinfo=timezone.utc)),
    (datetime(2026, 8, 23, 14, tzinfo=timezone(timedelta(hours=1))), datetime(2026, 8, 23, 13, tzinfo=timezone.utc)),
    (None, None),
])
def test_database_write_passes_explicit_utc(start, expected):
    cursor = Mock()
    cursor.fetchone.return_value = {'replay_session_id': 1}
    ReplayRepository._upsert_session(cursor, 1, 2, 3, session(start))
    assert cursor.execute.call_args.args[1][5] == expected
