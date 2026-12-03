import json
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.settings import (
    SettingsAction,
    SettingsScreen,
    SettingsSection,
)


@pytest.fixture(scope="module")
def shared_settings(tmp_path_factory) -> SettingsScreen:
    pygame.init()
    pygame.display.set_mode((1, 1))
    settings_path = tmp_path_factory.mktemp("settings") / "settings.json"
    screen = SettingsScreen(
        enable_video=False,
        settings_path=settings_path,
    )
    yield screen
    screen.close()
    pygame.quit()


def test_escape_returns_back(shared_settings: SettingsScreen) -> None:
    action = shared_settings.handle_event(
        pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE),
        (1280, 720),
    )

    assert action == SettingsAction.BACK


def test_mouse_events_do_not_activate_hidden_buttons(
    shared_settings: SettingsScreen,
) -> None:
    action = shared_settings.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=(1149, 400),
            button=1,
        ),
        (1280, 720),
    )

    assert action is None


def test_back_pill_click_returns_back(shared_settings: SettingsScreen) -> None:
    action = shared_settings.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=(82, 656),
            button=1,
        ),
        (1280, 720),
    )

    assert action == SettingsAction.BACK


def test_logo_scales_with_window_size(shared_settings: SettingsScreen) -> None:
    small_logo = shared_settings._scaled_logo_for((1280, 720))
    large_logo = shared_settings._scaled_logo_for((1920, 1080))

    assert large_logo.get_width() > small_logo.get_width()


def test_static_background_is_rendered_when_video_is_disabled(
    shared_settings: SettingsScreen,
) -> None:
    size = (1920, 1080)
    surface = pygame.Surface(size)

    shared_settings.render(surface)

    expected = shared_settings._scaled_background(size)
    assert surface.get_at((1919, 1079)) == expected.get_at((1919, 1079))


@pytest.mark.parametrize("size", [(1920, 1080), (1280, 720), (1024, 768)])
def test_settings_screen_renders_layout_regions(
    shared_settings: SettingsScreen,
    size: tuple[int, int],
) -> None:
    surface = pygame.Surface(size)

    shared_settings.render(surface)

    assert surface.get_size() == size
    assert surface.get_at((0, 0)) == shared_settings._scaled_background(size).get_at(
        (0, 0)
    )
    assert surface.get_at((size[0] // 2, size[1] // 2))[:3] != (
        SettingsScreen.BACKGROUND_COLOUR
    )


def test_settings_screen_renders_video_background() -> None:
    screen = SettingsScreen(enable_video=True)
    surface = pygame.Surface((320, 180))
    try:
        screen.render(surface)
    finally:
        screen.close()

    assert surface.get_size() == (320, 180)
    assert surface.get_at((160, 90))[:3] != SettingsScreen.BACKGROUND_COLOUR


def test_project_folder_with_database_config_updates_settings_status(
    shared_settings: SettingsScreen,
    tmp_path,
) -> None:
    database_folder = tmp_path / "database"
    database_folder.mkdir()
    config_path = database_folder / "connection.json"
    config_path.write_text(
        json.dumps(
            {
                "host": "localhost",
                "port": 5432,
                "dbname": "f1_replay",
                "user": "f1_replay_app",
                "password": "secret",
            }
        ),
        encoding="utf-8",
    )

    shared_settings._apply_database_project_folder(tmp_path)

    assert shared_settings.database_config_path == config_path
    assert shared_settings.database_project_folder == tmp_path
    assert shared_settings.app_settings.project_folder == tmp_path
    assert shared_settings.database_status_message == (
        "Loaded localhost:5432/f1_replay as f1_replay_app."
    )


def test_project_folder_without_database_config_is_rejected(
    shared_settings: SettingsScreen,
    tmp_path,
) -> None:
    (tmp_path / "database").mkdir()

    shared_settings._apply_database_project_folder(tmp_path)

    assert (
        "No database/connection.json found" in shared_settings.database_status_message
    )
    assert shared_settings.database_config_path is None


def test_database_browse_is_disabled_on_about_section(
    shared_settings: SettingsScreen,
) -> None:
    shared_settings.selected_section = SettingsSection.ABOUT

    clicked = shared_settings._control_at((1066, 300), (1280, 720))

    assert clicked is None


def test_database_connection_test_uses_loaded_config(
    monkeypatch,
    tmp_path,
) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    database_folder = tmp_path / "database"
    database_folder.mkdir()
    (database_folder / "connection.json").write_text(
        json.dumps(
            {
                "host": "localhost",
                "port": 5432,
                "dbname": "f1_replay",
                "user": "f1_replay_app",
                "password": "secret",
            }
        ),
        encoding="utf-8",
    )
    screen = SettingsScreen(
        app_settings=AppSettings(project_folder=tmp_path),
        enable_video=False,
    )
    try:
        monkeypatch.setattr(
            "f1_replay.ui.screens.settings.check_database_health",
            lambda config: True,
        )

        screen._test_database_connection()

        screen._connection_future.result(timeout=2)
        screen.update(0)

        assert screen.database_connection_message == "PostgreSQL connection OK."
    finally:
        screen.close()


def test_toggle_preferences_are_persisted(tmp_path) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    settings_path = tmp_path / "settings.json"
    screen = SettingsScreen(
        app_settings=AppSettings(),
        settings_path=settings_path,
        enable_video=False,
    )
    try:
        action = screen.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=screen._transform_rect(screen._FULLSCREEN_TOGGLE_RECT, (1280, 720)).center,
                button=1,
            ),
            (1280, 720),
        )

        loaded = AppSettings.load(settings_path)

        assert action == SettingsAction.PREFERENCES_CHANGED
        assert loaded.fullscreen is True
    finally:
        screen.close()


