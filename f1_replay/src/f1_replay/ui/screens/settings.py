"""Settings screen with a looping video background."""

import webbrowser
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from enum import Enum
from pathlib import Path
from typing import ClassVar

import pygame

from f1_replay import FEEDBACK_FORM_URL, build_name, display_version
from f1_replay.database.config import DatabaseConfig
from f1_replay.database.connection import check_database_health
from f1_replay.errors import (
    DatabaseConfigurationError,
)
from f1_replay.importers import fastf1_access
from f1_replay.importers.fastf1_access import AuthState, AuthStatus
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.screens.database_management import DatabaseManagementPanel
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.back_button import BackButton
from f1_replay.ui.components.video_background import LoopingVideoBackground


# 
# - __init__.py ("from f1_replay.ui.screens.settings import SettingsScreen")
# - app.py ("from f1_replay.ui.screens.settings import SettingsAction, SettingsScreen")


class SettingsAction(str, Enum):
    BACK = "back"
    PREFERENCES_CHANGED = "preferences_changed"
    REBUILD_SAVED = "rebuild_saved"


class SettingsSection(str, Enum):
    GENERAL = "general"
    DATABASE = "database"
    ACCOUNT = "account"
    ABOUT = "about"


class SettingsScreen:
    """Render the settings page background and handle return navigation."""

    BACKGROUND_COLOUR = (2, 4, 8)
    DESIGN_SIZE = (1920, 1080)
    _SIDEBAR_RECT = pygame.Rect(64, 196, 360, 684)
    _CONTENT_RECT = pygame.Rect(510, 62, 1328, 928)
    _BACK_RECT = pygame.Rect(64, 936, 360, 64)
    _SECTION_GROUP_RECT = pygame.Rect(64, 286, 360, 304)
    _DB_ROW_RECT = pygame.Rect(560, 575, 1200, 140)
    _DB_BUTTON_RECT = pygame.Rect(1490, 615, 220, 54)
    _DB_TEST_BUTTON_RECT = pygame.Rect(1440, 875, 250, 54)
    _FULLSCREEN_TOGGLE_RECT = pygame.Rect(1430, 280, 280, 60)
    _VIDEO_TOGGLE_RECT = pygame.Rect(1430, 420, 280, 60)
    _DATABASE_CONFIG_FILENAMES = ("connection.json",)
    _SECTION_RECTS: ClassVar[dict[SettingsSection, pygame.Rect]] = {
        SettingsSection.GENERAL: pygame.Rect(64, 286, 360, 76),
        SettingsSection.DATABASE: pygame.Rect(64, 362, 360, 76),
        SettingsSection.ACCOUNT: pygame.Rect(64, 438, 360, 76),
        SettingsSection.ABOUT: pygame.Rect(64, 514, 360, 76),
    }
    _ACCOUNT_SIGN_IN_RECT = pygame.Rect(560, 620, 300, 54)
    _ACCOUNT_SIGN_OUT_RECT = pygame.Rect(890, 620, 300, 54)
    # Inside the APPLICATION VERSION box on the About page.
    _FEEDBACK_RECT = pygame.Rect(1450, 628, 280, 54)

    def __init__(
        self,
        background_path: str | Path | None = None,
        font_path: str | Path | None = None,
        logo_path: str | Path | None = None,
        video_path: str | Path | None = None,
        app_settings: AppSettings | None = None,
        settings_path: str | Path | None = None,
        *,
        enable_video: bool = True,
        auth_status_provider: Callable[[], AuthStatus] = fastf1_access.auth_status,
        sign_in: Callable[[], None] = fastf1_access.sign_in_browser,
        sign_out: Callable[[], None] = fastf1_access.sign_out,
    ) -> None:
        self._auth_status_provider = auth_status_provider
        self._sign_in = sign_in
        self._sign_out = sign_out
        self._account_executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="f1-account"
        )
        self._account_future: Future | None = None
        self._account_action = ""
        self.account_message = ""
        self.account_message_colour = (185, 190, 204)
        self.account_status = self._read_account_status()
        self.app_settings = app_settings or AppSettings.load(settings_path)
        self.settings_path = Path(settings_path) if settings_path is not None else None
        self.background_path = (
            resolve_asset("background.png")
            if background_path is None
            else resolve_asset(background_path)
        )
        self.font_path = (
            resolve_asset(Path("fonts") / "Formula1 Display-Regular.ttf")
            if font_path is None
            else resolve_asset(font_path)
        )
        self.logo_path = (
            resolve_asset(Path("Logos") / "F1-REPLAY-Logo-White.png")
            if logo_path is None
            else resolve_asset(logo_path)
        )
        self._font_cache: dict[int, pygame.font.Font] = {}
        self.database_config_path: Path | None = None
        self.database_project_folder: Path | None = self.app_settings.project_folder
        self.database_status_message = "No project folder selected."
        self.database_status_colour = (185, 190, 204)
        self.database_connection_message = "Connection not tested."
        self.database_connection_colour = (185, 190, 204)
        self._background = pygame.image.load(str(self.background_path)).convert()
        self._scaled_backgrounds: dict[tuple[int, int], pygame.Surface] = {}
        self._logo = pygame.image.load(str(self.logo_path)).convert_alpha()
        self._section_icons = {
            SettingsSection.DATABASE: pygame.image.load(
                str(resolve_asset(Path("icons") / "database.png"))
            ).convert_alpha(),
            SettingsSection.GENERAL: pygame.image.load(
                str(resolve_asset(Path("icons") / "settings.png"))
            ).convert_alpha(),
            SettingsSection.ACCOUNT: pygame.image.load(
                str(resolve_asset(Path("icons") / "circle-user.png"))
            ).convert_alpha(),
            SettingsSection.ABOUT: pygame.image.load(
                str(resolve_asset(Path("icons") / "info.png"))
            ).convert_alpha(),
        }
        self._back_button = BackButton(
            self.font_path,
            design_rect=self._BACK_RECT,
        )
        self._scaled_section_icons: dict[
            tuple[SettingsSection, int, tuple[int, int, int]],
            pygame.Surface,
        ] = {}
        self._scaled_logo_key: tuple[int, int] | None = None
        self._scaled_logo: pygame.Surface | None = None
        self._scaled_video_key: tuple[int, tuple[int, int]] | None = None
        self._scaled_video_frame: pygame.Surface | None = None
        self._video: LoopingVideoBackground | None = None
        if enable_video:
            resolved_video = (
                resolve_asset(Path("videos") / "Background.mp4")
                if video_path is None
                else resolve_asset(video_path)
            )
            self._video = LoopingVideoBackground(resolved_video)
        self.selected_section = SettingsSection.GENERAL
        self.database_panel = DatabaseManagementPanel()
        self._connection_future = None
        self.hovered_control: str | None = None
        if self.database_project_folder is not None:
            self._apply_database_project_folder(
                self.database_project_folder, save=False
            )

    def update(self, elapsed_seconds: float) -> None:
        """Advance the background video when enabled."""
        if self._video is not None:
            self._video.update(elapsed_seconds)
        self.database_panel.update()
        self._poll_account_action()
        if self._connection_future is not None and self._connection_future.done():
            future, self._connection_future = self._connection_future, None
            try:
                future.result()
                self.database_connection_message = "PostgreSQL connection OK."
                self.database_connection_colour = (110, 220, 140)
            except Exception:
                self.database_connection_message = "Connection failed. Check PostgreSQL service and configuration."
                self.database_connection_colour = (255, 80, 80)

    def close(self) -> None:
        """Release video resources."""
        if self._video is not None:
            self._video.close()
        self.database_panel.close()
        # A sign-in still waiting for the browser would keep the app's
        # process alive after the window closes, so stop it first.
        fastf1_access.cancel_sign_in()
        self._account_executor.shutdown(wait=False, cancel_futures=True)

    def _read_account_status(self) -> AuthStatus:
        try:
            return self._auth_status_provider()
        except Exception:  # noqa: BLE001 - never let the settings page crash
            return AuthStatus(AuthState.SIGNED_OUT)

    def _select_section(self, section: SettingsSection) -> None:
        self.selected_section = section
        if section == SettingsSection.ACCOUNT:
            self.account_status = self._read_account_status()

    def _start_account_action(self, action: str) -> None:
        if self._account_future is not None:
            return
        operation = self._sign_in if action == "sign_in" else self._sign_out
        self._account_action = action
        self.account_message = (
            "Finish signing in with the F1 page in your browser..."
            if action == "sign_in"
            else "Signing out..."
        )
        self.account_message_colour = (185, 190, 204)
        self._account_future = self._account_executor.submit(operation)

    def _poll_account_action(self) -> None:
        future = self._account_future
        if future is None or not future.done():
            return
        self._account_future = None
        try:
            future.result()
        except Exception as error:  # noqa: BLE001 - report, do not crash the UI
            if self._account_action == "sign_in":
                reason = str(error).strip()
                # FastF1's sign-in errors are short and meant for the user.
                self.account_message = (
                    f"Sign-in did not complete: {reason}"
                    if reason and len(reason) <= 90
                    else "Sign-in did not complete."
                )
            else:
                self.account_message = "Could not sign out."
            self.account_message_colour = (255, 80, 80)
        else:
            self.account_message = (
                "Signed in." if self._account_action == "sign_in" else "Signed out."
            )
            self.account_message_colour = (110, 220, 140)
        self.account_status = self._read_account_status()

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> SettingsAction | None:
        """Return to the main menu only through keyboard escape."""
        if self.selected_section == SettingsSection.DATABASE:
            consumed = self.database_panel.handle_event(event, self, window_size)
            if self.database_panel.rebuild_plan is not None:
                return SettingsAction.REBUILD_SAVED
            if consumed:
                return None
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return SettingsAction.BACK

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                sections = tuple(SettingsSection)
                direction = -1 if event.key in (pygame.K_UP, pygame.K_w) else 1
                self._select_section(
                    sections[(sections.index(self.selected_section) + direction) % len(sections)]
                )
            elif (
                event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
                and self.selected_section == SettingsSection.GENERAL
            ):
                self._browse_database_config()
            return None

        if event.type == pygame.MOUSEMOTION:
            self.hovered_control = self._control_at(event.pos, window_size)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            clicked = self._control_at(event.pos, window_size)
            if clicked == SettingsAction.BACK.value:
                return SettingsAction.BACK
            if clicked in {section.value for section in SettingsSection}:
                self._select_section(SettingsSection(clicked))
            if clicked == "sign_in_account":
                self._start_account_action("sign_in")
            if clicked == "sign_out_account":
                self._start_account_action("sign_out")
            if clicked == "send_feedback":
                webbrowser.open(FEEDBACK_FORM_URL)
            if clicked == "browse_database":
                self._browse_database_config()
            if clicked == "test_database":
                self._test_database_connection()
            if clicked == "toggle_fullscreen":
                self.app_settings.fullscreen = not self.app_settings.fullscreen
                self._save_app_settings()
                return SettingsAction.PREFERENCES_CHANGED
            if clicked == "toggle_video_background":
                self.app_settings.video_background = (
                    not self.app_settings.video_background
                )
                self._save_app_settings()
                return SettingsAction.PREFERENCES_CHANGED

        return None

    def _browse_database_config(self) -> None:
        selected_folder = self._select_database_project_folder()
        if selected_folder is not None:
            self._apply_database_project_folder(selected_folder)

    def _select_database_project_folder(self) -> Path | None:
        from tkinter import Tk, filedialog
        root = Tk()
        root.withdraw()
        try:
            selected_folder = filedialog.askdirectory(
                title="Select F1 Replay project folder",
            )
        finally:
            root.destroy()

        return Path(selected_folder) if selected_folder else None

    def _apply_database_project_folder(
        self, folder: str | Path, *, save: bool = True
    ) -> None:
        project_folder = Path(folder)
        config_path = self._database_config_path_for(project_folder)
        if config_path is None:
            expected_names = ", ".join(self._DATABASE_CONFIG_FILENAMES)
            self.database_status_message = (
                f"No database/{expected_names} found in selected folder."
            )
            self.database_status_colour = (255, 80, 80)
            self.database_project_folder = project_folder
            self.database_config_path = None
            self.database_connection_message = "Connection not tested."
            self.database_connection_colour = (185, 190, 204)
            self.app_settings.project_folder = project_folder
            if save:
                self._save_app_settings()
            return

        try:
            config = DatabaseConfig.from_file(config_path)
        except DatabaseConfigurationError as error:
            self.database_status_message = f"Invalid PostgreSQL config: {error}"
            self.database_status_colour = (255, 80, 80)
            self.database_project_folder = project_folder
            self.database_config_path = config_path
            self.database_connection_message = "Connection not tested."
            self.database_connection_colour = (185, 190, 204)
            self.app_settings.project_folder = project_folder
            if save:
                self._save_app_settings()
            return

        self.database_project_folder = project_folder
        self.database_config_path = config_path
        self.database_status_message = (
            f"Loaded {config.host}:{config.port}/{config.dbname} as {config.user}."
        )
        self.database_status_colour = (110, 220, 140)
        self.database_connection_message = "Connection not tested."
        self.database_connection_colour = (185, 190, 204)
        self.app_settings.project_folder = project_folder
        if save:
            self._save_app_settings()

    def _test_database_connection(self) -> None:
        if self.database_config_path is None:
            self.database_connection_message = "Select a valid PostgreSQL config first."
            self.database_connection_colour = (255, 80, 80)
            return

        if self._connection_future is None:
            self.database_connection_message = "Testing PostgreSQL..."
            self._connection_future = self.database_panel.executor.submit(
                self._check_connection, self.database_config_path
            )

    @staticmethod
    def _check_connection(path):
        return check_database_health(DatabaseConfig.from_file(path))

    def _save_app_settings(self) -> None:
        self.app_settings.save(self.settings_path)

    @classmethod
    def _database_config_path_for(cls, project_folder: Path) -> Path | None:
        database_folder = project_folder / "database"
        for filename in cls._DATABASE_CONFIG_FILENAMES:
            candidate = database_folder / filename
            if candidate.is_file():
                return candidate
        return None

    def render(self, surface: pygame.Surface) -> None:
        """Render the video background or the static fallback image."""
        if self._video is None:
            surface.blit(self._scaled_background(surface.get_size()), (0, 0))
            self._draw_layout(surface)
            self._draw_logo_overlay(surface)
            return

        surface.blit(self._video_frame(surface.get_size()), (0, 0))
        self._draw_layout(surface)
        self._draw_logo_overlay(surface)

    def _draw_logo_overlay(self, surface: pygame.Surface) -> None:
        logo = self._scaled_logo_for(surface.get_size())
        scale, offset_x, offset_y, _ = self._layout(surface.get_size())
        x = round(offset_x + (64 + getattr(self, "logo_offset_x", 25)) * scale)
        y = max(0, round(offset_y + (44 + getattr(self, "logo_offset_y", -30)) * scale))
        surface.blit(logo, (x, y))

    def _scaled_logo_for(self, surface_size: tuple[int, int]) -> pygame.Surface:
        scale, _, _, _ = self._layout(surface_size)
        target_width = max(120, round(320 * scale))
        cache_key = (target_width, surface_size[1])
        if self._scaled_logo_key == cache_key and self._scaled_logo is not None:
            return self._scaled_logo

        aspect_ratio = self._logo.get_height() / self._logo.get_width()
        target_height = max(1, round(target_width * aspect_ratio))
        self._scaled_logo = pygame.transform.smoothscale(
            self._logo,
            (target_width, target_height),
        ).convert_alpha()
        self._scaled_logo_key = cache_key
        return self._scaled_logo

    def _scaled_background(self, size: tuple[int, int]) -> pygame.Surface:
        if size == self._background.get_size():
            return self._background
        if size not in self._scaled_backgrounds:
            if len(self._scaled_backgrounds) >= 4:
                self._scaled_backgrounds.clear()
            self._scaled_backgrounds[size] = pygame.transform.smoothscale(
                self._background,
                size,
            ).convert()
        return self._scaled_backgrounds[size]

    def _video_frame(self, viewport_size: tuple[int, int]) -> pygame.Surface:
        if self._video is None:
            raise RuntimeError("Video frame requested while video playback is disabled")
        if self._video.frame.get_size() == viewport_size:
            return self._video.frame

        cache_key = (self._video.revision, viewport_size)
        if cache_key != self._scaled_video_key:
            self._scaled_video_frame = pygame.transform.smoothscale(
                self._video.frame,
                viewport_size,
            ).convert()
            self._scaled_video_key = cache_key
        if self._scaled_video_frame is None:
            raise RuntimeError("Unable to scale the settings background video")
        return self._scaled_video_frame

    def _draw_layout(self, surface: pygame.Surface) -> None:
        scale, offset_x, offset_y, _ = self._layout(surface.get_size())
        self._draw_sidebar(surface, scale, offset_x, offset_y)
        self._draw_back_pill(surface, scale, offset_x, offset_y)
        self._draw_content_panel(surface, scale, offset_x, offset_y)

    def _draw_sidebar(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        sidebar = self._scale_rect(self._SIDEBAR_RECT, scale, offset_x, offset_y)
        self._draw_alpha_rect(
            surface,
            sidebar,
            (5, 8, 15, 50),
            border_radius=max(10, round(18 * scale)),
        )
        self._draw_text(
            surface,
            "SETTINGS",
            (96, 214),
            38,
            (245, 247, 252),
            scale,
            offset_x,
            offset_y,
        )

        group_rect = self._scale_rect(
            self._SECTION_GROUP_RECT, scale, offset_x, offset_y
        )
        radius = max(6, round(10 * scale))
        self._draw_alpha_rect(
            surface,
            group_rect,
            (6, 10, 18, 56),
            border_radius=radius,
        )
        pygame.draw.rect(
            surface,
            (95, 103, 124),
            group_rect,
            width=max(1, round(scale)),
            border_radius=radius,
        )

        divider_inset = round(34 * scale)
        for design_rect in tuple(self._SECTION_RECTS.values())[1:]:
            divider_y = round(offset_y + design_rect.y * scale)
            pygame.draw.line(
                surface,
                (65, 72, 88),
                (group_rect.left + divider_inset, divider_y),
                (group_rect.right - divider_inset, divider_y),
                width=max(1, round(scale)),
            )

        selected_rect = self._scale_rect(
            self._SECTION_RECTS[self.selected_section],
            scale,
            offset_x,
            offset_y,
        )
        pygame.draw.rect(
            surface,
            (255, 35, 35),
            selected_rect,
            width=max(1, round(2 * scale)),
            border_top_left_radius=(
                radius if self.selected_section == SettingsSection.GENERAL else 0
            ),
            border_top_right_radius=(
                radius if self.selected_section == SettingsSection.GENERAL else 0
            ),
            border_bottom_left_radius=(
                radius if self.selected_section == tuple(SettingsSection)[-1] else 0
            ),
            border_bottom_right_radius=(
                radius if self.selected_section == tuple(SettingsSection)[-1] else 0
            ),
        )

        for section, design_rect in self._SECTION_RECTS.items():
            rect = self._scale_rect(design_rect, scale, offset_x, offset_y)
            active = section == self.selected_section
            icon_colour = (255, 35, 35) if active else (248, 249, 252)
            self._draw_section_icon(surface, section, rect, scale, icon_colour)
            self._draw_text(
                surface,
                section.value.upper(),
                (152, design_rect.y + 23),
                26,
                (248, 249, 252),
                scale,
                offset_x,
                offset_y,
            )

    def _draw_back_pill(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        self._back_button.hovered = self.hovered_control == SettingsAction.BACK.value
        self._back_button.draw(surface, scale, offset_x, offset_y)

    def _draw_content_panel(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        rect = self._scale_rect(self._CONTENT_RECT, scale, offset_x, offset_y)
        cut = max(24, round(78 * scale))
        radius = max(10, round(18 * scale))
        points = [
            (rect.left + cut, rect.top),
            (rect.right - radius, rect.top),
            (rect.right, rect.top + radius),
            (rect.right, rect.bottom - radius),
            (rect.right - radius, rect.bottom),
            (rect.left + radius, rect.bottom),
            (rect.left, rect.bottom - radius),
            (rect.left, rect.top + cut),
        ]
        self._draw_alpha_polygon(surface, points, (0, 0, 0, 200))
        pygame.draw.lines(
            surface,
            (132, 142, 166),
            True,
            points,
            width=max(1, round(scale)),
        )

        if self.selected_section == SettingsSection.GENERAL:
            self._draw_general_content(
                surface,
                rect,
                scale,
                offset_x,
                offset_y,
            )

        elif self.selected_section == SettingsSection.DATABASE:
            self.database_panel.draw(surface, self, scale, offset_x, offset_y)
        elif self.selected_section == SettingsSection.ACCOUNT:
            self._draw_account_content(surface, rect, scale, offset_x, offset_y)
        elif self.selected_section == SettingsSection.ABOUT:
            self._draw_about_content(
                surface,
                rect,
                scale,
                offset_x,
                offset_y,
            )

    def _settings_pill(self, surface, design_rect, scale, ox, oy):
        pill = self._scale_rect(pygame.Rect(design_rect), scale, ox, oy)
        pygame.draw.rect(surface, (23, 23, 23), pill,
                         border_radius=max(10, round(14 * scale)))
        return pill

    def _settings_copy(self, surface, text, x, y, width, size, scale, ox, oy,
                       colour=(248, 249, 252)):
        self._draw_text_in_rect(
            surface, text,
            self._scale_rect(pygame.Rect(x, y, width, 36), scale, ox, oy),
            max(9, round(size * scale)), colour,
        )

    def _settings_button(self, surface, rect, label, control, scale, ox, oy):
        target = self._scale_rect(rect, scale, ox, oy)
        if self.hovered_control == control:
            pygame.draw.rect(surface, (82, 3, 10), target, border_radius=max(10, round(14 * scale)))
        pygame.draw.rect(surface, (255, 35, 35), target, max(1, round(scale)),
                         border_radius=max(10, round(14 * scale)))
        text = self._font(max(9, round(19 * scale))).render(label, True, (248, 249, 252))
        surface.blit(text, text.get_rect(center=target.center))

    def _draw_general_content(self, surface, rect, scale, offset_x, offset_y):
        ox, oy = offset_x, offset_y
        def copy(text, x, y, width=1100, size=20, colour=(248, 249, 252)):
            self._settings_copy(surface, text, x, y, width, size, scale, ox, oy, colour)
        self._draw_text(surface, "GENERAL SETTINGS", (560, 120), 48,
                        (255, 255, 255), scale, ox, oy)
        copy("Make F1 Replay feel at home on your screen.", 560, 182)
        for y, title, description, control, enabled, toggle in (
            (250, "Fullscreen", "Use the full display for the application.", "FULLSCREEN", self.app_settings.fullscreen, self._FULLSCREEN_TOGGLE_RECT),
            (390, "Animated background", "Play the background video on menu screens.", "VIDEO", self.app_settings.video_background, self._VIDEO_TOGGLE_RECT),
        ):
            self._settings_pill(surface, (560, y, 1200, 120), scale, ox, oy)
            copy(title, 590, y + 20, 760, 25)
            copy(description, 590, y + 65, 760, 19, (185, 190, 204))
            self._draw_toggle(surface, self._scale_rect(toggle, scale, ox, oy), control, enabled, scale)
        copy("Preferences are saved automatically.", 590, 523, 1100, 17, (185, 190, 204))

        self._settings_pill(surface, self._DB_ROW_RECT, scale, ox, oy)
        copy("Current location", 590, 587, 840, 18, (185, 190, 204))
        copy(str(self.database_project_folder or "No project folder selected"), 590, 623, 840, 20)
        copy(self.database_status_message, 590, 670, 1130, 16, self.database_status_colour)
        self._settings_button(surface, self._DB_BUTTON_RECT, "SELECT FOLDER", "browse_database", scale, ox, oy)
        valid = self.database_status_colour == (110, 220, 140)
        for x, width, title, value, status, colour in (
            (560, 370, "Config file", "connection.json", "Valid" if valid else "Missing / invalid", self.database_status_colour),
            (950, 370, "Storage", "PostgreSQL", "Saved replay sessions", (185, 190, 204)),
            (1340, 420, "Connection", "PostgreSQL", self.database_connection_message, self.database_connection_colour),
        ):
            self._draw_info_card(surface, self._scale_rect(pygame.Rect(x, 735, width, 120), scale, ox, oy), title, value, status, colour, scale)
        self._settings_button(surface, self._DB_TEST_BUTTON_RECT,
                              "TESTING..." if self._connection_future is not None else "TEST CONNECTION",
                              "test_database", scale, ox, oy)

    def _draw_account_content(self, surface, rect, scale, offset_x, offset_y):
        ox, oy = offset_x, offset_y
        status = self.account_status
        grey = (185, 190, 204)

        def copy(text, x, y, width=1100, size=20, colour=(248, 249, 252)):
            self._settings_copy(surface, text, x, y, width, size, scale, ox, oy, colour)

        self._draw_text(surface, "F1 ACCOUNT", (560, 120), 48,
                        (255, 255, 255), scale, ox, oy)
        copy("The F1 TV account used to download replay data.", 560, 182)
        colour = {
            AuthState.SIGNED_IN: (110, 220, 140),
            AuthState.UNSUPPORTED: grey,
        }.get(status.state, (255, 80, 80))
        self._settings_pill(surface, (560, 250, 1200, 150), scale, ox, oy)
        copy("Status", 590, 270, 840, 18, grey)
        copy(status.message, 590, 306, 1100, 26, colour)
        if status.state in (AuthState.EXPIRED, AuthState.SIGNED_OUT):
            copy("Sign in to download new races and detailed timing.",
                 590, 352, 1100, 17, grey)
        elif status.state is AuthState.SIGNED_IN:
            copy("Saved replays can still be watched without signing in.",
                 590, 352, 1100, 17, grey)
        signed = status.state in (AuthState.SIGNED_IN, AuthState.EXPIRED)
        expires = (
            status.expires_at.strftime("%d %b %Y, %H:%M")
            if signed and status.expires_at is not None
            else "-"
        )
        subscription_note = (
            status.subscription_status.capitalize()
            if status.subscription and status.subscription_status
            else ""
        )
        for x, width, title, value, note in (
            (560, 370, "Account", status.account_name or "-", ""),
            (950, 370, "Subscription", status.subscription or "-", subscription_note),
            (1340, 420, "Sign-in valid until", expires,
             "Sign-ins last a few days" if signed else ""),
        ):
            self._draw_info_card(
                surface,
                self._scale_rect(pygame.Rect(x, 440, width, 120), scale, ox, oy),
                title, value, note, grey, scale,
            )
        busy = self._account_future is not None
        self._settings_button(
            surface, self._ACCOUNT_SIGN_IN_RECT,
            "WAITING..." if busy and self._account_action == "sign_in"
            else ("SIGN IN AGAIN" if signed else "SIGN IN"),
            "sign_in_account", scale, ox, oy,
        )
        self._settings_button(
            surface, self._ACCOUNT_SIGN_OUT_RECT, "SIGN OUT",
            "sign_out_account", scale, ox, oy,
        )
        copy(self.account_message, 560, 700, 1200, 18, self.account_message_colour)
        copy("Your password is entered on the F1 page only and is never stored here.",
             560, 760, 1200, 16, grey)

    def _draw_about_content(self, surface, rect, scale, offset_x, offset_y):
        ox, oy = offset_x, offset_y
        def copy(text, x, y, width=1120, size=21, colour=(248, 249, 252)):
            self._settings_copy(surface, text, x, y, width, size, scale, ox, oy, colour)
        self._draw_text(surface, "ABOUT", (560, 120), 48, (255, 255, 255), scale, ox, oy)
        copy("Explore the application and the data behind each replay.", 560, 182, size=20)
        self._settings_pill(surface, (560, 250, 1200, 330), scale, ox, oy)
        copy("What is F1 REPLAY?", 590, 273, size=30)
        for y, line in enumerate((
            "Presenting the all new Formula 1 Race Replay.",
            "F1 RP is this super cool interactive tool where you can re-watch past Formula 1 races,",
            "and sprint sessions like they are happening live right in front of you",
            "You can literally follow your favorite drivers moving around the circuit, watch positions",
            "change in real-time, and check out crazy detailed lap times and telemetry as the session goes on.",
            "If something wild happens, you can just mess with the playback speed,",
            "jump back to the best moments, or save your spot and come back later.",
        )):
            # Seven distinct rows; fit long sentences without clipping words.
            line_rect = self._scale_rect(
                pygame.Rect(590, 325 + y * 32, 1120, 32), scale, ox, oy,
            )
            font_size = max(9, round(20 * scale))
            while font_size > 8 and self._font(font_size).size(line)[0] > line_rect.width:
                font_size -= 1
            self._draw_text_in_rect(surface, line, line_rect, font_size, (205, 208, 216))
        self._settings_pill(surface, (560, 600, 1200, 110), scale, ox, oy)
        copy("APPLICATION VERSION", 590, 613, size=18, colour=(185, 190, 204))
        copy(display_version(), 590, 652, size=27)
        name = build_name()
        if name is not None:
            # Nickname in the build's colour, just after the version number.
            version_width = self._font(max(9, round(27 * scale))).size(display_version())[0]
            copy(f"·  {name.nickname.upper()}", 590 + round(version_width / scale) + 18,
                 652, width=600, size=27, colour=name.colour)
        if FEEDBACK_FORM_URL:
            self._settings_button(surface, self._FEEDBACK_RECT, "SEND FEEDBACK",
                                  "send_feedback", scale, ox, oy)
        self._settings_pill(surface, (560, 730, 1200, 190), scale, ox, oy)
        copy("DATA AND STORAGE", 590, 749, size=22)
        copy("Historical session data is provided through FastF1.", 590, 790, size=20, colour=(205, 208, 216))
        copy("PostgreSQL stores saved replays. Temporary download caches", 590, 829, size=20, colour=(205, 208, 216))
        copy("are maintained separately from your saved sessions.", 590, 865, size=20, colour=(205, 208, 216))

    def _draw_info_card(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        title: str,
        value: str,
        status: str,
        status_colour: tuple[int, int, int],
        scale: float,
    ) -> None:
        pygame.draw.rect(
            surface,
            (23, 23, 23),
            rect,
            border_radius=max(10, round(14 * scale)),
        )
        pygame.draw.rect(
            surface,
            (23, 23, 23),
            rect,
            width=max(1, round(scale)),
            border_radius=max(10, round(14 * scale)),
        )
        inset = round(24 * scale)
        self._draw_text_in_rect(
            surface,
            title,
            pygame.Rect(
                rect.left + inset,
                rect.top + round(16 * scale),
                rect.width - inset * 2,
                round(26 * scale),
            ),
            max(8, round(18 * scale)),
            (185, 190, 204),
        )
        self._draw_text_in_rect(
            surface,
            value,
            pygame.Rect(
                rect.left + inset,
                rect.top + round(46 * scale),
                rect.width - inset * 2,
                round(30 * scale),
            ),
            max(8, round(22 * scale)),
            (248, 249, 252),
        )
        self._draw_text_in_rect(
            surface,
            status,
            pygame.Rect(
                rect.left + inset,
                rect.top + round(78 * scale),
                rect.width - inset * 2,
                round(26 * scale),
            ),
            max(8, round(17 * scale)),
            status_colour,
        )

    def _draw_text_in_rect(
        self,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        font_size: int,
        colour: tuple[int, int, int],
    ) -> None:
        font = self._font(font_size)
        fitted_text = text
        while fitted_text and font.size(fitted_text)[0] > rect.width:
            fitted_text = fitted_text[:-1]
        if fitted_text != text and len(fitted_text) > 3:
            fitted_text = fitted_text[:-3] + "..."
        rendered = font.render(fitted_text, True, colour)
        surface.blit(rendered, rendered.get_rect(midleft=(rect.left, rect.centery)))

    def _draw_toggle(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        enabled: bool,
        scale: float,
    ) -> None:
        fill = (92, 5, 13, 80) if enabled else (23, 23, 23, 0)
        border = (255, 35, 35) if enabled else (95, 103, 124)
        pygame.draw.rect(
            surface,
            fill[:3],
            rect,
            border_radius=max(10, round(14 * scale)),
        )
        pygame.draw.rect(
            surface,
            border,
            rect,
            width=max(1, round(2 * scale)),
            border_radius=max(10, round(14 * scale)),
        )
        text = self._font(max(8, round(20 * scale))).render(
            f"{label}: {'ON' if enabled else 'OFF'}",
            True,
            (248, 249, 252),
        )
        surface.blit(text, text.get_rect(center=rect.center))

    def _draw_glass_rect(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        *,
        border_radius: int,
    ) -> None:
        self._draw_alpha_rect(
            surface,
            rect,
            (5, 8, 15, 50),
            border_radius=border_radius,
        )
        pygame.draw.rect(
            surface,
            (120, 128, 150),
            rect,
            width=1,
            border_radius=border_radius,
        )

    def _draw_alpha_rect(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        colour: tuple[int, int, int, int],
        *,
        border_radius: int,
    ) -> None:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(
            layer,
            colour,
            layer.get_rect(),
            border_radius=border_radius,
        )
        surface.blit(layer, rect.topleft)

    def _draw_alpha_polygon(
        self,
        surface: pygame.Surface,
        points: list[tuple[int, int]],
        colour: tuple[int, int, int, int],
    ) -> None:
        min_x = min(point[0] for point in points)
        min_y = min(point[1] for point in points)
        max_x = max(point[0] for point in points)
        max_y = max(point[1] for point in points)
        layer = pygame.Surface((max_x - min_x + 1, max_y - min_y + 1), pygame.SRCALPHA)
        local_points = [(x - min_x, y - min_y) for x, y in points]
        pygame.draw.polygon(layer, colour, local_points)
        surface.blit(layer, (min_x, min_y))

    def _draw_section_icon(
        self,
        surface: pygame.Surface,
        section: SettingsSection,
        rect: pygame.Rect,
        scale: float,
        colour: tuple[int, int, int] = (248, 249, 252),
    ) -> None:
        icon = self._section_icon_for(section, scale, colour)
        centre = (rect.left + round(44 * scale), rect.centery)
        surface.blit(icon, icon.get_rect(center=centre))

    def _section_icon_for(
        self,
        section: SettingsSection,
        scale: float,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        target_size = max(24, round(38 * scale))
        cache_key = (section, target_size, colour)
        if cache_key in self._scaled_section_icons:
            return self._scaled_section_icons[cache_key]

        icon = pygame.transform.smoothscale(
            self._section_icons[section],
            (target_size, target_size),
        ).convert_alpha()
        icon = self._recolour_icon(icon, colour)
        if len(self._scaled_section_icons) >= 12:
            self._scaled_section_icons.clear()
        self._scaled_section_icons[cache_key] = icon
        return icon

    @staticmethod
    def _recolour_icon(
        icon: pygame.Surface,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        tinted = pygame.Surface(icon.get_size(), pygame.SRCALPHA)
        width, height = icon.get_size()
        for x in range(width):
            for y in range(height):
                alpha = icon.get_at((x, y)).a
                if alpha:
                    tinted.set_at((x, y), (*colour, alpha))
        return tinted

    def _draw_text(
        self,
        surface: pygame.Surface,
        text: str,
        design_position: tuple[int, int],
        font_size: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        font = self._font(max(8, round(font_size * scale)))
        position = (
            round(offset_x + design_position[0] * scale),
            round(offset_y + design_position[1] * scale),
        )
        surface.blit(font.render(text, True, colour), position)

    def _font(self, font_size: int) -> pygame.font.Font:
        if font_size not in self._font_cache:
            if len(self._font_cache) >= 12:
                self._font_cache.clear()
            self._font_cache[font_size] = pygame.font.Font(
                str(self.font_path), font_size
            )
        return self._font_cache[font_size]

    def _control_at(
        self,
        position: tuple[int, int],
        window_size: tuple[int, int],
    ) -> str | None:
        for section, design_rect in self._SECTION_RECTS.items():
            if self._transform_rect(design_rect, window_size).collidepoint(position):
                return section.value
        if self._transform_rect(self._BACK_RECT, window_size).collidepoint(position):
            return SettingsAction.BACK.value
        if self.selected_section == SettingsSection.ACCOUNT:
            if self._transform_rect(
                self._ACCOUNT_SIGN_IN_RECT, window_size
            ).collidepoint(position):
                return "sign_in_account"
            if self._transform_rect(
                self._ACCOUNT_SIGN_OUT_RECT, window_size
            ).collidepoint(position):
                return "sign_out_account"
        if (
            self.selected_section == SettingsSection.ABOUT
            and FEEDBACK_FORM_URL
            and self._transform_rect(self._FEEDBACK_RECT, window_size).collidepoint(position)
        ):
            return "send_feedback"
        if self.selected_section == SettingsSection.GENERAL and self._transform_rect(
            self._DB_BUTTON_RECT, window_size
        ).collidepoint(position):
            return "browse_database"
        if self.selected_section == SettingsSection.GENERAL and self._transform_rect(
            self._DB_TEST_BUTTON_RECT, window_size
        ).collidepoint(position):
            return "test_database"
        if self.selected_section == SettingsSection.GENERAL and self._transform_rect(
            self._FULLSCREEN_TOGGLE_RECT, window_size
        ).collidepoint(position):
            return "toggle_fullscreen"
        if self.selected_section == SettingsSection.GENERAL and self._transform_rect(
            self._VIDEO_TOGGLE_RECT, window_size
        ).collidepoint(position):
            return "toggle_video_background"
        return None

    def _transform_rect(
        self,
        design_rect: pygame.Rect,
        window_size: tuple[int, int],
    ) -> pygame.Rect:
        scale, offset_x, offset_y, _ = self._layout(window_size)
        return self._scale_rect(design_rect, scale, offset_x, offset_y)

    @staticmethod
    def _scale_rect(
        rect: pygame.Rect,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> pygame.Rect:
        return pygame.Rect(
            round(offset_x + rect.x * scale),
            round(offset_y + rect.y * scale),
            max(1, round(rect.width * scale)),
            max(1, round(rect.height * scale)),
        )

    @classmethod
    def _layout(
        cls,
        window_size: tuple[int, int],
    ) -> tuple[float, int, int, tuple[int, int]]:
        width, height = window_size
        if width <= 0 or height <= 0:
            raise ValueError("window_size must contain positive dimensions")
        scale = min(width / cls.DESIGN_SIZE[0], height / cls.DESIGN_SIZE[1])
        viewport_width = max(1, round(cls.DESIGN_SIZE[0] * scale))
        viewport_height = max(1, round(cls.DESIGN_SIZE[1] * scale))
        return (
            scale,
            (width - viewport_width) // 2,
            (height - viewport_height) // 2,
            (viewport_width, viewport_height),
        )
