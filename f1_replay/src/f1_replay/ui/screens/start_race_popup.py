"""Screen overlay used to choose which competitive sessions to replay."""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
from typing import ClassVar
from xml.etree import ElementTree

import pygame

from f1_replay.models.replay_session import ReplayScope, WeekendReplayAvailability
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.button import Button, ButtonState, ButtonStyle
from f1_replay.ui.svg_images import load_compatible_svg
from f1_replay.ui.screens.replay_save_popup import ReplaySaveChoice, ReplaySavePopup


# 
# - __init__.py ("from f1_replay.ui.screens.start_race_popup import (")
# - app.py ("from f1_replay.ui.screens.start_race_popup import (")


class StartRacePopupAction(str, Enum):
    """Actions which close the Start Race popup."""

    CANCEL = "cancel"
    START_REPLAY = "start_replay"


@dataclass(frozen=True)
class StartRacePopupResult:
    """A completed popup action and its selected replay scope."""

    action: StartRacePopupAction
    scope: ReplayScope | None = None
    save_requested: bool = False

    def __post_init__(self) -> None:
        if self.action is StartRacePopupAction.START_REPLAY and self.scope is None:
            raise ValueError("START_REPLAY requires a replay scope")
        if self.action is StartRacePopupAction.CANCEL and self.scope is not None:
            raise ValueError("CANCEL cannot include a replay scope")


@dataclass(frozen=True)
class _CardDefinition:
    scope: ReplayScope
    title: str
    description: str
    image_name: str


