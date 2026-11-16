import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from concurrent.futures import Future
import pygame
from f1_replay.database.management import SavedSession
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.recent_sessions import RecentSessionsSection
from f1_replay.ui.screens.start_menu import StartMenuScreen, StartMenuSection


def rows(count=18):
    return tuple(SavedSession(i, 2024, i, "Bahrain Grand Prix", "race", 5, True, 100, "Bahrain", "Bahrain International Circuit") for i in range(count))


def test_all_pages_loaded(monkeypatch):
    import f1_replay.ui.screens.recent_sessions as module
    data=rows()
    monkeypatch.setattr(module.DatabaseConfig, "from_file", lambda path: object())
    monkeypatch.setattr(module, "list_sessions", lambda config, offset=0: data[offset:offset+8])
    assert RecentSessionsSection._read("unused") == data


def test_delete_only_selected_identity_and_clamp_scroll():
    section=RecentSessionsSection()
    section.items=rows(8)
    section.scroll(100)
    section.request_delete(7)
    assert len(section.items)==8
    section.future=Future()
    section.deleting=True
    section.future.set_result(7)
    section.update()
    assert len(section.items)==7
    assert section.scroll_offset==0
    assert all(row.session_id!=7 for row in section.items)
    section.close()


def test_failed_delete_preserves_sessions():
    section=RecentSessionsSection()
    section.items=rows()
    section.future=Future()
    section.deleting=True
    section.future.set_exception(RuntimeError("offline"))
    section.update()
    assert len(section.items)==18
    assert "Could not delete" in section.message
    section.close()


def test_scrolled_bin_does_not_launch_replay():
    pygame.init()
    pygame.display.set_mode((1,1))
    screen=StartMenuScreen(app_settings=AppSettings(video_background=False), catalog=object())
    try:
        screen.selected_section=StartMenuSection.RECENT
        screen._recent_section.items=rows()
        screen.handle_event(pygame.event.Event(pygame.MOUSEWHEEL,y=-3), (1280,720))
        pos=screen._transform_rect(pygame.Rect(1518,266,48,48),(1280,720)).center
        for event_type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            assert screen.handle_event(pygame.event.Event(event_type,button=1,pos=pos),(1280,720)) is None
        assert screen._recent_section.pending_delete.session_id==3
        assert screen.selected_saved_plan is None
        screen._activate("recent_cancel")
        assert screen._recent_section.pending_delete is None
        assert len(screen._recent_section.items)==18
    finally:
        screen.close()
        pygame.quit()
