"""Interactive production main-menu screen."""

from enum import Enum
from pathlib import Path

import pygame

from f1_replay import build_name, display_version
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.button import Button, ButtonState
from f1_replay.ui.components.video_background import LoopingVideoBackground


# 
# - __init__.py ("from f1_replay.ui.screens.main_menu import MainMenuScreen")
# - app.py ("from f1_replay.ui.screens.main_menu import MainMenuAction, MainMenuScreen")


class MainMenuAction(str, Enum):
    START = "start"
    SETTINGS = "settings"
    EXIT = "exit"


class MainMenuScreen:
    """Render and control the Start, Settings, and Exit menu."""

    DESIGN_SIZE = (1672, 941)
    _BUTTON_DEFINITIONS = (
        (MainMenuAction.START, "START", (622, 568, 425, 74)),
        (MainMenuAction.SETTINGS, "SETTINGS", (622, 660, 425, 70)),
        (MainMenuAction.EXIT, "EXIT", (622, 749, 425, 70)),
    )

    def __init__(
        self,
        background_path: str | Path | None = None,
        font_path: str | Path | None = None,
        video_path: str | Path | None = None,
        *,
        enable_video: bool = True,
    ) -> None:
        self.background_path = (
            resolve_asset("Main Menu.png")
            if background_path is None
            else resolve_asset(background_path)
        )
        self.font_path = (
            resolve_asset(Path("fonts") / "Formula1 Display-Regular.ttf")
            if font_path is None
            else resolve_asset(font_path)
        )
        self.selected_index = 0
        self.hovered_index: int | None = None
        self.pressed_index: int | None = None
        self.buttons = [
            Button(
                button_id=action.value,
                label=label,
                design_rect=design_rect,
                show_chevron=True,
            )
            for action, label, design_rect in self._BUTTON_DEFINITIONS
        ]
        self._synchronise_button_states()
        self._background = pygame.image.load(str(self.background_path)).convert()
        self._scaled_backgrounds: dict[tuple[int, int], pygame.Surface] = {}
        self._font_cache: dict[int, pygame.font.Font] = {}
        self._controls_cache_key: tuple[tuple[int, int], int] | None = None
        self._controls_cache: tuple[pygame.Surface, tuple[int, int]] | None = None
        self._scaled_video_key: tuple[int, tuple[int, int]] | None = None
        self._scaled_video_frame: pygame.Surface | None = None
        self._video: LoopingVideoBackground | None = None
        if enable_video:
            resolved_video = (
                resolve_asset(Path("videos") / "main_menu_background.mp4")
                if video_path is None
                else resolve_asset(video_path)
            )
            self._video = LoopingVideoBackground(resolved_video)

    @property
    def selected_action(self) -> MainMenuAction:
        return MainMenuAction(self.buttons[self.selected_index].button_id)

    def update(self, elapsed_seconds: float) -> None:
        if self._video is not None:
            self._video.update(elapsed_seconds)
        for button in self.buttons:
            button.update(elapsed_seconds)

    def close(self) -> None:
        if self._video is not None:
            self._video.close()

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> MainMenuAction | None:
        """Update selection and return an action only when it is activated."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected_index = (self.selected_index - 1) % len(self.buttons)
                self.hovered_index = None
                self.pressed_index = None
            elif event.key in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
                self.selected_index = (self.selected_index + 1) % len(self.buttons)
                self.hovered_index = None
                self.pressed_index = None
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.selected_action
            elif event.key == pygame.K_ESCAPE:
                return MainMenuAction.EXIT
            self._synchronise_button_states()

        if event.type == pygame.MOUSEMOTION:
            self.hovered_index = self._button_index_at(event.pos, window_size)
            if self.hovered_index is not None:
                self.selected_index = self.hovered_index
            self._synchronise_button_states()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pressed_index = self._button_index_at(event.pos, window_size)
            if self.pressed_index is not None:
                self.selected_index = self.pressed_index
                self.hovered_index = self.pressed_index
            self._synchronise_button_states()

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            released_index = self._button_index_at(event.pos, window_size)
            activated_index = (
                self.pressed_index
                if self.pressed_index is not None
                and self.pressed_index == released_index
                else None
            )
            self.pressed_index = None
            self.hovered_index = released_index
            self._synchronise_button_states()
            if activated_index is not None:
                return MainMenuAction(self.buttons[activated_index].button_id)

        return None

    def render(
        self,
        surface: pygame.Surface,
        status_message: str | None = None,
    ) -> None:
        """Render a letterboxed, responsive version of the supplied design."""
        window_size = surface.get_size()
        scale, offset_x, offset_y, viewport_size = self._layout(window_size)
        surface.fill((0, 0, 0))
        if self._video is None:
            background = self._scaled_background(viewport_size)
        else:
            background = self._video_frame(viewport_size)
        surface.blit(background, (offset_x, offset_y))

        if self._video is not None:
            self._draw_video_version(
                surface,
                scale,
                offset_x,
                offset_y,
            )

        controls, controls_position = self._controls_layer(window_size)
        surface.blit(controls, controls_position)

        if status_message:
            self._draw_status(surface, status_message, scale, offset_x, offset_y)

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
            raise RuntimeError("Unable to scale the menu background video")
        return self._scaled_video_frame

    def _controls_layer(
        self,
        window_size: tuple[int, int],
    ) -> tuple[pygame.Surface, tuple[int, int]]:
        visual_states = tuple(
            (button.state.value, round(button.fill_progress, 3))
            for button in self.buttons
        )
        cache_key = (window_size, visual_states)
        if cache_key == self._controls_cache_key and self._controls_cache is not None:
            return self._controls_cache

        scale, _, _, _ = self._layout(window_size)
        button_rects = [
            self._button_rect(button, window_size) for button in self.buttons
        ]
        bounds = button_rects[0].unionall(button_rects[1:]).inflate(36, 36)
        layer = pygame.Surface(bounds.size, pygame.SRCALPHA).convert_alpha()
        font_size = max(16, round(30 * scale))
        font = self._get_font(font_size)
        for button, rect in zip(self.buttons, button_rects):
            local_rect = rect.move(-bounds.x, -bounds.y)
            button.draw(layer, local_rect, font)

        self._controls_cache_key = cache_key
        self._controls_cache = (layer, bounds.topleft)
        return self._controls_cache

    def _draw_video_version(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        centre_x = surface.get_width() // 2
        version_size = max(12, round(16 * scale))
        version_font = self._get_font(version_size)
        centre_y = offset_y + round(896 * scale)
        version = version_font.render(display_version(), True, (115, 118, 124))
        name = build_name()
        if name is None:
            surface.blit(version, version.get_rect(center=(centre_x, centre_y)))
            return
        # "vb1.0.1 · FARINA": the version in grey, the nickname in its colour.
        nickname = version_font.render(f"  ·  {name.nickname.upper()}", True, name.colour)
        left = centre_x - (version.get_width() + nickname.get_width()) // 2
        surface.blit(version, version.get_rect(midleft=(left, centre_y)))
        surface.blit(
            nickname,
            nickname.get_rect(midleft=(left + version.get_width(), centre_y)),
        )

    def _get_font(self, font_size: int) -> pygame.font.Font:
        if font_size not in self._font_cache:
            if len(self._font_cache) >= 12:
                self._font_cache.clear()
            self._font_cache[font_size] = pygame.font.Font(
                str(self.font_path),
                font_size,
            )
        return self._font_cache[font_size]

    def _scaled_background(
        self,
        viewport_size: tuple[int, int],
    ) -> pygame.Surface:
        if viewport_size == self._background.get_size():
            return self._background
        if viewport_size not in self._scaled_backgrounds:
            if len(self._scaled_backgrounds) >= 4:
                self._scaled_backgrounds.clear()
            self._scaled_backgrounds[viewport_size] = pygame.transform.smoothscale(
                self._background,
                viewport_size,
            )
        return self._scaled_backgrounds[viewport_size]

    def _button_rect(
        self,
        button: Button,
        window_size: tuple[int, int],
    ) -> pygame.Rect:
        scale, offset_x, offset_y, _ = self._layout(window_size)
        return button.transformed_rect(scale, offset_x, offset_y)

    def _button_index_at(
        self,
        position: tuple[int, int],
        window_size: tuple[int, int],
    ) -> int | None:
        for index, button in enumerate(self.buttons):
            if button.enabled and self._button_rect(button, window_size).collidepoint(
                position
            ):
                return index
        return None

    def _synchronise_button_states(self) -> None:
        for index, button in enumerate(self.buttons):
            if not button.enabled:
                button.set_state(ButtonState.DISABLED)
            elif index == self.pressed_index:
                button.set_state(ButtonState.PRESSED)
            elif index == self.hovered_index:
                button.set_state(ButtonState.HOVERED)
            elif index == self.selected_index:
                button.set_state(ButtonState.FOCUSED)
            else:
                button.set_state(ButtonState.NORMAL)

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

    def _draw_status(
        self,
        surface: pygame.Surface,
        message: str,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        font_size = max(14, round(20 * scale))
        font = self._get_font(font_size)
        label = font.render(message, True, (220, 220, 225))
        padding = max(10, round(14 * scale))
        rect = label.get_rect()
        rect.inflate_ip(padding * 2, padding)
        rect.midbottom = (
            surface.get_width() // 2,
            offset_y + round(900 * scale),
        )
        pygame.draw.rect(surface, (7, 8, 11), rect, border_radius=8)
        pygame.draw.rect(surface, (120, 20, 24), rect, width=1, border_radius=8)
        surface.blit(label, label.get_rect(center=rect.center))
