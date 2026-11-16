"""Interactive race-selection screen."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from enum import Enum
from math import radians
from pathlib import Path
from typing import ClassVar, Protocol

import pygame
from PIL import Image

from f1_replay.importers.race_catalog import (
    FastF1RaceCatalog,
    RaceCatalogError,
    RaceSummary,
)
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.components.back_button import BackButton
from f1_replay.ui.components.video_background import LoopingVideoBackground
from f1_replay.ui.country_flags import CountryFlags
from f1_replay.ui.screens.random_race import RandomRaceMetadata, RandomRaceSection
from f1_replay.ui.screens.recent_sessions import RecentSessionsSection
from f1_replay.ui.svg_images import load_compatible_svg
from f1_replay.ui.track_layouts import TrackLayouts


# 
# - __init__.py ("from f1_replay.ui.screens.start_menu import StartMenuScreen")
# - app.py ("from f1_replay.ui.screens.start_menu import StartMenuAction, StartMenuScreen")


class RaceCatalog(Protocol):
    """Boundary used by the screen to obtain race schedule records."""

    def races_for_season(self, season: int) -> list[RaceSummary]: ...


class StartMenuAction(str, Enum):
    BACK = "back"
    RACE_SELECTED = "race_selected"
    PLAY_SAVED = "play_saved"


class StartMenuSection(str, Enum):
    SEARCH = "find_race"
    RANDOM = "random_race"
    RECENT = "recent_sessions"


class StartMenuScreen:
    """Render and control the race-selection page."""

    DESIGN_SIZE = (1672, 941)
    MIN_SEASON = 2018
    MAX_RESULTS = 3
    CARD_PHOTO_COUNT = 12

    _SEASON_RECT = pygame.Rect(515, 232, 210, 88)
    _ROUND_RECT = pygame.Rect(740, 232, 250, 88)
    _SEARCH_INPUT_RECT = pygame.Rect(1005, 232, 420, 88)
    _SEARCH_BUTTON_RECT = pygame.Rect(1440, 232, 141, 88)
    _RANDOM_PICK_RECT = pygame.Rect(1320, 137, 250, 62)
    _RANDOM_FEATURE_RECT = pygame.Rect(493, 272, 1110, 315)
    _RANDOM_SELECT_RECT = pygame.Rect(1360, 506, 210, 55)
    _RANDOM_ALT_RECTS: ClassVar[tuple[pygame.Rect, ...]] = (
        pygame.Rect(493, 607, 1110, 80),
        pygame.Rect(493, 699, 1110, 80),
        pygame.Rect(493, 791, 1110, 80),
    )
    _SIDEBAR_RECT = pygame.Rect(39, 194, 394, 309)
    _CONTENT_RECT = pygame.Rect(467, 105, 1160, 797)
    _BACK_RECT = pygame.Rect(39, 815, 190, 58)
    _RESULTS_RECT = pygame.Rect(493, 389, 1110, 455)
    _SECTION_RECTS: ClassVar[dict[StartMenuSection, pygame.Rect]] = {
        StartMenuSection.SEARCH: pygame.Rect(39, 194, 394, 103),
        StartMenuSection.RANDOM: pygame.Rect(39, 297, 394, 103),
        StartMenuSection.RECENT: pygame.Rect(39, 400, 394, 103),
    }
    _SECTION_COPY: ClassVar[dict[StartMenuSection, tuple[str, str, str]]] = {
        StartMenuSection.SEARCH: (
            "search.png",
            "FIND RACE",
            "Search and replay a specific race",
        ),
        StartMenuSection.RANDOM: (
            "random.png",
            "RANDOM RACE",
            "Let us pick a race for you",
        ),
        StartMenuSection.RECENT: (
            "recent.png",
            "RECENT SESSIONS",
            "Continue your most recent replay",
        ),
    }
    _CIRCUIT_NAMES: ClassVar[dict[str, str]] = {
        "sakhir": "Bahrain International Circuit",
        "jeddah": "Jeddah Corniche Circuit",
        "melbourne": "Albert Park Circuit",
        "suzuka": "Suzuka International Racing Course",
        "shanghai": "Shanghai International Circuit",
        "miami": "Miami International Autodrome",
        "imola": "Autodromo Enzo e Dino Ferrari",
        "monte carlo": "Circuit de Monaco",
        "monaco": "Circuit de Monaco",
        "montreal": "Circuit Gilles Villeneuve",
        "barcelona": "Circuit de Barcelona-Catalunya",
        "spielberg": "Red Bull Ring",
        "silverstone": "Silverstone Circuit",
        "budapest": "Hungaroring",
        "spa-francorchamps": "Circuit de Spa-Francorchamps",
        "zandvoort": "Circuit Zandvoort",
        "monza": "Autodromo Nazionale Monza",
        "baku": "Baku City Circuit",
        "marina bay": "Marina Bay Street Circuit",
        "singapore": "Marina Bay Street Circuit",
        "austin": "Circuit of the Americas",
        "mexico city": "Autodromo Hermanos Rodriguez",
        "sao paulo": "Interlagos",
        "las vegas": "Las Vegas Strip Circuit",
        "lusail": "Lusail International Circuit",
        "yas marina": "Yas Marina Circuit",
    }

    def __init__(
        self,
        background_path: str | Path | None = None,
        font_path: str | Path | None = None,
        video_path: str | Path | None = None,
        app_settings: AppSettings | None = None,
        catalog: RaceCatalog | None = None,
        *,
        logo_path: str | Path | None = None,
        enable_video: bool | None = None,
    ) -> None:
        self.app_settings = app_settings or AppSettings.load()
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
        cache_directory = None
        if self.app_settings.project_folder is not None:
            cache_directory = (
                self.app_settings.project_folder / "database" / "cache" / "fastf1"
            )
        self.catalog = catalog or FastF1RaceCatalog(cache_directory)
        if catalog is None and self.app_settings.project_folder is not None:
            from f1_replay.importers.saved_race_catalog import SavedRaceCatalog
            self.catalog = SavedRaceCatalog(
                self.app_settings.project_folder / "database" / "connection.json", self.catalog
            )
        self._random_section = RandomRaceSection(self.app_settings)
        self._recent_section = RecentSessionsSection(self.app_settings)
        self._recent_scroll_drag = False
        self.selected_saved_plan = None

        self.selected_section = StartMenuSection.SEARCH
        self.selected_season = datetime.now(UTC).year
        self.selected_round: int | None = None
        self.selected_race: RaceSummary | None = None
        self.random_featured_index: int | None = None
        self.random_alternative_indices: list[int] = []
        self._all_races: list[RaceSummary] = []
        self.races: list[RaceSummary] = []
        self.result_index = 0
        self.search_query = ""
        self.search_focused = False
        self.hovered_control: str | None = None
        self.pressed_control: str | None = None
        self.status_message = "Choose a season, then search for races."
        self.status_is_error = False

        self._background = pygame.image.load(str(self.background_path)).convert()
        self._scaled_backgrounds: dict[tuple[int, int], pygame.Surface] = {}
        self._logo = pygame.image.load(str(self.logo_path)).convert_alpha()
        self._scaled_logo_key: tuple[int, int] | None = None
        self._scaled_logo: pygame.Surface | None = None
        self._scaled_video_key: tuple[int, tuple[int, int]] | None = None
        self._scaled_video_frame: pygame.Surface | None = None
        self._video: LoopingVideoBackground | None = None
        video_enabled = (
            self.app_settings.video_background if enable_video is None else enable_video
        )
        if video_enabled:
            resolved_video = (
                resolve_asset(Path("videos") / "Background.mp4")
                if video_path is None
                else resolve_asset(video_path)
            )
            self._video = LoopingVideoBackground(resolved_video)
        self._font_cache: dict[int, pygame.font.Font] = {}
        self._icons = {
            section: pygame.image.load(
                str(resolve_asset(Path("icons") / details[0]))
            ).convert_alpha()
            for section, details in self._SECTION_COPY.items()
        }
        self._back_button = BackButton(
            self.font_path,
            design_rect=self._BACK_RECT,
        )
        self._filter_icons = {
            "search": self._trim_transparent(
                pygame.image.load(
                    str(resolve_asset(Path("icons") / "search.png"))
                ).convert_alpha()
            ),
            "season": self._trim_transparent(
                pygame.image.load(
                    str(resolve_asset(Path("icons") / "calendar.png"))
                ).convert_alpha()
            ),
            "round": self._trim_transparent(
                pygame.image.load(
                    str(resolve_asset(Path("icons") / "flag.png"))
                ).convert_alpha()
            ),
        }
        self._icon_cache: dict[
            tuple[str, int, tuple[int, int, int]], pygame.Surface
        ] = {}
        self._asset_sources: dict[str, pygame.Surface | None] = {}
        self._scaled_assets: dict[
            tuple[str, tuple[int, int], str],
            pygame.Surface,
        ] = {}
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="race-catalog",
        )
        self._load_future: Future[list[RaceSummary]] | None = None
        self._loading_season: int | None = None
        self._closed = False

    @property
    def is_loading(self) -> bool:
        return self._load_future is not None

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._video is not None:
            self._video.close()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self._recent_section.close()
        self._random_section.close()

    def update(self, elapsed_seconds: float) -> None:
        self._random_section.update()
        if self._recent_section.update() and self.selected_section == StartMenuSection.RECENT:
            self.status_message = self._recent_section.message
        if elapsed_seconds < 0:
            raise ValueError("elapsed_seconds must be at least 0")
        if self._video is not None:
            self._video.update(elapsed_seconds)
        if self._load_future is None or not self._load_future.done():
            return

        future = self._load_future
        self._load_future = None
        loading_season = self._loading_season
        self._loading_season = None
        if loading_season != self.selected_season:
            self.status_message = "Season changed. Search to load its races."
            self.status_is_error = False
            return
        try:
            self._all_races = future.result()
        except (RaceCatalogError, OSError, RuntimeError, ValueError) as error:
            self._all_races = []
            self.races = []
            self.status_message = str(error)
            self.status_is_error = True
            return
        self._apply_search_filter()
        self.selected_round = None
        self.status_is_error = False
        if self.selected_section == StartMenuSection.RANDOM:
            self.races = list(self._all_races)
            self._set_random_selection()

    def handle_event(
        self,
        event: pygame.event.Event,
        window_size: tuple[int, int],
    ) -> StartMenuAction | None:
        if self.selected_section == StartMenuSection.RECENT:
            recent = self._recent_section
            scroll_rect = self._transform_rect(pygame.Rect(1591, 252, 22, 608), window_size)
            if recent.pending_delete is None and recent.maximum_scroll:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and scroll_rect.collidepoint(event.pos):
                    self._recent_scroll_drag = True
                if self._recent_scroll_drag and event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    fraction = max(0, min(1, (event.pos[1] - scroll_rect.top) / max(1, scroll_rect.height)))
                    recent.scroll_offset = round(fraction * recent.maximum_scroll)
                    return None
                if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._recent_scroll_drag:
                    self._recent_scroll_drag = False
                    return None
            if event.type == pygame.MOUSEWHEEL:
                recent.scroll(-event.y)
                return None
            if event.type == pygame.KEYDOWN:
                if recent.pending_delete is not None:
                    if event.key == pygame.K_ESCAPE and not recent.deleting:
                        recent.pending_delete = None
                    elif event.key == pygame.K_RETURN:
                        recent.confirm_delete()
                    return None
                if event.key in (pygame.K_UP, pygame.K_DOWN) and recent.items:
                    recent.move_selection(-1 if event.key == pygame.K_UP else 1)
                    return None
                if event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                    recent.scroll(-7 if event.key == pygame.K_PAGEUP else 7)
                    return None
                if event.key == pygame.K_DELETE:
                    recent.request_delete(recent.selected_index)
                    return None
                if event.key == pygame.K_RETURN and recent.items:
                    return self._select_saved()
        if event.type == pygame.KEYDOWN:
            return self._handle_key(event)

        if event.type == pygame.MOUSEMOTION:
            self.hovered_control = self._control_at(event.pos, window_size)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pressed_control = self._control_at(event.pos, window_size)
            self.search_focused = self.pressed_control == "search_input"

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            released = self._control_at(event.pos, window_size)
            activated = released if released == self.pressed_control else None
            self.pressed_control = None
            if activated is not None:
                return self._activate(activated)
        return None

    def _select_saved(self):
        from dataclasses import replace
        row=self._recent_section.items[self._recent_section.selected_index]
        self.selected_saved_plan=replace(row.plan(),saved_only=True,resume_requested=True,save_requested=True)
        return StartMenuAction.PLAY_SAVED

    def render(self, surface: pygame.Surface) -> None:
        scale, offset_x, offset_y, viewport_size = self._layout(surface.get_size())
        surface.fill((0, 0, 0))
        background = (
            self._scaled_background(viewport_size)
            if self._video is None
            else self._video_frame(viewport_size)
        )
        surface.blit(
            background,
            (offset_x, offset_y),
        )
        self._draw_logo_overlay(surface, scale, offset_x, offset_y)
        self._draw_sidebar(surface, scale, offset_x, offset_y)
        self._draw_content(surface, scale, offset_x, offset_y)

    def _draw_logo_overlay(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        logo = self._scaled_logo_for(surface.get_size())
        # These design coordinates preserve the Settings logo's exact position
        # and size after each screen's 16:9 layout scaling is applied.
        x = round(offset_x + 77.5 * scale)
        y = max(0, round(offset_y + 12.2 * scale))
        surface.blit(logo, (x, y))

    def _scaled_logo_for(self, surface_size: tuple[int, int]) -> pygame.Surface:
        scale, _, _, _ = self._layout(surface_size)
        target_width = max(120, round(278.7 * scale))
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

    def _handle_key(self, event: pygame.event.Event) -> StartMenuAction | None:
        key = event.key
        sections = list(StartMenuSection)
        if self.search_focused:
            if key == pygame.K_ESCAPE:
                self.search_focused = False
                return None
            if key == pygame.K_BACKSPACE:
                self.search_query = self.search_query[:-1]
                self._apply_search_filter()
                return None
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self._all_races:
                    self._apply_search_filter()
                else:
                    self._begin_load()
                return None
            character = getattr(event, "unicode", "")
            if character.isprintable() and len(self.search_query) < 48:
                self.search_query += character
                self._apply_search_filter()
            return None
        if self.selected_section == StartMenuSection.RANDOM and key in (pygame.K_TAB, pygame.K_LEFT, pygame.K_RIGHT):
            controls = ["random_pick", "random_select"] + [f"random_alternative:{i}" for i in self.random_alternative_indices]
            current = controls.index(self.hovered_control) if self.hovered_control in controls else -1
            step = -1 if key == pygame.K_LEFT or (key == pygame.K_TAB and getattr(event, "mod", 0) & pygame.KMOD_SHIFT) else 1
            self.hovered_control = controls[(current + step) % len(controls)]
            return None
        if self.selected_section == StartMenuSection.RANDOM and key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            control = self.hovered_control if (self.hovered_control or "").startswith("random_") else "random_select"
            return self._activate(control) if self.selected_race else self._activate("random_pick")
        if self.selected_section == StartMenuSection.RANDOM and key == pygame.K_r:
            if self.selected_race is not None:
                self._random_section.prepare([self.selected_race] + [self.races[i] for i in self.random_alternative_indices])
            return None
        if key == pygame.K_ESCAPE:
            return StartMenuAction.BACK
        if key in (pygame.K_UP, pygame.K_w):
            index = sections.index(self.selected_section)
            self.selected_section = sections[(index - 1) % len(sections)]
            return None
        if key in (pygame.K_DOWN, pygame.K_s):
            index = sections.index(self.selected_section)
            self.selected_section = sections[(index + 1) % len(sections)]
            return None
        if key in (pygame.K_LEFT, pygame.K_a):
            if self.races:
                self.result_index = (self.result_index - 1) % len(self.races)
            else:
                self.selected_season = max(
                    self.MIN_SEASON,
                    self.selected_season - 1,
                )
            return None
        if key in (pygame.K_RIGHT, pygame.K_d):
            if self.races:
                self.result_index = (self.result_index + 1) % len(self.races)
            else:
                self.selected_season = min(
                    self._maximum_season(),
                    self.selected_season + 1,
                )
            return None
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if self.selected_section == StartMenuSection.SEARCH:
                if self.races:
                    return self._select_visible_race()
                if self._all_races:
                    self.search_focused = True
                else:
                    self._begin_load()
            elif self.selected_section == StartMenuSection.RANDOM:
                if self.selected_race is None:
                    self._pick_random_season()
                else:
                    return self._select_visible_race()
            elif self.selected_section == StartMenuSection.RECENT:
                self._show_recent_empty_state()
        return None

    def _activate(self, control: str) -> StartMenuAction | None:
        if control.startswith("recent_"):
            recent = self._recent_section
            if control == "recent_cancel" and not recent.deleting:
                recent.pending_delete = None
            elif control == "recent_confirm":
                recent.confirm_delete()
            elif recent.pending_delete is None:
                if control.startswith("recent_scroll:"):
                    recent.scroll_offset = round(int(control.split(":")[1]) / 6 * recent.maximum_scroll)
                elif control.startswith("recent_delete:"):
                    recent.request_delete(int(control.split(":")[1]))
                elif control.startswith("recent_row:"):
                    recent.selected_index = int(control.split(":")[1])
                    return self._select_saved()
            return None
        if control == StartMenuAction.BACK.value:
            return StartMenuAction.BACK
        if control.startswith("section:"):
            self.selected_section = StartMenuSection(control.partition(":")[2])
            if self.selected_section == StartMenuSection.RANDOM:
                self._pick_random_season()
            elif self.selected_section == StartMenuSection.RECENT:
                self._show_recent_empty_state()
            return None
        if control == "random_pick":
            self._pick_random_season()
            return None
        if control == "random_select":
            if self.is_loading or self.selected_race is None or self.random_featured_index is None:
                return None
            self.result_index = self.random_featured_index
            return self._select_visible_race()
        if control.startswith("random_alternative:"):
            try:
                race_index = int(control.partition(":")[2])
            except ValueError:
                return None
            self._promote_random_alternative(race_index)
            return None        
        if control == "season_previous":
            self.selected_season = max(self.MIN_SEASON, self.selected_season - 1)
            self._clear_results()
        elif control == "season_next":
            self.selected_season = min(
                self._maximum_season(),
                self.selected_season + 1,
            )
            self._clear_results()
        elif control == "round_previous" and self.races:
            self._change_result_page(-1)
        elif control == "round_next" and self.races:
            self._change_result_page(1)
        elif control == "search_input":
            self.search_focused = True
        elif control == "search_submit":
            if self._all_races:
                self._apply_search_filter()
            else:
                self._begin_load()
        elif control.startswith("race:"):
            self.result_index = int(control.partition(":")[2])
            return self._select_visible_race()
        return None

    def _begin_load(self) -> None:
        if self.is_loading:
            return
        self.status_message = f"Loading the {self.selected_season} schedule..."
        self.status_is_error = False
        self._all_races = []
        self.races = []
        self._loading_season = self.selected_season
        self._load_future = self._executor.submit(
            self.catalog.races_for_season,
            self.selected_season,
        )

    def _choose_random(self) -> None:
        if not self._set_random_selection():
            self._begin_load()

    def _pick_random_season(self) -> None:
        if self.is_loading:
            return
        self.selected_season = self._random_section.choose_season(
            self.MIN_SEASON,
            self._maximum_season(),
        )
        self._clear_results()
        self.status_message = "Choosing a random season and race..."
        self._begin_load()

    def _set_random_selection(self) -> bool:
        if self._all_races:
            self.races = list(self._all_races)
        selection = self._random_section.choose(self.races)
        if selection is None:
            return False
        self.random_featured_index, self.selected_race = selection
        self.result_index = self.random_featured_index
        alternatives = self._random_section.alternatives(
            self.races,
            self.random_featured_index,
        )
        self.random_alternative_indices = alternatives
        self._random_section.prepare([self.selected_race] + [self.races[i] for i in alternatives])
        self.status_message = f"Random choice: {self.selected_race.event_name}"
        self.status_is_error = False
        return True

    def _promote_random_alternative(self, race_index: int) -> bool:
        """Promote one displayed alternative without reshuffling the other rows."""
        if not 0 <= race_index < len(self.races):
            return False
        try:
            alternative_position = self.random_alternative_indices.index(race_index)
        except ValueError:
            return False

        previous_featured = self.random_featured_index
        self.random_featured_index = race_index
        self.selected_race = self.races[race_index]
        self.result_index = race_index
        if (
            previous_featured is not None
            and 0 <= previous_featured < len(self.races)
            and previous_featured != race_index
        ):
            self.random_alternative_indices[alternative_position] = previous_featured
        else:
            self.random_alternative_indices.pop(alternative_position)
        self.status_message = f"Random choice: {self.selected_race.event_name}"
        self.status_is_error = False
        return True

    def _select_visible_race(self) -> StartMenuAction:
        self.selected_race = self.races[self.result_index]
        self.status_message = f"Selected {self.selected_race.event_name}."
        self.status_is_error = False
        return StartMenuAction.RACE_SELECTED

    def _show_recent_empty_state(self) -> None:
        self.status_message = self._recent_section.activation_message()
        self.status_is_error = False

    def _clear_results(self) -> None:
        self._all_races = []
        self.races = []
        self.selected_race = None
        self.result_index = 0
        self.selected_round = None
        self.random_featured_index = None
        self.random_alternative_indices = []
        self.status_message = "Season changed. Search to load its races."
        self.status_is_error = False

    def _apply_search_filter(self) -> None:
        query = self.search_query.strip().casefold()
        if self.selected_section != StartMenuSection.SEARCH or not query:
            self.races = list(self._all_races)
        else:
            self.races = [
                race
                for race in self._all_races
                if query
                in " ".join(
                    (
                        race.event_name,
                        race.location,
                        race.country,
                        self._circuit_name(race),
                    )
                ).casefold()
            ]

        self.result_index = 0
        self.selected_race = None
        self.status_is_error = False
        if self._all_races:
            self.status_message = (
                f"Found {len(self.races)} matching races."
                if query
                else f"Found {len(self.races)} races."
            )

    def _change_result_page(self, direction: int) -> None:
        if direction not in (-1, 1):
            raise ValueError("direction must be -1 or 1")
        page_count = (len(self.races) - 1) // self.MAX_RESULTS + 1
        current_page = self.result_index // self.MAX_RESULTS
        next_page = (current_page + direction) % page_count
        self.result_index = next_page * self.MAX_RESULTS

    def _round_range_label(self) -> str:
        if not self.races:
            return "Rounds 1-3" if not self._all_races else "No rounds"
        page_start = self.result_index // self.MAX_RESULTS * self.MAX_RESULTS
        first_round = self.races[page_start].round_number
        last_round = self.races[
            min(page_start + self.MAX_RESULTS - 1, len(self.races) - 1)
        ].round_number
        if first_round == last_round:
            return f"Round {first_round}"
        return f"Rounds {first_round}-{last_round}"

    def _draw_sidebar(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        sidebar = self._scale_rect(self._SIDEBAR_RECT, scale, offset_x, offset_y)
        self._draw_panel(surface, sidebar, (3, 5, 8, 225), (40, 43, 50), scale)

        for section, design_rect in self._SECTION_RECTS.items():
            rect = self._scale_rect(design_rect, scale, offset_x, offset_y)
            selected = section == self.selected_section
            hovered = self.hovered_control == f"section:{section.value}"
            if selected or hovered:
                self._draw_panel(
                    surface,
                    rect,
                    (72, 5, 10, 165) if selected else (23, 24, 29, 190),
                    (255, 24, 24) if selected else (80, 82, 90),
                    scale,
                )
            if section != StartMenuSection.RECENT:
                line_y = rect.bottom
                pygame.draw.line(
                    surface,
                    (35, 37, 43),
                    (rect.left + round(22 * scale), line_y),
                    (rect.right - round(22 * scale), line_y),
                )
            icon_colour = (255, 35, 35) if selected else (235, 237, 241)
            icon = self._icon(
                section.value, self._icons[section], 55, scale, icon_colour
            )
            surface.blit(
                icon,
                icon.get_rect(
                    center=(
                        rect.left + round(42 * scale),
                        rect.centery - round(5 * scale),
                    )
                ),
            )
            _, title, subtitle = self._SECTION_COPY[section]
            self._text(
                surface,
                title,
                (rect.left + round(82 * scale), rect.top + round(25 * scale)),
                21,
                (255, 255, 255),
                scale,
                scaled_position=True,
            )
            self._text(
                surface,
                subtitle,
                (rect.left + round(82 * scale), rect.top + round(59 * scale)),
                14,
                (178, 181, 188),
                scale,
                scaled_position=True,
            )

        self._back_button.hovered = self.hovered_control == StartMenuAction.BACK.value
        self._back_button.draw(surface, scale, offset_x, offset_y)

    def _draw_content(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        content = self._scale_rect(self._CONTENT_RECT, scale, offset_x, offset_y)
        self._draw_panel(surface, content, (2, 4, 7, 218), (42, 44, 51), scale)
        title, subtitle = self._content_copy()
        self._text(
            surface,
            title,
            (500, 134),
            35,
            (248, 249, 252),
            scale,
            offset_x,
            offset_y,
        )
        self._text(
            surface,
            subtitle,
            (500, 179),
            16,
            (180, 183, 190),
            scale,
            offset_x,
            offset_y,
        )

        if self.selected_section == StartMenuSection.SEARCH:
            self._draw_filters(surface, scale, offset_x, offset_y)
            self._draw_results(surface, scale, offset_x, offset_y)
        elif self.selected_section == StartMenuSection.RANDOM:
            self._draw_random_content(surface, scale, offset_x, offset_y)
        else:
            self._draw_empty_content(surface, scale, offset_x, offset_y)

    def _draw_random_content(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        pick_rect = self._scale_rect(
            self._RANDOM_PICK_RECT,
            scale,
            offset_x,
            offset_y,
        )
        pick_active = self.hovered_control == "random_pick" and not self.is_loading
        self._draw_panel(
            surface,
            pick_rect,
            (82, 3, 10, 225) if pick_active else (7, 9, 13, 235),
            (255, 30, 30),
            scale,
        )
        self._draw_centred_text(
            surface,
            "CHOOSING..." if self.is_loading else "PICK RANDOM RACE",
            pick_rect.move(-round(15 * scale), 0),
            16,
            (250, 250, 252),
            scale,
        )
        pick_icon = self._icon(
            "random_pick",
            self._icons[StartMenuSection.RANDOM],
            28,
            scale,
            (255, 35, 35),
        )
        surface.blit(
            pick_icon,
            pick_icon.get_rect(
                center=(pick_rect.right - round(25 * scale), pick_rect.centery)
            ),
        )

        featured_rect = self._scale_rect(
            self._RANDOM_FEATURE_RECT,
            scale,
            offset_x,
            offset_y,
        )
        self._draw_panel(surface, featured_rect, (3, 5, 8, 225), (45, 47, 54), scale)
        if self.selected_race is None:
            if self.is_loading:
                self._draw_spinner(surface, featured_rect.center, scale)
            self._draw_centred_text(
                surface,
                self.status_message,
                (
                    featured_rect.move(0, round(38 * scale))
                    if self.is_loading
                    else featured_rect
                ),
                18,
                (255, 105, 105) if self.status_is_error else (190, 193, 201),
                scale,
            )
            return

        stats = self._random_section.get_stats_for(self.selected_race)
        self._draw_random_featured_race(
            surface,
            featured_rect,
            self.selected_race,
            stats,
            scale,
        )
        for row_index, race_index in enumerate(self.random_alternative_indices[:3]):
            if not 0 <= race_index < len(self.races):
                continue
            row_rect = self._scale_rect(
                self._RANDOM_ALT_RECTS[row_index],
                scale,
                offset_x,
                offset_y,
            )
            alt_race = self.races[race_index]
            alt_stats = self._random_section.get_stats_for(alt_race)
            self._draw_random_alternative(
                surface,
                row_rect,
                alt_race,
                alt_stats,
                scale,
            )

    def _draw_random_featured_race(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        race: RaceSummary,
        stats: RandomRaceMetadata,
        scale: float,
    ) -> None:
        image_width = round(500 * scale)
        image_rect = pygame.Rect(
            rect.left + 1, rect.top + 1, image_width, rect.height - 2
        )
        photo = self._card_photo(race, image_rect.size)
        if photo is not None:
            surface.blit(
                self._rounded_surface(photo, max(6, round(11 * scale))),
                image_rect,
            )

        details_left = image_rect.right + round(36 * scale)
        details_right = rect.right - round(28 * scale)
        flag_rect = pygame.Rect(
            details_left,
            rect.top + round(35 * scale),
            round(42 * scale),
            round(27 * scale),
        )
        flag = self._country_flag(race.country, flag_rect.size)
        if flag is not None:
            surface.blit(flag, flag_rect)
        title_left = (
            flag_rect.right + round(15 * scale) if flag is not None else details_left
        )
        self._draw_fitted_text(
            surface,
            race.event_name.upper(),
            pygame.Rect(
                title_left,
                rect.top + round(27 * scale),
                details_right - title_left - round(100 * scale),
                round(38 * scale),
            ),
            21,
            (250, 250, 252),
            scale,
        )
        self._draw_fitted_text(
            surface,
            self._circuit_name(race),
            pygame.Rect(
                title_left,
                rect.top + round(67 * scale),
                details_right - title_left - round(100 * scale),
                round(30 * scale),
            ),
            15,
            (180, 183, 190),
            scale,
        )
        map_rect = pygame.Rect(
            details_right - round(85 * scale),
            rect.top + round(24 * scale),
            round(85 * scale),
            round(67 * scale),
        )
        track_map = self._small_track_map(race, map_rect.size)
        if track_map is not None:
            surface.blit(track_map, map_rect)

        line_y = rect.top + round(118 * scale)
        pygame.draw.line(
            surface,
            (38, 40, 47),
            (details_left, line_y),
            (details_right, line_y),
            width=max(1, round(scale)),
        )
        metadata = (
            ("SEASON", str(race.season)),
            ("RACE DATE", race.display_date),
            ("LAPS", stats.laps_text),
            ("WEATHER" if stats.weather_summary else "AIR TEMP", stats.weather_text),
        )
        metadata_top = line_y + round(24 * scale)
        column_width = (details_right - details_left) // len(metadata)
        for column, (label, value) in enumerate(metadata):
            column_left = details_left + column * column_width
            if column:
                pygame.draw.line(
                    surface,
                    (38, 40, 47),
                    (column_left - round(13 * scale), metadata_top),
                    (column_left - round(13 * scale), metadata_top + round(54 * scale)),
                )
            self._text(
                surface,
                label,
                (column_left, metadata_top),
                12,
                (151, 154, 162),
                scale,
                scaled_position=True,
            )
            self._draw_fitted_text(
                surface,
                value,
                pygame.Rect(
                    column_left,
                    metadata_top + round(23 * scale),
                    column_width - round(20 * scale),
                    round(28 * scale),
                ),
                14,
                (237, 238, 242),
                scale,
            )

        select_rect = self._scale_rect(
            self._RANDOM_SELECT_RECT,
            scale,
            0,
            0,
        )
        select_rect.x += rect.left - round(self._RANDOM_FEATURE_RECT.x * scale)
        select_rect.y += rect.top - round(self._RANDOM_FEATURE_RECT.y * scale)
        self._draw_panel(
            surface,
            select_rect,
            (82, 3, 10, 225) if self.hovered_control == "random_select" else (7, 9, 13, 235),
            (255, 30, 30),
            scale,
        )
        self._draw_centred_text(
            surface,
            "SELECT RACE  >",
            select_rect,
            16,
            (250, 250, 252),
            scale,
        )

    def _draw_random_alternative(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        race: RaceSummary,
        stats: RandomRaceMetadata,
        scale: float,
    ) -> None:
        active = self.hovered_control == f"random_alternative:{self.races.index(race)}"
        self._draw_panel(
            surface,
            rect,
            (45, 10, 16, 225) if active else (3, 5, 8, 225),
            (255, 45, 45) if active else (38, 40, 47),
            scale,
        )
        flag_rect = pygame.Rect(
            rect.left + round(25 * scale),
            rect.centery - round(13 * scale),
            round(39 * scale),
            round(26 * scale),
        )
        flag = self._country_flag(race.country, flag_rect.size)
        if flag is not None:
            surface.blit(flag, flag_rect)
        text_left = flag_rect.right + round(18 * scale)
        self._draw_fitted_text(
            surface,
            race.event_name.upper(),
            pygame.Rect(
                text_left,
                rect.top + round(13 * scale),
                round(380 * scale),
                round(29 * scale),
            ),
            15,
            (245, 246, 249),
            scale,
        )
        self._draw_fitted_text(
            surface,
            self._circuit_name(race),
            pygame.Rect(
                text_left,
                rect.top + round(43 * scale),
                round(380 * scale),
                round(24 * scale),
            ),
            12,
            (165, 168, 176),
            scale,
        )
        columns = (
            ("SEASON", str(race.season), 480, 78),
            ("RACE DATE", race.display_date, 570, 153),
            ("LAPS", stats.laps_text, 741, 82),
            ("WEATHER" if stats.weather_summary else "AIR TEMP", stats.weather_text, 813, 300),
        )
        for label, value, left, width in columns:
            column = pygame.Rect(
                rect.left + round(left * scale), rect.top,
                round(width * scale), rect.height,
            )
            pygame.draw.line(
                surface, (38, 40, 47),
                (column.left, rect.top + round(16 * scale)),
                (column.left, rect.bottom - round(16 * scale)),
            )
            inset = round(12 * scale)
            self._draw_fitted_text(
                surface, label,
                pygame.Rect(column.left + inset, rect.top + round(12 * scale),
                            column.width - 2 * inset, round(19 * scale)),
                11, (151, 154, 162), scale,
            )
            self._draw_fitted_text(
                surface, value,
                pygame.Rect(column.left + inset, rect.top + round(36 * scale),
                            column.width - 2 * inset, round(29 * scale)),
                13, (237, 238, 242), scale,
            )

    def _draw_filters(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:

        season_rect = self._scale_rect(self._SEASON_RECT, scale, offset_x, offset_y)
        round_rect = self._scale_rect(self._ROUND_RECT, scale, offset_x, offset_y)
        search_rect = self._scale_rect(
            self._SEARCH_INPUT_RECT,
            scale,
            offset_x,
            offset_y,
        )
        search_button_rect = self._scale_rect(
            self._SEARCH_BUTTON_RECT,
            scale,
            offset_x,
            offset_y,
        )

        search_active = self.search_focused or self.hovered_control == "search_input"
        button_hovered = self.hovered_control == "search_submit"
        self._draw_panel(surface, season_rect, (7, 9, 13, 235), (56, 58, 66), scale)
        self._draw_panel(surface, round_rect, (7, 9, 13, 235), (56, 58, 66), scale)
        self._draw_panel(
            surface,
            search_rect,
            (9, 11, 15, 240),
            (255, 30, 30) if search_active else (56, 58, 66),
            scale,
        )
        self._draw_panel(
            surface,
            search_button_rect,
            (82, 3, 10, 235) if button_hovered else (7, 9, 13, 235),
            (255, 30, 30),
            scale,
        )

        season_icon = self._icon(
            "filter_season",
            self._filter_icons["season"],
            20,
            scale,
            (238, 240, 244),
        )
        season_text = self._font(max(9, round(17 * scale))).render(
            str(self.selected_season),
            True,
            (245, 246, 249),
        )
        season_group_width = (
            season_icon.get_width() + round(10 * scale) + season_text.get_width()
        )
        season_group_left = season_rect.centerx - season_group_width // 2
        surface.blit(
            season_icon,
            season_icon.get_rect(midleft=(season_group_left, season_rect.centery)),
        )
        surface.blit(
            season_text,
            season_text.get_rect(
                midleft=(
                    season_group_left + season_icon.get_width() + round(10 * scale),
                    season_rect.centery,
                )
            ),
        )
        self._draw_selector_arrows(surface, season_rect, scale)

        round_icon = self._icon(
            "filter_round",
            self._filter_icons["round"],
            20,
            scale,
            (238, 240, 244),
        )
        round_text = self._font(max(9, round(16 * scale))).render(
            self._round_range_label(),
            True,
            (245, 246, 249),
        )
        round_group_width = (
            round_icon.get_width() + round(9 * scale) + round_text.get_width()
        )
        round_group_left = round_rect.centerx - round_group_width // 2
        surface.blit(
            round_icon,
            round_icon.get_rect(midleft=(round_group_left, round_rect.centery)),
        )
        surface.blit(
            round_text,
            round_text.get_rect(
                midleft=(
                    round_group_left + round_icon.get_width() + round(9 * scale),
                    round_rect.centery,
                )
            ),
        )
        self._draw_selector_arrows(surface, round_rect, scale)

        search_icon = self._icon(
            "filter_search",
            self._filter_icons["search"],
            20,
            scale,
            (230, 232, 238),
        )
        search_icon_rect = search_icon.get_rect(
            midleft=(search_rect.left + round(19 * scale), search_rect.centery)
        )
        surface.blit(search_icon, search_icon_rect)
        search_font = self._font(max(9, round(17 * scale)))
        search_left = search_icon_rect.right + round(13 * scale)
        search_width = search_rect.right - round(20 * scale) - search_left
        if self.search_query:
            visible_query = self.search_query
            while visible_query and search_font.size(visible_query)[0] > search_width:
                visible_query = visible_query[1:]
            search_text = visible_query
            search_colour = (245, 246, 249)
        elif self.search_focused:
            search_text = ""
            search_colour = (245, 246, 249)
        else:
            search_text = "Search race, circuit or country"
            search_colour = (142, 145, 153)
        rendered_search = search_font.render(search_text, True, search_colour)
        surface.blit(
            rendered_search,
            rendered_search.get_rect(midleft=(search_left, search_rect.centery)),
        )
        if self.search_focused and (pygame.time.get_ticks() // 500) % 2 == 0:
            cursor_x = min(
                search_left + rendered_search.get_width() + round(2 * scale),
                search_rect.right - round(18 * scale),
            )
            pygame.draw.line(
                surface,
                (255, 45, 45),
                (cursor_x, search_rect.top + round(18 * scale)),
                (cursor_x, search_rect.bottom - round(18 * scale)),
                width=max(1, round(2 * scale)),
            )

        button_text = self._font(max(9, round(16 * scale))).render(
            "SEARCH",
            True,
            (245, 246, 249),
        )
        surface.blit(
            button_text,
            button_text.get_rect(center=search_button_rect.center),
        )

    def _draw_selector_arrows(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        scale: float,
    ) -> None:
        arrow_font = self._font(max(9, round(26 * scale)))
        left = arrow_font.render("<", True, (210, 212, 218))
        right = arrow_font.render(">", True, (210, 212, 218))
        surface.blit(
            left,
            left.get_rect(center=(rect.left + round(18 * scale), rect.centery)),
        )
        surface.blit(
            right,
            right.get_rect(center=(rect.right - round(18 * scale), rect.centery)),
        )

    def _draw_results(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        colour = (255, 75, 75) if self.status_is_error else (255, 35, 35)
        heading = "RACE RESULTS" if self.races or self._all_races else "STATUS"
        self._text(surface, heading, (493, 359), 15, colour, scale, offset_x, offset_y)
        results_rect = self._scale_rect(self._RESULTS_RECT, scale, offset_x, offset_y)

        if not self.races:
            self._draw_panel(surface, results_rect, (3, 5, 8, 205), (34, 36, 42), scale)
            if self.is_loading:
                self._draw_spinner(surface, results_rect.center, scale)
            self._draw_centred_text(
                surface,
                self.status_message,
                (
                    results_rect.move(0, round(42 * scale))
                    if self.is_loading
                    else results_rect
                ),
                19,
                (255, 105, 105) if self.status_is_error else (190, 193, 201),
                scale,
            )
            return

        page_start = (self.result_index // self.MAX_RESULTS) * self.MAX_RESULTS
        visible = self.races[page_start : page_start + self.MAX_RESULTS]
        gap = round(16 * scale)
        card_width = (
            results_rect.width - gap * (self.MAX_RESULTS - 1)
        ) // self.MAX_RESULTS
        card_height = results_rect.height - round(24 * scale)
        for page_index, race in enumerate(visible):
            race_index = page_start + page_index
            rect = pygame.Rect(
                results_rect.left + page_index * (card_width + gap),
                results_rect.top,
                card_width,
                card_height,
            )
            self._draw_race_card(
                surface,
                rect,
                race,
                race_index,
                scale,
            )

        page_number = page_start // self.MAX_RESULTS + 1
        page_count = (len(self.races) - 1) // self.MAX_RESULTS + 1
        footer = self.status_message
        if page_count > 1:
            footer = f"{footer}  Page {page_number} of {page_count}."
        self._text(
            surface,
            footer,
            (493, 857),
            13,
            (180, 183, 190),
            scale,
            offset_x,
            offset_y,
        )

    def _draw_race_card(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        race: RaceSummary,
        race_index: int,
        scale: float,
    ) -> None:
        selected = race_index == self.result_index
        hovered = self.hovered_control == f"race:{race_index}"
        border = (
            (255, 30, 30) if selected else (102, 105, 114) if hovered else (43, 45, 52)
        )
        self._draw_panel(surface, rect, (5, 7, 10, 242), border, scale)

        inset = max(1, round(scale))
        photo_height = round(rect.height * 0.70)
        photo_rect = pygame.Rect(
            rect.left + inset,
            rect.top + inset,
            rect.width - inset * 2,
            photo_height,
        )
        photo = self._card_photo(race, photo_rect.size)
        if photo is not None:
            surface.blit(
                self._rounded_surface(photo, max(6, round(11 * scale))),
                photo_rect,
            )
        else:
            pygame.draw.rect(
                surface,
                (13, 15, 19),
                photo_rect,
                border_radius=max(6, round(11 * scale)),
            )

        info_rect = pygame.Rect(
            rect.left + inset,
            photo_rect.bottom,
            rect.width - inset * 2,
            rect.bottom - photo_rect.bottom - inset,
        )
        if selected:
            tint = pygame.Surface(info_rect.size, pygame.SRCALPHA)
            tint.fill((78, 0, 7, 72))
            surface.blit(tint, info_rect)

        padding = round(17 * scale)
        flag_rect = pygame.Rect(
            info_rect.left + padding,
            info_rect.top + round(18 * scale),
            round(28 * scale),
            round(18 * scale),
        )
        flag = self._country_flag(race.country, flag_rect.size)
        if flag is not None:
            surface.blit(flag, flag_rect)

        title_left = flag_rect.right + round(10 * scale)
        if flag is None:
            title_left = info_rect.left + padding
        self._draw_fitted_text(
            surface,
            race.event_name.upper(),
            pygame.Rect(
                title_left,
                info_rect.top + round(12 * scale),
                info_rect.right - padding - title_left,
                round(32 * scale),
            ),
            15,
            (252, 252, 254),
            scale,
        )

        map_size = (round(62 * scale), round(54 * scale))
        map_rect = pygame.Rect(
            info_rect.right - padding - map_size[0],
            info_rect.top + round(56 * scale),
            *map_size,
        )
        track_map = self._small_track_map(race, map_rect.size)
        if track_map is not None:
            surface.blit(track_map, map_rect)

        metadata_width = (
            map_rect.left - round(10 * scale)
            if track_map is not None
            else info_rect.right - padding
        ) - (info_rect.left + padding)
        metadata_left = info_rect.left + padding
        self._draw_fitted_text(
            surface,
            f"Round {race.round_number}  \u2022  {race.display_date}",
            pygame.Rect(
                metadata_left,
                info_rect.top + round(54 * scale),
                metadata_width,
                round(27 * scale),
            ),
            12,
            (190, 193, 201),
            scale,
        )
        self._draw_fitted_text(
            surface,
            self._circuit_name(race),
            pygame.Rect(
                metadata_left,
                info_rect.top + round(84 * scale),
                metadata_width,
                round(29 * scale),
            ),
            12,
            (190, 193, 201),
            scale,
        )

    def _draw_recent_rows(self, surface, scale, offset_x, offset_y):
        recent = self._recent_section
        transform = lambda rect: self._scale_rect(rect, scale, offset_x, offset_y)
        message = recent.message
        if recent.pending_delete is not None:
            row = recent.pending_delete
            message = f"Delete {row.season} {row.event_name} / {row.session_type.title()}?"
            for name, label, x in (("recent_confirm", "DELETE", 1120), ("recent_cancel", "CANCEL", 1330)):
                rect = transform(pygame.Rect(x, 207, 190, 38))
                self._draw_panel(surface, rect, (82, 3, 10, 225), (255, 30, 30), scale)
                self._draw_centred_text(surface, label, rect, 13, (245, 245, 245), scale)
        self._draw_fitted_text(surface, message,
                              transform(pygame.Rect(500, 208, 600 if recent.pending_delete else 1060, 32)),
                              13, (185, 188, 195), scale)
        for slot, index in enumerate(range(recent.scroll_offset, min(len(recent.items), recent.scroll_offset + recent.VISIBLE_ROWS))):
            row = recent.items[index]
            y = 250 + slot * 88
            rect = transform(pygame.Rect(493, y, 1090, 80))
            active = index == recent.selected_index or self.hovered_control == f"recent_row:{index}"
            self._draw_panel(surface, rect, (3, 5, 8, 225), (255, 45, 45) if active else (38, 40, 47), scale)
            flag_rect = transform(pygame.Rect(518, y + 27, 39, 26))
            flag = self._country_flag(row.country_name or "", flag_rect.size)
            if flag is not None:
                surface.blit(flag, flag_rect)
            self._draw_fitted_text(surface, row.event_name.upper(), transform(pygame.Rect(575, y + 13, 390, 29)), 15, (245, 246, 249), scale)
            self._draw_fitted_text(surface, row.circuit_name or "Circuit unavailable", transform(pygame.Rect(575, y + 43, 390, 24)), 12, (165, 168, 176), scale)
            kind = {"race": "MAIN RACE", "sprint": "SPRINT", "qualifying": "QUALIFYING"}.get(row.session_type, row.session_type.upper())
            self._draw_centred_text(surface, kind, transform(pygame.Rect(995, y + 15, 360, 50)), 16, (235, 237, 242), scale)
            delete_rect = transform(pygame.Rect(1518, y + 16, 48, 48))
            if self.hovered_control == f"recent_delete:{index}":
                self._draw_panel(surface, delete_rect, (82, 3, 10, 225), (255, 30, 30), scale)
            icon = self._asset_source(Path("icons") / "bin.png")
            if icon is not None:
                colour = (255, 65, 65) if self.hovered_control == f"recent_delete:{index}" else (205, 210, 220)
                fitted = self._icon("recent_bin", icon, 30, scale, colour)
                surface.blit(fitted, fitted.get_rect(center=delete_rect.center))
        if recent.maximum_scroll:
            track = transform(pygame.Rect(1597, 252, 8, 608))
            pygame.draw.rect(surface, (42, 44, 51), track, border_radius=3)
            height = max(round(35 * scale), round(track.height * recent.VISIBLE_ROWS / len(recent.items)))
            top = track.top + round((track.height - height) * recent.scroll_offset / recent.maximum_scroll)
            pygame.draw.rect(surface, (165, 168, 176), pygame.Rect(track.left, top, track.width, height), border_radius=3)

    def _draw_empty_content(
        self,
        surface: pygame.Surface,
        scale: float,
        offset_x: int,
        offset_y: int,
    ) -> None:
        if self.selected_section == StartMenuSection.RECENT and self._recent_section.items:
            self._draw_recent_rows(surface, scale, offset_x, offset_y)
            return
        rect = self._scale_rect(
            pygame.Rect(493, 236, 1110, 608),
            scale,
            offset_x,
            offset_y,
        )
        self._draw_panel(surface, rect, (3, 5, 8, 205), (34, 36, 42), scale)
        self._draw_centred_text(
            surface,
            self.status_message,
            rect,
            21,
            (190, 193, 201),
            scale,
        )

    def _content_copy(self) -> tuple[str, str]:
        if self.selected_section == StartMenuSection.SEARCH:
            return "FIND RACE", "Search for a Formula 1 race to replay."
        if self.selected_section == StartMenuSection.RANDOM:
            return self._random_section.title, self._random_section.subtitle
        if self.selected_section == StartMenuSection.RECENT:
            return self._recent_section.title, self._recent_section.subtitle
        raise AssertionError(f"Unhandled section: {self.selected_section}")

    def _control_at(
        self,
        position: tuple[int, int],
        window_size: tuple[int, int],
    ) -> str | None:
        if self.selected_section == StartMenuSection.RECENT:
            recent = self._recent_section
            if recent.pending_delete is not None:
                for name, rect in (("recent_confirm", pygame.Rect(1120, 207, 190, 38)), ("recent_cancel", pygame.Rect(1330, 207, 190, 38))):
                    if self._transform_rect(rect, window_size).collidepoint(position):
                        return name
                return None
            if recent.maximum_scroll:
                for slot in range(recent.VISIBLE_ROWS):
                    rect = pygame.Rect(1591, 252 + slot * 88, 22, 88)
                    if self._transform_rect(rect, window_size).collidepoint(position):
                        return f"recent_scroll:{slot}"
            for slot, index in enumerate(range(recent.scroll_offset, min(len(recent.items), recent.scroll_offset + recent.VISIBLE_ROWS))):
                if self._transform_rect(pygame.Rect(1518, 266 + slot * 88, 48, 48), window_size).collidepoint(position):
                    return f"recent_delete:{index}"
                if self._transform_rect(pygame.Rect(493, 250 + slot * 88, 1090, 80), window_size).collidepoint(position):
                    return f"recent_row:{index}"
        for section, rect in self._SECTION_RECTS.items():
            if self._transform_rect(rect, window_size).collidepoint(position):
                return f"section:{section.value}"
        if self._transform_rect(self._BACK_RECT, window_size).collidepoint(position):
            return StartMenuAction.BACK.value
        if self.selected_section == StartMenuSection.RANDOM:
            random_pick = self._transform_rect(self._RANDOM_PICK_RECT, window_size)
            if random_pick.collidepoint(position):
                return "random_pick"
            random_select = self._transform_rect(
                self._RANDOM_SELECT_RECT,
                window_size,
            )
            if self.selected_race is not None and random_select.collidepoint(position):
                return "random_select"
            for row_index, race_index in enumerate(self.random_alternative_indices[:3]):
                if not 0 <= race_index < len(self.races):
                    continue
                alternative_rect = self._transform_rect(
                    self._RANDOM_ALT_RECTS[row_index],
                    window_size,
                )
                if alternative_rect.collidepoint(position):
                    return f"random_alternative:{race_index}"
            return None
        if self.selected_section != StartMenuSection.SEARCH:
            return None
        season = self._transform_rect(self._SEASON_RECT, window_size)
        if season.collidepoint(position):
            return "season_previous" if position[0] < season.centerx else "season_next"
        round_rect = self._transform_rect(self._ROUND_RECT, window_size)
        if round_rect.collidepoint(position):
            return (
                "round_previous" if position[0] < round_rect.centerx else "round_next"
            )
        search_button = self._transform_rect(
            self._SEARCH_BUTTON_RECT,
            window_size,
        )
        if search_button.collidepoint(position):
            return "search_submit"
        search_input = self._transform_rect(self._SEARCH_INPUT_RECT, window_size)
        if search_input.collidepoint(position):
            return "search_input"
        if self.races:
            results = self._transform_rect(self._RESULTS_RECT, window_size)
            scale = self._layout(window_size)[0]
            gap = round(16 * scale)
            card_width = (
                results.width - gap * (self.MAX_RESULTS - 1)
            ) // self.MAX_RESULTS
            card_height = results.height - round(24 * scale)
            page_start = (self.result_index // self.MAX_RESULTS) * self.MAX_RESULTS
            visible_count = min(
                len(self.races) - page_start,
                self.MAX_RESULTS,
            )
            for page_index in range(visible_count):
                race_index = page_start + page_index
                rect = pygame.Rect(
                    results.left + page_index * (card_width + gap),
                    results.top,
                    card_width,
                    card_height,
                )
                if rect.collidepoint(position):
                    return f"race:{race_index}"
        return None

    def _scaled_background(self, size: tuple[int, int]) -> pygame.Surface:
        if size == self._background.get_size():
            return self._background
        if size not in self._scaled_backgrounds:
            if len(self._scaled_backgrounds) >= 4:
                self._scaled_backgrounds.clear()
            self._scaled_backgrounds[size] = pygame.transform.smoothscale(
                self._background,
                size,
            )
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
            raise RuntimeError("Unable to scale the start menu background video")
        return self._scaled_video_frame

    def _icon(
        self,
        name: str,
        source: pygame.Surface,
        design_size: int,
        scale: float,
        colour: tuple[int, int, int],
    ) -> pygame.Surface:
        size = max(18, round(design_size * scale))
        key = (name, size, colour)
        if key not in self._icon_cache:
            icon = pygame.transform.smoothscale(source, (size, size)).convert_alpha()
            mask = pygame.mask.from_surface(icon)
            tinted = mask.to_surface(setcolor=(*colour, 255), unsetcolor=(0, 0, 0, 0))
            if len(self._icon_cache) >= 32:
                self._icon_cache.clear()
            self._icon_cache[key] = tinted
        return self._icon_cache[key]

    @staticmethod
    def _trim_transparent(source: pygame.Surface) -> pygame.Surface:
        bounds = pygame.mask.from_surface(source).get_bounding_rects()
        if not bounds:
            return source
        content_rect = bounds[0].unionall(bounds[1:])
        return source.subsurface(content_rect).copy()

    def _card_photo(
        self,
        race: RaceSummary,
        target_size: tuple[int, int],
    ) -> pygame.Surface | None:
        image_number = (race.round_number - 1) % self.CARD_PHOTO_COUNT + 1
        return self._scaled_asset(
            Path("Tracks") / "Cards - UI" / f"Track Image {image_number}.png",
            target_size,
            "cover",
        )

    def _country_flag(
        self,
        country: str,
        target_size: tuple[int, int],
    ) -> pygame.Surface | None:
        flag_path = CountryFlags.asset_for(country)
        if flag_path is None:
            return None
        return self._scaled_asset(flag_path, target_size, "contain")

    def _small_track_map(
        self,
        race: RaceSummary,
        target_size: tuple[int, int],
    ) -> pygame.Surface | None:
        slug = TrackLayouts.slug_for_location(race.location)
        if slug is not None:
            generation = TrackLayouts.layout_generation_for_race(
                slug,
                race.season,
                race.event_name,
            )
            if generation is not None:
                image = self._scaled_asset(
                    Path("Tracks") / "white" / f"{slug}-{generation}.svg",
                    target_size,
                    "contain",
                )
                if image is not None:
                    return image
        direct_candidates = (
            race.country.strip(),
            race.location.strip(),
            race.event_name.removesuffix(" Grand Prix").strip(),
        )
        for candidate in dict.fromkeys(direct_candidates):
            for extension in (".svg", ".png"):
                image = self._scaled_asset(
                    Path("Tracks") / "Cards - small" / f"{candidate}{extension}",
                    target_size,
                    "contain",
                )
                if image is not None:
                    return image
        return None

    def _scaled_asset(
        self,
        relative_path: Path,
        target_size: tuple[int, int],
        mode: str,
    ) -> pygame.Surface | None:
        asset_key = relative_path.as_posix()
        cache_key = (asset_key, target_size, mode)
        if cache_key in self._scaled_assets:
            return self._scaled_assets[cache_key]

        source = self._asset_source(relative_path)
        if source is None:
            return None
        if mode == "cover":
            scaled = self._cover_image(source, target_size)
        elif mode == "contain":
            scaled = self._contain_image(source, target_size)
        else:
            raise ValueError(f"Unsupported asset scaling mode: {mode}")

        if len(self._scaled_assets) >= 64:
            self._scaled_assets.clear()
        self._scaled_assets[cache_key] = scaled
        return scaled

    def _asset_source(self, relative_path: Path) -> pygame.Surface | None:
        asset_key = relative_path.as_posix()
        if asset_key in self._asset_sources:
            return self._asset_sources[asset_key]
        try:
            path = resolve_asset(relative_path)
            track_folders = {"Cards - small", "white"}
            is_track_map = (
                len(relative_path.parts) >= 3
                and relative_path.parts[1] in track_folders
            )
            if path.suffix.lower() == ".svg":
                is_country_flag = (
                    path.parent.name.casefold() == "countries"
                    and path.parent.parent.name.casefold() == "flags"
                )
                source = (
                    load_compatible_svg(path)
                    if is_country_flag
                    else pygame.image.load(str(path)).convert_alpha()
                )
                if is_track_map:
                    source = self._prepare_track_surface(source)
            else:
                with Image.open(path) as image:
                    rgba = image.convert("RGBA")
                    if is_track_map or relative_path.name in {
                        "checkered flag.png",
                        "chequered flag.png",
                    }:
                        rgba = self._prepare_track_map(rgba)
                    source = pygame.image.frombytes(
                        rgba.tobytes(),
                        rgba.size,
                        "RGBA",
                    ).convert_alpha()
        except (FileNotFoundError, OSError, pygame.error):
            source = None
        self._asset_sources[asset_key] = source
        return source

    @staticmethod
    def _prepare_track_map(image: Image.Image) -> Image.Image:
        luminance = image.convert("L")
        alpha = luminance.point(lambda value: 0 if value < 18 else 255)
        prepared = Image.new("RGBA", image.size, (255, 255, 255, 0))
        prepared.putalpha(alpha)
        bounds = alpha.getbbox()
        return prepared.crop(bounds) if bounds is not None else prepared

    @staticmethod
    def _prepare_track_surface(source: pygame.Surface) -> pygame.Surface:
        mask = pygame.mask.from_surface(source)
        regions = mask.get_bounding_rects()
        if not regions:
            return source
        thick_mask = mask.copy()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            thick_mask.draw(mask, (dx, dy))
        thick_regions = thick_mask.get_bounding_rects()
        if not thick_regions:
            return source
        bounds = thick_regions[0].unionall(thick_regions[1:])
        white = thick_mask.to_surface(
            setcolor=(255, 255, 255, 255),
            unsetcolor=(0, 0, 0, 0),
        ).convert_alpha()
        return white.subsurface(bounds).copy()

    @classmethod
    def _circuit_name(cls, race: RaceSummary) -> str:
        location = race.location.strip().lower()
        return cls._CIRCUIT_NAMES.get(location, f"{race.location} Circuit")

    @staticmethod
    def _cover_image(
        source: pygame.Surface,
        target_size: tuple[int, int],
    ) -> pygame.Surface:
        target_width, target_height = target_size
        scale = max(
            target_width / source.get_width(),
            target_height / source.get_height(),
        )
        scaled_size = (
            max(1, round(source.get_width() * scale)),
            max(1, round(source.get_height() * scale)),
        )
        scaled = pygame.transform.smoothscale(source, scaled_size)
        crop = pygame.Rect(0, 0, target_width, target_height)
        crop.center = scaled.get_rect().center
        return scaled.subsurface(crop).copy()

    @staticmethod
    def _contain_image(
        source: pygame.Surface,
        target_size: tuple[int, int],
    ) -> pygame.Surface:
        target_width, target_height = target_size
        scale = min(
            target_width / source.get_width(),
            target_height / source.get_height(),
        )
        scaled_size = (
            max(1, round(source.get_width() * scale)),
            max(1, round(source.get_height() * scale)),
        )
        scaled = pygame.transform.smoothscale(source, scaled_size)
        result = pygame.Surface(target_size, pygame.SRCALPHA)
        result.blit(scaled, scaled.get_rect(center=result.get_rect().center))
        return result

    @staticmethod
    def _rounded_surface(source: pygame.Surface, radius: int) -> pygame.Surface:
        rounded = pygame.Surface(source.get_size(), pygame.SRCALPHA)
        rounded.blit(source, (0, 0))
        mask = pygame.Surface(source.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(
            mask,
            (255, 255, 255, 255),
            mask.get_rect(),
            border_radius=radius,
        )
        rounded.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return rounded

    def _font(self, size: int) -> pygame.font.Font:
        if size not in self._font_cache:
            if len(self._font_cache) >= 16:
                self._font_cache.clear()
            self._font_cache[size] = pygame.font.Font(str(self.font_path), size)
        return self._font_cache[size]

    def _text(
        self,
        surface: pygame.Surface,
        text: str,
        position: tuple[int, int],
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
        offset_x: int = 0,
        offset_y: int = 0,
        *,
        scaled_position: bool = False,
    ) -> None:
        font = self._font(max(9, round(design_size * scale)))
        if scaled_position:
            target = position
        else:
            target = (
                round(offset_x + position[0] * scale),
                round(offset_y + position[1] * scale),
            )
        surface.blit(font.render(text, True, colour), target)

    def _draw_fitted_text(
        self,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
    ) -> None:
        font_size = max(9, round(design_size * scale))
        minimum_size = max(9, round((design_size - 4) * scale))
        font = self._font(font_size)
        while font_size > minimum_size and font.size(text)[0] > rect.width:
            font_size -= 1
            font = self._font(font_size)
        fitted = text
        while fitted and font.size(fitted)[0] > rect.width:
            fitted = fitted[:-1]
        if fitted != text and len(fitted) > 3:
            fitted = fitted[:-3] + "..."
        rendered = font.render(fitted, True, colour)
        surface.blit(rendered, rendered.get_rect(midleft=(rect.left, rect.centery)))

    def _draw_centred_text(
        self,
        surface: pygame.Surface,
        text: str,
        rect: pygame.Rect,
        design_size: int,
        colour: tuple[int, int, int],
        scale: float,
    ) -> None:
        font = self._font(max(9, round(design_size * scale)))
        rendered = font.render(text, True, colour)
        surface.blit(rendered, rendered.get_rect(center=rect.center))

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

    @staticmethod
    def _draw_spinner(
        surface: pygame.Surface,
        centre: tuple[int, int],
        scale: float,
    ) -> None:
        radius = max(12, round(22 * scale))
        width = max(2, round(3 * scale))
        rect = pygame.Rect(0, 0, radius * 2, radius * 2)
        rect.center = centre
        angle = (pygame.time.get_ticks() % 1000) / 1000 * 360
        pygame.draw.arc(
            surface,
            (255, 35, 35),
            rect,
            radians(angle),
            radians(angle + 250),
            width,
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
        viewport = (
            max(1, round(cls.DESIGN_SIZE[0] * scale)),
            max(1, round(cls.DESIGN_SIZE[1] * scale)),
        )
        return (
            scale,
            (width - viewport[0]) // 2,
            (height - viewport[1]) // 2,
            viewport,
        )

    def _transform_rect(
        self,
        rect: pygame.Rect,
        window_size: tuple[int, int],
    ) -> pygame.Rect:
        scale, offset_x, offset_y, _ = self._layout(window_size)
        return self._scale_rect(rect, scale, offset_x, offset_y)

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
    def _maximum_season() -> int:
        return datetime.now(UTC).year
