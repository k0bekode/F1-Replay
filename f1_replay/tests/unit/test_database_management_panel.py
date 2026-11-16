from types import SimpleNamespace

import pygame

from f1_replay.database.management import SavedSession
from f1_replay.ui.screens.database_management import DatabaseManagementPanel


def test_search_uses_race_name_and_resets_page(monkeypatch):
    panel = DatabaseManagementPanel()
    panel.offset = 16
    calls = []
    monkeypatch.setattr(panel, "refresh", lambda path: calls.append((path, panel.offset)))
    panel.activate("search", SimpleNamespace(database_config_path="config"))
    assert calls == [("config", 0)]
    assert panel.field == "race"
    panel.close()


def test_cancel_delete_never_submits_job():
    panel = DatabaseManagementPanel()
    panel.selected = SavedSession(1, 2024, 1, "Bahrain", "race", 5, True, 100)
    panel.activate("delete", None)
    assert panel.modal and panel.future is None
    panel.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), None, (1280,720))
    assert not panel.modal and panel.future is None
    panel.close()


def test_rebuild_requires_confirmation_and_keeps_identity():
    panel = DatabaseManagementPanel()
    panel.selected = SavedSession(1, 2024, 1, "Bahrain", "race", 5, True, 100)
    panel.activate("rebuild", None)
    assert panel.rebuild_plan is None
    panel.activate("confirm", None)
    assert panel.rebuild_plan.season == 2024
    assert panel.rebuild_plan.round_number == 1
    assert panel.rebuild_plan.refresh_requested
    panel.close()


def test_typing_only_changes_focused_search():
    panel = DatabaseManagementPanel()
    event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_b, unicode="b")
    assert not panel.handle_event(event, None, (1280,720))
    assert panel.query == ""
    panel.focused = True
    assert panel.handle_event(event, None, (1280,720))
    assert panel.query == "b"
    panel.close()


def test_cancel_rebuild_dismisses_even_with_pending_background_job():
    from concurrent.futures import Future
    panel = DatabaseManagementPanel()
    panel.confirm_rebuild = True
    panel.future = Future()
    panel.pressed = "cancel"
    panel.activate("cancel", None)
    assert not panel.modal
    assert panel.pressed is None
    assert panel.rebuild_plan is None
    panel.future = None
    panel.close()


def test_saved_session_size_label():
    from dataclasses import replace
    row = SavedSession(1, 2024, 1, "Bahrain", "race", 5, True, 100)
    assert row.size_label == "Size unavailable"
    assert replace(row, size_bytes=1048576).size_label == "~1.0 MiB"