def _account_screen(tmp_path, statuses, **hooks):

    pygame.init()
    pygame.display.set_mode((1, 1))
    queue = list(statuses)
    return SettingsScreen(
        app_settings=AppSettings(),
        settings_path=tmp_path / "settings.json",
        enable_video=False,
        auth_status_provider=lambda: queue.pop(0) if len(queue) > 1 else queue[0],
        **hooks,
    )


def test_account_section_shows_signed_in_account(tmp_path) -> None:
    from datetime import datetime

    from f1_replay.importers.fastf1_access import AuthState, AuthStatus

    status = AuthStatus(
        AuthState.SIGNED_IN, "Test Person", "F1 TV Access Annual", "active",
        datetime(2026, 11, 20, 12, 0),
    )
    screen = _account_screen(tmp_path, [status])
    try:
        screen._select_section(SettingsSection.ACCOUNT)
        surface = pygame.Surface((1920, 1080))
        screen.render(surface)
        assert screen.account_status.account_name == "Test Person"
    finally:
        screen.close()


def test_sign_in_button_runs_hook_and_refreshes_status(tmp_path) -> None:
    import time

    from f1_replay.importers.fastf1_access import AuthState, AuthStatus

    calls = []
    screen = _account_screen(
        tmp_path,
        [AuthStatus(AuthState.SIGNED_OUT), AuthStatus(AuthState.SIGNED_IN, "A B")],
        sign_in=lambda: calls.append("in"),
    )
    try:
        screen._select_section(SettingsSection.ACCOUNT)
        centre = screen._transform_rect(
            screen._ACCOUNT_SIGN_IN_RECT, (1280, 720)
        ).center
        screen.handle_event(
            pygame.event.Event(pygame.MOUSEBUTTONUP, pos=centre, button=1),
            (1280, 720),
        )
        for _ in range(100):
            screen.update(0.0)
            if screen._account_future is None:
                break
            time.sleep(0.01)
        assert calls == ["in"]
        assert screen.account_status.state is AuthState.SIGNED_IN
        assert screen.account_message == "Signed in."
    finally:
        screen.close()


def test_failed_sign_in_reports_without_crashing(tmp_path) -> None:
    import time

    from f1_replay.importers.fastf1_access import AuthState, AuthStatus

    def failing():
        raise RuntimeError("cancelled")

    screen = _account_screen(
        tmp_path, [AuthStatus(AuthState.SIGNED_OUT)], sign_in=failing
    )
    try:
        screen._select_section(SettingsSection.ACCOUNT)
        screen._start_account_action("sign_in")
        for _ in range(100):
            screen.update(0.0)
            if screen._account_future is None:
                break
            time.sleep(0.01)
        assert screen.account_message == "Sign-in did not complete: cancelled"
        assert screen.account_status.state is AuthState.SIGNED_OUT
    finally:
        screen.close()


def test_account_buttons_are_inactive_on_other_sections(tmp_path) -> None:
    from f1_replay.importers.fastf1_access import AuthState, AuthStatus

    screen = _account_screen(tmp_path, [AuthStatus(AuthState.SIGNED_OUT)])
    try:
        screen.selected_section = SettingsSection.ABOUT
        centre = screen._transform_rect(
            screen._ACCOUNT_SIGN_OUT_RECT, (1280, 720)
        ).center
        assert screen._control_at(centre, (1280, 720)) is None
    finally:
        screen.close()


def test_feedback_button_opens_form(shared_settings, monkeypatch) -> None:
    import f1_replay.ui.screens.settings as settings_module

    opened: list[str] = []
    monkeypatch.setattr(settings_module, "FEEDBACK_FORM_URL", "https://forms.gle/test")
    monkeypatch.setattr(settings_module.webbrowser, "open", opened.append)
    shared_settings.selected_section = SettingsSection.ABOUT
    centre = shared_settings._transform_rect(shared_settings._FEEDBACK_RECT, (1280, 720)).center
    shared_settings.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=centre), (1280, 720)
    )
    assert opened == ["https://forms.gle/test"]


def test_feedback_button_hidden_without_url(shared_settings, monkeypatch) -> None:
    import f1_replay.ui.screens.settings as settings_module

    monkeypatch.setattr(settings_module, "FEEDBACK_FORM_URL", "")
    shared_settings.selected_section = SettingsSection.ABOUT
    centre = shared_settings._transform_rect(shared_settings._FEEDBACK_RECT, (1280, 720)).center
    assert shared_settings._control_at(centre, (1280, 720)) is None


def test_feedback_button_only_on_about(shared_settings, monkeypatch) -> None:
    import f1_replay.ui.screens.settings as settings_module

    monkeypatch.setattr(settings_module, "FEEDBACK_FORM_URL", "https://forms.gle/test")
    shared_settings.selected_section = SettingsSection.GENERAL
    centre = shared_settings._transform_rect(shared_settings._FEEDBACK_RECT, (1280, 720)).center
    assert shared_settings._control_at(centre, (1280, 720)) != "send_feedback"
