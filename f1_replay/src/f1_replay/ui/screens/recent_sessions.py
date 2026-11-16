"""Scrollable saved replay catalogue with explicit per-session deletion."""
from concurrent.futures import ThreadPoolExecutor

from f1_replay.database import DatabaseConfig
from f1_replay.database.management import delete_session, list_sessions
from f1_replay.ui.app_settings import AppSettings


# 
# - start_menu.py ("from f1_replay.ui.screens.recent_sessions import RecentSessionsSection")


class RecentSessionsSection:
    title = "RECENT SESSIONS"
    subtitle = "Resume a saved replay. Use the bin to delete that saved session."
    empty_message = "No saved replay sessions yet."
    VISIBLE_ROWS = 7

    def __init__(self, app_settings: AppSettings | None = None) -> None:
        self._settings = app_settings
        self.items = ()
        self.selected_index = 0
        self.scroll_offset = 0
        self.pending_delete = None
        self.deleting = False
        self.message = self.empty_message
        self.future = None
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="recent-replays")

    @property
    def maximum_scroll(self):
        return max(0, len(self.items) - self.VISIBLE_ROWS)

    def scroll(self, delta):
        self.scroll_offset = max(0, min(self.maximum_scroll, self.scroll_offset + delta))

    def move_selection(self, delta):
        if not self.items:
            return
        self.selected_index = (self.selected_index + delta) % len(self.items)
        self.scroll_offset = max(min(self.scroll_offset, self.selected_index),
                                 self.selected_index - self.VISIBLE_ROWS + 1)

    def activation_message(self) -> str:
        if self.future is None and self._settings and self._settings.project_folder:
            path = self._settings.project_folder / "database" / "connection.json"
            self.future = self.executor.submit(self._read, path)
            self.message = "Loading saved sessions..."
        return self.message

    @staticmethod
    def _read(path):
        config = DatabaseConfig.from_file(path)
        items = []
        offset = 0
        while True:
            rows = list_sessions(config, offset=offset)
            items.extend(row for row in rows if row.is_complete)
            if len(rows) < 8:
                return tuple(items)
            offset += len(rows)

    def request_delete(self, index):
        if self.future is None and 0 <= index < len(self.items):
            self.pending_delete = self.items[index]

    def confirm_delete(self):
        if self.pending_delete is None or self.future is not None:
            return
        if not self._settings or not self._settings.project_folder:
            self.message = "Configure the database before deleting a saved session."
            return
        path = self._settings.project_folder / "database" / "connection.json"
        self.future = self.executor.submit(self._delete, path, self.pending_delete)
        self.deleting = True
        self.message = "Deleting selected saved session..."

    @staticmethod
    def _delete(path, row):
        delete_session(DatabaseConfig.from_file(path), row)
        return row.session_id

    def update(self):
        if self.future is None or not self.future.done():
            return False
        future, self.future = self.future, None
        try:
            result = future.result()
            if self.deleting:
                self.items = tuple(row for row in self.items if row.session_id != result)
            else:
                self.items = result
            self.pending_delete = None
            self.message = "Select a session to resume." if self.items else self.empty_message
        except (OSError, RuntimeError, ValueError, TypeError):
            self.message = "Could not delete the session; refresh before retrying." if self.deleting else "Saved sessions unavailable. Check Database in Settings."
            self.pending_delete = None
        self.deleting = False
        self.selected_index = min(self.selected_index, max(0, len(self.items) - 1))
        self.scroll(0)
        return True

    def close(self):
        self.executor.shutdown(wait=False, cancel_futures=True)
