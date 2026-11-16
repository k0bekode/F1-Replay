"""Reusable back navigation button component."""

from pathlib import Path

import pygame

from f1_replay.ui.assets import resolve_asset


# 
# - __init__.py ("from f1_replay.ui.components.back_button import BackButton")
# - race_details.py ("from f1_replay.ui.components.back_button import BackButton")
# - settings.py ("from f1_replay.ui.components.back_button import BackButton")
# - start_menu.py ("from f1_replay.ui.components.back_button import BackButton")


class BackButton:
    """A back button with an arrow icon and a hover panel.

    The button is designed in a fixed design space and scaled to the target
    window, matching the other screens in the application.
    """

    DEFAULT_ICON_PATH = Path("icons") / "arrow-left.png"
    NORMAL_TEXT: tuple[int, int, int] = (245, 245, 247)
    NORMAL_ICON: tuple[int, int, int] = (245, 245, 247)
    ACTIVE_TEXT: tuple[int, int, int] = (245, 245, 247)
    ACTIVE_ICON: tuple[int, int, int] = (255, 35, 35)
    ACTIVE_FILL: tuple[int, int, int, int] = (18, 19, 23, 210)
    ACTIVE_BORDER: tuple[int, int, int] = (255, 35, 35)

    def __init__(
        self,
        font_path: str | Path,
        *,
        label: str = "GO BACK",
        design_rect: tuple[int, int, int, int] = (39, 815, 190, 58),
        icon_offset_x: int = 16,
        text_offset_x: int = 58,
        text_offset_y: int = 18,
        icon_design_size: int = 30,
        text_design_size: int = 18,
        icon_path: str | Path | None = None,
    ) -> None:
        if not label:
            raise ValueError("label must not be empty")
        self.font_path = font_path
        self.label = label
        self.design_rect = pygame.Rect(design_rect)
        self.icon_offset_x = icon_offset_x
        self.text_offset_x = text_offset_x
        self.text_offset_y = text_offset_y
        self.icon_design_size = icon_design_size
        self.text_design_size = text_design_size
        self.hovered = False
        resolved_icon = (
            resolve_asset(self.DEFAULT_ICON_PATH)
            if icon_path is None
            else resolve_asset(icon_path)
        )
        self._icon_source = pygame.image.load(str(resolved_icon)).convert_alpha()
        self._font_cache: dict[int, pygame.font.Font] = {}
        self._scaled_icons: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}

    def draw(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        rect = self._scale_rect(self.design_rect, scale, offset_x, offset_y)
        if self.hovered:
            self._draw_panel(
                surface,
                rect,
                self.ACTIVE_FILL,
                self.ACTIVE_BORDER,
                scale,
            )
        font = self._font(max(9, round(self.text_design_size * scale)))
        label = font.render(self.label, True, self.NORMAL_TEXT)
        label_pos = (
            rect.left + round(self.text_offset_x * scale),
            rect.top + round(self.text_offset_y * scale),
        )
        icon_colour = self.ACTIVE_ICON if self.hovered else self.NORMAL_ICON
        icon = self._icon_for(scale, icon_colour)
        surface.blit(
            icon,
            icon.get_rect(
                midleft=(
                    rect.left + round(self.icon_offset_x * scale),
                    label_pos[1] + label.get_height() // 2,
                )
            ),
        )
        surface.blit(label, label_pos)

    def _icon_for(
        self,
        scale: float,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        size = max(18, round(self.icon_design_size * scale))
        cache_key = (size, colour)
        if cache_key in self._scaled_icons:
            return self._scaled_icons[cache_key]

        icon = pygame.transform.smoothscale(
            self._icon_source,
            (size, size),
        ).convert_alpha()
        mask = pygame.mask.from_surface(icon)
        tinted = mask.to_surface(
            setcolor=(*colour, 255),
            unsetcolor=(0, 0, 0, 0),
        )
        if len(self._scaled_icons) >= 6:
            self._scaled_icons.clear()
        self._scaled_icons[cache_key] = tinted
        return tinted

    @staticmethod
    def _draw_panel(
        surface: pygame.Surface,
        rect: pygame.Rect,
        fill: tuple[int, int, int, int],
        border: tuple[int, int, int],
        scale: float,
    ) -> None:
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        radius = max(6, round(12 * scale))
        pygame.draw.rect(layer, fill, layer.get_rect(), border_radius=radius)
        surface.blit(layer, rect.topleft)
        pygame.draw.rect(
            surface,
            border,
            rect,
            width=max(1, round(scale)),
            border_radius=radius,
        )

    def _font(self, font_size: int) -> pygame.font.Font:
        if font_size not in self._font_cache:
            if len(self._font_cache) >= 12:
                self._font_cache.clear()
            self._font_cache[font_size] = pygame.font.Font(
                str(self.font_path),
                font_size,
            )
        return self._font_cache[font_size]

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
