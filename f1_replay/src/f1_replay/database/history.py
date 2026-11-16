"""Bounded, coalesced checkpoints. No database calls from replay rendering."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
import logging
from f1_replay.database import DatabaseConfig, database_transaction


# 
# - app.py ("from f1_replay.database.history import HistoryWriter")


LOGGER=logging.getLogger(__name__)


class HistoryWriter:
    def __init__(self):
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="replay-history")
        self.future=None
        self.pending=OrderedDict()
        self.last_time=0.0
        self.last_state=None
        self.warning=""

    def update(self, controller, project_folder, *, force=False):
        if self.future is not None and self.future.done():
            try:
                self.future.result()
                self.warning=""
            except Exception as error:
                self.warning="Playback history could not be saved."
                LOGGER.warning("History checkpoint unavailable (%s)",type(error).__name__)
            self.future=None
        if controller is not None and project_folder is not None and controller.replay.plan.save_requested:
            session=controller.session
            state=controller.state
            current=(session.storage_session_id,state.is_playing)
            if session.storage_session_id and session.storage_fingerprint and (force or current != self.last_state or monotonic()-self.last_time >= 10):
                self.pending[session.storage_session_id]=(project_folder / "database" / "connection.json",
                    session.storage_session_id,session.storage_fingerprint,state.current_timestamp,
                    state.current_timestamp >= session.duration_seconds,controller.manual_driver_code,state.current_speed)
                self.last_time=monotonic()
                self.last_state=current
                while len(self.pending)>3:
                    self.pending.popitem(last=False)
        if self.future is None and self.pending:
            _,record=self.pending.popitem(last=False)
            self.future=self.executor.submit(self._write,*record)

    @staticmethod
    def _write(path,session_id,digest,position,completed,driver,speed):
        with database_transaction(DatabaseConfig.from_file(path),statement_timeout_ms=5000) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO f1_replay.replay_history (replay_session_id,payload_fingerprint,last_position_seconds,completed,selected_driver_code,replay_speed) "
                    "SELECT replay_session_id,payload_fingerprint,%s,%s,%s,%s FROM f1_replay.replay_session "
                    "WHERE replay_session_id=%s AND payload_fingerprint=%s AND is_complete "
                    "ON CONFLICT (replay_session_id) DO UPDATE SET payload_fingerprint=EXCLUDED.payload_fingerprint,"
                    "last_position_seconds=EXCLUDED.last_position_seconds,completed=EXCLUDED.completed,"
                    "selected_driver_code=EXCLUDED.selected_driver_code,replay_speed=EXCLUDED.replay_speed,last_opened_at=CURRENT_TIMESTAMP",
                    (position,completed,driver,speed,session_id,digest))

    def close(self):
        for record in self.pending.values():
            self.executor.submit(self._write,*record)
        self.pending.clear()
        self.executor.shutdown(wait=False,cancel_futures=False)