class StartRacePopup:
    """Render and control the reference-style replay-scope chooser.

    The component uses the application's 1672 x 941 design space and letterboxes
    itself into other window sizes. It owns no navigation or loading logic: the
    caller receives a :class:`StartRacePopupResult` and decides what happens next.
    """

    DESIGN_SIZE = (1672, 941)
    _CANCEL_RECT = pygame.Rect(545, 833, 253, 77)
    _START_RECT = pygame.Rect(819, 833, 293, 77)

    def card_rects(self) -> dict[ReplayScope, pygame.Rect]:
        """Compute responsive card bounds depending on available options count (1-4)."""
        available_scopes = [
            definition.scope
            for definition in self._CARD_DEFINITIONS
            if self.is_available(definition.scope)
        ]
        # Hide FULL RACE when only 1 single individual option is available
        individual_count = sum(
            1 for scope in available_scopes if scope != ReplayScope.FULL
        )
        if individual_count <= 1 and ReplayScope.FULL in available_scopes:
            available_scopes.remove(ReplayScope.FULL)

        count = len(available_scopes)
        rects: dict[ReplayScope, pygame.Rect] = {}
        if count == 4:
            # 2 x 2 grid: expanded width for wider cards and artwork aspect ratio
            rects[available_scopes[0]] = pygame.Rect(56, 175, 765, 290)
            rects[available_scopes[1]] = pygame.Rect(851, 175, 765, 290)
            rects[available_scopes[2]] = pygame.Rect(56, 485, 765, 290)
            rects[available_scopes[3]] = pygame.Rect(851, 485, 765, 290)
        elif count == 3:
            # 3 stacked rows
            rects[available_scopes[0]] = pygame.Rect(256, 175, 1160, 195)
            rects[available_scopes[1]] = pygame.Rect(256, 390, 1160, 195)
            rects[available_scopes[2]] = pygame.Rect(256, 605, 1160, 195)
        elif count == 2:
            # 2 stacked rows
            rects[available_scopes[0]] = pygame.Rect(256, 210, 1160, 270)
            rects[available_scopes[1]] = pygame.Rect(256, 500, 1160, 270)
        else:
            # 1 single centred card
            single_scope = (
                available_scopes[0] if available_scopes else ReplayScope.RACE_ONLY
            )
            rects[single_scope] = pygame.Rect(256, 290, 1160, 310)
        return rects

    _CARD_DEFINITIONS: ClassVar[tuple[_CardDefinition, ...]] = (
        _CardDefinition(
            ReplayScope.RACE_ONLY,
            "MAIN RACE ONLY",
            "Watch the Sunday Grand Prix.",
            "Main_Race_Only.svg",
        ),
        _CardDefinition(
            ReplayScope.QUALIFYING_ONLY,
            "QUALIFYING ONLY",
            "Watch Saturday Qualifying.",
            "Qualifying_Race_Only.svg",
        ),
        _CardDefinition(
            ReplayScope.SPRINT_ONLY,
            "SPRINT ONLY",
            "Watch the Sprint session.",
            "Sprint_Only.svg",
        ),
        _CardDefinition(
            ReplayScope.FULL,
            "FULL RACE",
            "Watch Qualifying and Sprint followed by the Grand Prix.",
            "Full Race.svg",
        ),
    )
    _KEY_ORDER: ClassVar[tuple[ReplayScope, ...]] = tuple(
        definition.scope for definition in _CARD_DEFINITIONS
    )

    def __init__(
        self,
        availability: WeekendReplayAvailability | None = None,
        *,
        font_path: str | Path | None = None,
        image_directory: str | Path | None = None,
    ) -> None:
        self.availability = availability
        self.save_requested = False
        self._save_popup: ReplaySavePopup | None = None
        self.font_path = resolve_asset(
            Path("fonts") / "Formula1 Display-Regular.ttf"
            if font_path is None
            else font_path
        )
        self.image_directory = self._resolve_image_directory(image_directory)
        self._images = {
            definition.scope: self._load_svg_artwork(
                self.image_directory / definition.image_name
            )
            for definition in self._CARD_DEFINITIONS
        }
        self._button_icons = {
            "cancel": self._load_trimmed_icon("arrow-left.png"),
            "start": self._load_trimmed_icon("arrow-right.png"),
        }
        self._font_cache: dict[int, pygame.font.Font] = {}
        self._scaled_images: dict[
            tuple[ReplayScope, tuple[int, int]], pygame.Surface
        ] = {}
        self._scaled_button_icons: dict[
            tuple[str, int, tuple[int, int, int]], pygame.Surface
        ] = {}
        shared_style = ButtonStyle(
            normal_background=(11, 14, 18),
            normal_border=(61, 62, 65),
            normal_text=(241, 239, 235),
            active_border=(255, 10, 20),
            active_text=(241, 239, 235),
            animated_fill=(11, 14, 18),
            pressed_fill=(11, 14, 18),
            disabled_background=(11, 12, 14),
            disabled_border=(37, 38, 41),
            disabled_text=(92, 93, 97),
        )
        start_style = replace(shared_style, normal_border=(116, 8, 14))
        self._cancel_button = Button(
            "cancel",
            "CANCEL",
            tuple(self._CANCEL_RECT),
            style=shared_style,
        )
        self._start_button = Button(
            "start",
            "START REPLAY",
            tuple(self._START_RECT),
            style=start_style,
        )
        self.selected_scope = self._initial_selection()
        self.hovered_control: ReplayScope | str | None = None
        self._pressed_control: ReplayScope | str | None = None

    @staticmethod
    def _resolve_image_directory(supplied: str | Path | None) -> Path:
        if supplied is None:
            sample = resolve_asset(Path("race type images") / "Main_Race_Only.svg")
            return sample.parent
        directory = Path(supplied)
        if not directory.is_absolute():
            sample = resolve_asset(directory / "Main_Race_Only.svg")
            return sample.parent
        if not directory.is_dir():
            raise FileNotFoundError(
                f"Replay type image directory does not exist: {directory}"
            )
        return directory

    @staticmethod
    def _load_trimmed_icon(filename: str) -> pygame.Surface:
        icon = pygame.image.load(
            str(resolve_asset(Path("icons") / filename))
        ).convert_alpha()
        bounds = icon.get_bounding_rect(min_alpha=1)
        if bounds.width == 0 or bounds.height == 0:
            raise ValueError(f"Popup icon contains no visible pixels: {filename}")
        return icon.subsurface(bounds).copy()

    @staticmethod
    def _load_svg_artwork(path: Path) -> pygame.Surface:
        """Load the complete embedded artwork used by the supplied SVG files."""
        try:
            root = ElementTree.fromstring(path.read_bytes())
        except (OSError, ElementTree.ParseError) as error:
            raise OSError(f"Unable to read replay type artwork: {path}") from error

        href_names = (
            "href",
            "{http://www.w3.org/1999/xlink}href",
        )
        prefix = "data:image/png;base64,"
        for element in root.iter():
            if not element.tag.endswith("image"):
                continue
            href = next(
                (element.get(name) for name in href_names if element.get(name)),
                None,
            )
            if href is None or not href.startswith(prefix):
                continue
            try:
                image_bytes = base64.b64decode(href[len(prefix) :], validate=True)
                return pygame.image.load(
                    io.BytesIO(image_bytes),
                    path.name,
                ).convert_alpha()
            except (ValueError, pygame.error) as error:
                raise OSError(
                    f"Replay type SVG contains invalid image data: {path}"
                ) from error

        # Retain compatibility with future SVGs that contain real vector paths.
        surface = load_compatible_svg(path)
        if surface.get_bounding_rect(min_alpha=1).width == 0:
            raise OSError(f"Replay type SVG contains no visible artwork: {path}")
        return surface

    def _initial_selection(self) -> ReplayScope | None:
        default = ReplayScope.default()
        if self.is_available(default):
            return default
        return next(
            (scope for scope in self._KEY_ORDER if self.is_available(scope)),
            None,
        )

    def is_available(self, scope: ReplayScope) -> bool:
        """Return whether a replay type can be launched for this weekend."""
        if self.availability is None:
            return True
        try:
            return self.availability.option_for(scope).is_available
        except ValueError:
            return False

    def unavailable_reason(self, scope: ReplayScope) -> str | None:
        """Return the backend-provided reason for a disabled option."""
        if self.availability is None:
            return None
        try:
            return self.availability.option_for(scope).unavailable_reason
        except ValueError:
            return "This replay type is unavailable."

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> StartRacePopupResult | None:
        """Update selection state and return a result when the modal closes."""
        if self._save_popup is not None:
            choice = self._save_popup.handle_event(event, window_size)
            if choice is None:
                return None
            self._save_popup = None
            if choice is ReplaySaveChoice.CANCEL:
                return None
            self.save_requested = choice is ReplaySaveChoice.SAVE
            return StartRacePopupResult(StartRacePopupAction.START_REPLAY,
                                        self.selected_scope, self.save_requested)
        if event.type == pygame.KEYDOWN:
            return self._handle_key(event)

        if event.type == pygame.MOUSEMOTION:
            self.hovered_control = self._control_at(event.pos, window_size)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._pressed_control = self._control_at(event.pos, window_size)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            released = self._control_at(event.pos, window_size)
            activated = released if released == self._pressed_control else None
            self._pressed_control = None
            if isinstance(activated, ReplayScope):
                if self.is_available(activated):
                    self.selected_scope = activated
                return None
            if activated == "cancel":
                return StartRacePopupResult(StartRacePopupAction.CANCEL)
            if activated == "start" and self.selected_scope is not None:
                self._ask_save_choice()
        return None

    def _handle_key(
        self,
        event: pygame.event.Event,
    ) -> StartRacePopupResult | None:
        if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            return StartRacePopupResult(StartRacePopupAction.CANCEL)
        if event.key in (pygame.K_UP, pygame.K_w):
            self._move_selection(-1)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self._move_selection(1)
        elif (
            event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
            and self.selected_scope is not None
        ):
            self._ask_save_choice()
        return None

    def _ask_save_choice(self) -> None:
        self._pressed_control = None
        self.hovered_control = None
        label = next(d.title for d in self._CARD_DEFINITIONS if d.scope == self.selected_scope)
        if self.availability is not None:
            label = " + ".join(s.display_name for s in self.availability.option_for(self.selected_scope).sessions)
        self._save_popup = ReplaySavePopup(label, self.font_path)

    def _move_selection(self, direction: int) -> None:
        enabled = [scope for scope in self._KEY_ORDER if self.is_available(scope)]
        if not enabled:
            self.selected_scope = None
            return
        if self.selected_scope not in enabled:
            self.selected_scope = enabled[0]
            return
        index = enabled.index(self.selected_scope)
        self.selected_scope = enabled[(index + direction) % len(enabled)]

    def update(self, elapsed_seconds: float) -> None:
        """Advance the shared footer-button state animations."""
        self._sync_action_button_states()
        self._cancel_button.update(elapsed_seconds)
        self._start_button.update(elapsed_seconds)

    def render(self, surface: pygame.Surface) -> None:
        """Draw the modal over the caller's current screen contents."""
        scale, offset_x, offset_y, viewport_size = self._layout(surface.get_size())
        dimmer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        dimmer.fill((0, 0, 0, 238))
        surface.blit(dimmer, (0, 0))
        pygame.draw.rect(
            surface,
            (1, 4, 7),
            pygame.Rect(offset_x, offset_y, *viewport_size),
        )
        self._draw_header(surface, scale, offset_x, offset_y)
        for definition in self._CARD_DEFINITIONS:
            self._draw_card(surface, definition, scale, offset_x, offset_y)
        self._draw_footer(surface, scale, offset_x, offset_y)
        if self._save_popup is not None:
            self._save_popup.render(surface)

    def _draw_header(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        self._centred_text(
            surface,
            "SELECT REPLAY TYPE",
            71,
            48,
            (244, 242, 239),
            scale,
            offset_x,
            offset_y,
        )
        line_y = round(offset_y + 115 * scale)
        pygame.draw.line(
            surface,
            (92, 3, 10),
            (round(offset_x + 515 * scale), line_y),
            (round(offset_x + 1157 * scale), line_y),
            max(1, round(scale)),
        )
        centre_x = round(offset_x + 836 * scale)
        pygame.draw.lines(
            surface,
            (235, 9, 20),
            False,
            [
                (centre_x - round(44 * scale), line_y),
                (centre_x - round(32 * scale), line_y - round(5 * scale)),
                (centre_x + round(32 * scale), line_y - round(5 * scale)),
                (centre_x + round(44 * scale), line_y),
            ],
            max(1, round(scale)),
        )
        self._centred_text(
            surface,
            "Choose which competitive sessions you want to watch.",
            149,
            23,
            (220, 218, 214),
            scale,
            offset_x,
            offset_y,
        )

    def _draw_card(
        self,
        surface: pygame.Surface,
        definition: _CardDefinition,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        card_map = self.card_rects()
        if definition.scope not in card_map:
            return
        design_rect = card_map[definition.scope]
        rect = self._scale_rect(design_rect, scale, offset_x, offset_y)
        card = self._card_surface(definition.scope, rect.size)
        surface.blit(card, rect)

        available = self.is_available(definition.scope)
        selected = self.selected_scope is definition.scope
        hovered = self.hovered_control is definition.scope and available
        border_colour = (
            (255, 12, 23)
            if selected
            else (122, 14, 22)
            if hovered
            else (55, 56, 60)
            if available
            else (35, 36, 40)
        )
        pygame.draw.rect(
            surface,
            border_colour,
            rect,
            width=max(1, round((2 if selected else 1) * scale)),
            border_radius=max(8, round(12 * scale)),
        )

        radio_center = (
            round(offset_x + (design_rect.x + 49) * scale),
            round(offset_y + (design_rect.y + design_rect.height / 2 - 26) * scale),
        )
        radio_radius = max(9, round(17 * scale))
        radio_colour = (
            (255, 14, 25)
            if selected
            else (222, 220, 215)
            if available
            else (91, 92, 95)
        )
        pygame.draw.circle(
            surface,
            radio_colour,
            radio_center,
            radio_radius,
            width=max(2, round(2 * scale)),
        )
        if selected:
            pygame.draw.circle(
                surface,
                (255, 14, 25),
                radio_center,
                max(4, round(9 * scale)),
            )

        text_colour = (245, 244, 241) if available else (103, 104, 108)
        text_x = design_rect.x + 91
        title_y = design_rect.y + 61
        self._text(
            surface,
            definition.title,
            (text_x, title_y),
            31,
            text_colour,
            scale,
            offset_x,
            offset_y,
        )
        description = definition.description
        if not available:
            description = self.unavailable_reason(definition.scope) or description
        elif (
            definition.scope is ReplayScope.FULL
            and self.availability is not None
            and not self.availability.has_sprint
        ):
            description = "Watch the Sunday Grand Prix. No Sprint at this event."
        self._fitted_text(
            surface,
            description,
            pygame.Rect(text_x, design_rect.y + 99, 390, 42),
            20,
            (225, 217, 207) if available else (103, 104, 108),
            scale,
            offset_x,
            offset_y,
        )

        if not available:
            disabled = pygame.Surface(rect.size, pygame.SRCALPHA)
            disabled.fill((2, 3, 5, 110))
            surface.blit(disabled, rect)

    def _card_surface(
        self,
        scope: ReplayScope,
        size: tuple[int, int],
    ) -> pygame.Surface:
        key = (scope, size)
        if key in self._scaled_images:
            return self._scaled_images[key]

        card = pygame.Surface(size, pygame.SRCALPHA)
        card.fill((1, 4, 7, 255))

        # Fill the right-side artwork viewport smoothly with _cover
        width, height = size
        image_left = round(width * 0.52)
        image_area = pygame.Rect(image_left, 0, width - image_left, height)
        image = self._cover(self._images[scope], image_area.size)
        card.blit(image, image_area)

        left_panel = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.polygon(
            left_panel,
            (2, 5, 8, 248),
            [
                (0, 0),
                (round(width * 0.56), 0),
                (round(width * 0.48), height),
                (0, height),
            ],
        )
        card.blit(left_panel, (0, 0))

        radius = max(8, round(height * 0.06))
        mask = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.rect(
            mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius
        )
        card.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self._scaled_images[key] = card
        return card

    def _draw_footer(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        self._sync_action_button_states()
        cancel = self._cancel_button.transformed_rect(scale, offset_x, offset_y)
        start = self._start_button.transformed_rect(scale, offset_x, offset_y)
        self._draw_action_button(
            surface,
            self._cancel_button,
            cancel,
            scale=scale,
        )
        self._draw_action_button(
            surface,
            self._start_button,
            start,
            scale=scale,
        )

    def _draw_action_button(
        self,
        surface: pygame.Surface,
        button: Button,
        rect: pygame.Rect,
        *,
        scale: float,
    ) -> None:
        font = self._font(max(10, round(21 * scale)))
        button.draw(surface, rect, font)

    def _sync_action_button_states(self) -> None:
        self._start_button.enabled = self.selected_scope is not None
        for key, button in (
            ("cancel", self._cancel_button),
            ("start", self._start_button),
        ):
            if not button.enabled:
                button.set_state(ButtonState.DISABLED)
            elif self._pressed_control == key:
                button.set_state(ButtonState.PRESSED)
            elif self.hovered_control == key:
                button.set_state(ButtonState.HOVERED)
            else:
                button.set_state(ButtonState.NORMAL)

    def _button_icon(
        self,
        icon_key: str,
        size: int,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        key = (icon_key, size, colour)
        if key not in self._scaled_button_icons:
            source = self._button_icons[icon_key]
            source_width, source_height = source.get_size()
            scale = size / max(source_width, source_height)
            target_size = (
                max(1, round(source_width * scale)),
                max(1, round(source_height * scale)),
            )
            scaled = pygame.transform.smoothscale(
                source,
                target_size,
            )
            tinted = scaled.copy()
            tinted.fill((*colour, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self._scaled_button_icons[key] = tinted
        return self._scaled_button_icons[key]

    def _control_at(
        self,
        position: tuple[int, int],
        window_size: tuple[int, int],
    ) -> ReplayScope | str | None:
        scale, offset_x, offset_y, _ = self._layout(window_size)
        for scope, design_rect in self.card_rects().items():
            if self._scale_rect(design_rect, scale, offset_x, offset_y).collidepoint(
                position
            ):
                return scope
        if self._scale_rect(self._CANCEL_RECT, scale, offset_x, offset_y).collidepoint(
            position
        ):
            return "cancel"
        if self._scale_rect(self._START_RECT, scale, offset_x, offset_y).collidepoint(
            position
        ):
            return "start"
        return None

    @classmethod
    def _layout(
        cls,
        window_size: tuple[int, int],
    ) -> tuple[float, int, int, tuple[int, int]]:
        window_width, window_height = window_size
        if window_width <= 0 or window_height <= 0:
            raise ValueError("window dimensions must be greater than zero")
        scale = min(
            window_width / cls.DESIGN_SIZE[0],
            window_height / cls.DESIGN_SIZE[1],
        )
        viewport = (
            max(1, round(cls.DESIGN_SIZE[0] * scale)),
            max(1, round(cls.DESIGN_SIZE[1] * scale)),
        )
        return (
            scale,
            (window_width - viewport[0]) // 2,
            (window_height - viewport[1]) // 2,
            viewport,
        )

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

    @staticmethod
    def _cover(source: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
        target_width, target_height = size
        source_width, source_height = source.get_size()
        scale = max(target_width / source_width, target_height / source_height)
        scaled_size = (
            max(1, round(source_width * scale)),
            max(1, round(source_height * scale)),
        )
        scaled = pygame.transform.smoothscale(source, scaled_size)
        covered = pygame.Surface(size, pygame.SRCALPHA)
        covered.blit(
            scaled,
            (
                (target_width - scaled_size[0]) // 2,
                (target_height - scaled_size[1]) // 2,
            ),
        )
        return covered

    @staticmethod
    def _contain(source: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
        target_width, target_height = size
        source_width, source_height = source.get_size()
        scale = min(target_width / source_width, target_height / source_height)
        scaled_size = (
            max(1, round(source_width * scale)),
            max(1, round(source_height * scale)),
        )
        scaled = pygame.transform.smoothscale(source, scaled_size)
        contained = pygame.Surface(size, pygame.SRCALPHA)
        contained.fill((0, 0, 0, 255))
        contained.blit(
            scaled,
            (
                (target_width - scaled_size[0]) // 2,
                (target_height - scaled_size[1]) // 2,
            ),
        )
        return contained

    def _font(self, size: int) -> pygame.font.Font:
        if size not in self._font_cache:
            self._font_cache[size] = pygame.font.Font(str(self.font_path), size)
        return self._font_cache[size]

    def _text(
        self,
        surface: pygame.Surface,
        value: str,
        position: tuple[int, int],
        size: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        rendered = self._font(max(8, round(size * scale))).render(value, True, colour)
        surface.blit(
            rendered,
            (
                round(offset_x + position[0] * scale),
                round(offset_y + position[1] * scale),
            ),
        )

    def _centred_text(
        self,
        surface: pygame.Surface,
        value: str,
        design_y: int,
        size: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        rendered = self._font(max(8, round(size * scale))).render(value, True, colour)
        centre = (
            round(offset_x + self.DESIGN_SIZE[0] * scale / 2),
            round(offset_y + design_y * scale),
        )
        surface.blit(rendered, rendered.get_rect(center=centre))

    def _fitted_text(
        self,
        surface: pygame.Surface,
        value: str,
        design_rect: pygame.Rect,
        size: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        font_size = max(8, round(size * scale))
        target_width = max(1, round(design_rect.width * scale))
        font = self._font(font_size)
        while font_size > 8 and font.size(value)[0] > target_width:
            font_size -= 1
            font = self._font(font_size)
        rendered = font.render(value, True, colour)
        surface.blit(
            rendered,
            (
                round(offset_x + design_rect.x * scale),
                round(offset_y + design_rect.y * scale),
            ),
        )
