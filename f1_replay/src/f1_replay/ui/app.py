"""Pygame application shell for production UI screens."""

from enum import Enum
from dataclasses import replace

import pygame

from f1_replay.importers.replay_session_loader import FastF1ReplaySessionLoader
from f1_replay.importers.database_first_replay_loader import DatabaseFirstReplayLoader
from f1_replay.database import DatabaseConfig
from f1_replay.database.history import HistoryWriter
from f1_replay.models.replay_loading import ReplayLoadOutcome, ReplayRequest
from f1_replay.importers.request_replay_loader import OnlineRequestReplayLoader
from f1_replay.models.replay_session import (
    ReplayScope,
    WeekendReplayAvailability,
    WeekendReplayPlan,
)
from f1_replay.replay.driver_focus_controller import DriverFocusController
from f1_replay.replay.driver_view_adapter import build_driver_view_frame
from f1_replay.replay.load_controller import ReplayLoadController
from f1_replay.replay.completion import (
    build_replay_result,
    build_replay_transition,
)
from f1_replay.replay.session_planner import FastF1ReplaySessionPlanner
from f1_replay.ui.app_settings import AppSettings
from f1_replay.ui.replay_driver_transition import (
    ReplayDriverTransition,
    ReplayDriverTransitionDirection,
)
from f1_replay.ui.replay_pause_context import build_replay_pause_context
from f1_replay.ui.screens.driver_view import (
    DriverViewAction,
    DriverViewScreen,
    DriverViewSeekRequest,
    DriverViewSelectRequest,
    DriverViewSpeedRequest,
)
from f1_replay.ui.screens.main_menu import MainMenuAction, MainMenuScreen
from f1_replay.ui.screens.race_details import (
    RaceDetailsAction,
    RaceDetailsScreen,
)
from f1_replay.ui.screens.race_replay import RaceReplayAction, RaceReplayScreen
from f1_replay.ui.screens.replay_loading import (
    ReplayLoadingAction,
    ReplayLoadingScreen,
)
from f1_replay.ui.screens.replay_pause import (
    ReplayPauseAction,
    ReplayPauseOrigin,
    ReplayPauseScreen,
)
from f1_replay.ui.screens.replay_results import ReplayResultsScreen, ResultAction
from f1_replay.ui.screens.replay_transition import (
    ReplayTransitionAction,
    ReplayTransitionScreen,
)
from f1_replay.ui.screens.settings import SettingsAction, SettingsScreen
from f1_replay.ui.screens.start_menu import StartMenuAction, StartMenuScreen
from f1_replay.ui.screens.start_race_popup import (
    StartRacePopup,
    StartRacePopupAction,
)
from f1_replay.ui.window_config import WindowConfig
from f1_replay.ui.components.driver_view.car_renderer import close_car_renderer


# 
# - __main__.py ("from f1_replay.ui.app import run")


class ActiveScreen(str, Enum):
    MAIN_MENU = "main_menu"
    SETTINGS = "settings"
    START_MENU = "start_menu"
    RACE_DETAILS = "race_details"
    REPLAY_LOADING = "replay_loading"
    RACE_REPLAY = "race_replay"
    DRIVER_VIEW = "driver_view"
    REPLAY_PAUSE = "replay_pause"
    REPLAY_TRANSITION = "replay_transition"
    REPLAY_RESULTS = "replay_results"


def run() -> None:
    """Run the application at a resizable 16:9 desktop resolution."""
    WindowConfig.apply_process_identity()
    pygame.init()
    try:
        app_settings = AppSettings.load()
        window = _create_window(app_settings)
        WindowConfig.apply()
        clock = pygame.time.Clock()
        menu = MainMenuScreen(enable_video=app_settings.video_background)
        settings = SettingsScreen(
            app_settings=app_settings,
            enable_video=app_settings.video_background,
        )
        start_menu: StartMenuScreen | None = None
        race_details: RaceDetailsScreen | None = None
        start_race_popup: StartRacePopup | None = None
        replay_loading: ReplayLoadingScreen | None = None
        race_replay: RaceReplayScreen | None = None
        driver_view: DriverViewScreen | None = None
        replay_pause: ReplayPauseScreen | None = None
        replay_transition: ReplayTransitionScreen | None = None
        replay_results: ReplayResultsScreen | None = None
        pause_resume_playing = False
        driver_focus: DriverFocusController | None = None
        replay_driver_transition: ReplayDriverTransition | None = None
        driver_view_resume_after_scrub: bool | None = None
        selected_replay_plan: WeekendReplayPlan | None = None
        replay_planner = FastF1ReplaySessionPlanner()
        active_screen = ActiveScreen.MAIN_MENU
        status_message: str | None = None
        running = True
        history_writer = HistoryWriter()

        while running:
            elapsed_seconds = clock.tick(60) / 1000.0
            history_writer.update(race_replay.controller if race_replay else None,app_settings.project_folder)
            if (
                replay_driver_transition is not None
                and race_replay is not None
                and driver_view is not None
            ):
                race_replay.controller.update(elapsed_seconds)
                driver_view.set_frame(
                    build_driver_view_frame(race_replay.controller, driver_focus)
                )
                replay_driver_transition.update(elapsed_seconds)
                if replay_driver_transition.complete:
                    if (
                        replay_driver_transition.direction
                        is ReplayDriverTransitionDirection.OPEN
                    ):
                        active_screen = ActiveScreen.DRIVER_VIEW
                    else:
                        active_screen = ActiveScreen.RACE_REPLAY
                    replay_driver_transition = None
            elif active_screen == ActiveScreen.MAIN_MENU:
                menu.update(elapsed_seconds)
            elif active_screen == ActiveScreen.SETTINGS:
                settings.update(elapsed_seconds)
            elif active_screen == ActiveScreen.START_MENU and start_menu is not None:
                start_menu.update(elapsed_seconds)
            elif (
                active_screen == ActiveScreen.RACE_DETAILS and race_details is not None
            ):
                race_details.update(elapsed_seconds)
                if start_race_popup is not None:
                    start_race_popup.update(elapsed_seconds)
            elif (
                active_screen == ActiveScreen.REPLAY_LOADING
                and replay_loading is not None
            ):
                snapshot = replay_loading.update(elapsed_seconds)
                if (
                    snapshot.outcome is ReplayLoadOutcome.READY
                    and snapshot.loaded_replay is not None
                    and replay_loading.ready_for_transition
                ):
                    loaded_replay = snapshot.loaded_replay
                    replay_loading.close()
                    replay_loading = None
                    race_replay = RaceReplayScreen(loaded_replay)
                    driver_focus = DriverFocusController()
                    driver_view = DriverViewScreen(
                        build_driver_view_frame(
                            race_replay.controller,
                            driver_focus,
                        ),
                        fonts=race_replay.fonts,
                        replay_controls=race_replay.replay_controls,
                        driver_header=race_replay.selected_driver_summary,
                    )
                    driver_view.prepare(
                        window.get_size(),
                        header_rect=driver_view.detail_header_rect(
                            race_replay.driver_summary_rect(window.get_size())
                        ),
                    )
                    race_replay.controller.play()
                    active_screen = ActiveScreen.RACE_REPLAY
            elif active_screen == ActiveScreen.RACE_REPLAY and race_replay is not None:
                race_replay.update(elapsed_seconds)
                if race_replay.controller.pending_session_transition:
                    replay_transition = ReplayTransitionScreen(
                        build_replay_transition(
                            race_replay.controller.replay,
                            race_replay.controller.session_index,
                        ),
                        fonts=race_replay.fonts,
                    )
                    active_screen = ActiveScreen.REPLAY_TRANSITION
                elif race_replay.controller.replay_complete:
                    replay_results = ReplayResultsScreen(
                        build_replay_result(
                            race_replay.controller.replay,
                            race_replay.controller.session_index,
                        ),
                        fonts=race_replay.fonts,
                    )
                    active_screen = ActiveScreen.REPLAY_RESULTS
            elif (
                active_screen == ActiveScreen.REPLAY_PAUSE and replay_pause is not None
            ):
                replay_pause.update(elapsed_seconds)
            elif (
                active_screen == ActiveScreen.DRIVER_VIEW
                and race_replay is not None
                and driver_view is not None
            ):
                race_replay.controller.update(elapsed_seconds)
                driver_view.set_frame(
                    build_driver_view_frame(race_replay.controller, driver_focus)
                )
                if race_replay.controller.pending_session_transition:
                    replay_transition = ReplayTransitionScreen(
                        build_replay_transition(
                            race_replay.controller.replay,
                            race_replay.controller.session_index,
                        ),
                        fonts=race_replay.fonts,
                    )
                    active_screen = ActiveScreen.REPLAY_TRANSITION
                elif race_replay.controller.replay_complete:
                    replay_results = ReplayResultsScreen(
                        build_replay_result(
                            race_replay.controller.replay,
                            race_replay.controller.session_index,
                        ),
                        fonts=race_replay.fonts,
                    )
                    active_screen = ActiveScreen.REPLAY_RESULTS
            elif (
                active_screen == ActiveScreen.REPLAY_TRANSITION
                and replay_transition is not None
            ):
                replay_transition.update(elapsed_seconds)
            elif (
                active_screen == ActiveScreen.REPLAY_RESULTS
                and replay_results is not None
            ):
                replay_results.update(elapsed_seconds)
            history_writer.update(race_replay.controller if race_replay else None,app_settings.project_folder)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    continue
                if replay_driver_transition is not None:
                    continue

                if active_screen == ActiveScreen.MAIN_MENU:
                    action = menu.handle_event(event, window.get_size())
                    if action == MainMenuAction.EXIT:
                        running = False
                    elif action == MainMenuAction.START:
                        if start_menu is not None:
                            start_menu.close()
                        start_menu = StartMenuScreen(
                            app_settings=app_settings,
                        )
                        active_screen = ActiveScreen.START_MENU
                        status_message = None
                    elif action == MainMenuAction.SETTINGS:
                        active_screen = ActiveScreen.SETTINGS
                        status_message = None
                elif active_screen == ActiveScreen.SETTINGS:
                    action = settings.handle_event(event, window.get_size())
                    if action == SettingsAction.BACK:
                        active_screen = ActiveScreen.MAIN_MENU
                    elif action == SettingsAction.REBUILD_SAVED:
                        selected_replay_plan = settings.database_panel.rebuild_plan
                        settings.database_panel.rebuild_plan = None
                        race_replay = None
                        driver_view = None
                        if replay_loading is not None:
                            replay_loading.close()
                        replay_loading = ReplayLoadingScreen(ReplayRequest.from_plan(selected_replay_plan),
                            ReplayLoadController(_build_replay_loader(app_settings),isolate_loader=True),
                            app_settings=app_settings)
                        active_screen = ActiveScreen.REPLAY_LOADING
                    elif action == SettingsAction.PREFERENCES_CHANGED:
                        app_settings = settings.app_settings
                        menu.close()
                        settings.close()
                        window = _create_window(app_settings)
                        WindowConfig.apply()
                        menu = MainMenuScreen(
                            enable_video=app_settings.video_background
                        )
                        settings = SettingsScreen(
                            app_settings=app_settings,
                            enable_video=app_settings.video_background,
                        )
                        active_screen = ActiveScreen.SETTINGS
                elif (
                    active_screen == ActiveScreen.START_MENU and start_menu is not None
                ):
                    action = start_menu.handle_event(event, window.get_size())
                    if action == StartMenuAction.BACK:
                        active_screen = ActiveScreen.MAIN_MENU
                    elif action == StartMenuAction.PLAY_SAVED:
                        selected_replay_plan = start_menu.selected_saved_plan
                        race_replay = None
                        driver_view = None
                        if replay_loading is not None:
                            replay_loading.close()
                        replay_loading = ReplayLoadingScreen(ReplayRequest.from_plan(selected_replay_plan),
                            ReplayLoadController(_build_replay_loader(app_settings),isolate_loader=True),
                            app_settings=app_settings)
                        active_screen = ActiveScreen.REPLAY_LOADING
                    elif action == StartMenuAction.RACE_SELECTED:
                        selected_race = start_menu.selected_race
                        if selected_race is not None:
                            if race_details is not None:
                                race_details.close()
                            race_details = RaceDetailsScreen(
                                selected_race,
                                app_settings=app_settings,
                            )
                            active_screen = ActiveScreen.RACE_DETAILS
                elif (
                    active_screen == ActiveScreen.RACE_DETAILS
                    and race_details is not None
                ):
                    if start_race_popup is not None:
                        popup_result = start_race_popup.handle_event(
                            event,
                            window.get_size(),
                        )
                        if popup_result is None:
                            continue
                        if popup_result.action == StartRacePopupAction.CANCEL:
                            start_race_popup = None
                            continue
                        if popup_result.scope is None:
                            race_details.status_message = (
                                "A replay type must be selected."
                            )
                            continue
                        try:
                            selected_replay_plan = _plan_from_availability(
                                start_race_popup.availability,
                                popup_result.scope,
                            )
                        except ValueError as error:
                            race_details.status_message = str(error)
                            continue
                        selected_replay_plan = replace(
                            selected_replay_plan, save_requested=popup_result.save_requested
                        )
                        start_race_popup = None
                        race_replay = None
                        driver_view = None
                        replay_pause = None
                        replay_transition = None
                        replay_results = None
                        driver_focus = None
                        replay_driver_transition = None
                        driver_view_resume_after_scrub = None
                        pause_resume_playing = False
                        if replay_loading is not None:
                            replay_loading.close()
                        replay_loading = ReplayLoadingScreen(
                            ReplayRequest.from_plan(selected_replay_plan),
                            ReplayLoadController(
                                _build_replay_loader(app_settings),
                                isolate_loader=True,
                            ),
                            app_settings=app_settings,
                        )
                        active_screen = ActiveScreen.REPLAY_LOADING
                        continue

                    action = race_details.handle_event(event, window.get_size())
                    if action == RaceDetailsAction.BACK:
                        race_details.close()
                        race_details = None
                        selected_replay_plan = None
                        active_screen = ActiveScreen.START_MENU
                    elif action == RaceDetailsAction.START_RACE:
                        availability = replay_planner.availability_for(
                            race_details.race
                        )
                        start_race_popup = StartRacePopup(
                            availability,
                            font_path=race_details.font_path,
                        )
                elif (
                    active_screen == ActiveScreen.REPLAY_LOADING
                    and replay_loading is not None
                ):
                    action = replay_loading.handle_event(event, window.get_size())
                    if action in (
                        ReplayLoadingAction.CANCEL,
                        ReplayLoadingAction.BACK,
                    ):
                        replay_loading.close()
                        replay_loading = None
                        active_screen = ActiveScreen.RACE_DETAILS
                    elif action is ReplayLoadingAction.RETRY:
                        replay_loading.retry()
                elif (
                    active_screen == ActiveScreen.REPLAY_TRANSITION
                    and replay_transition is not None
                    and race_replay is not None
                ):
                    action = replay_transition.handle_event(event, window.get_size())
                    if action is ReplayTransitionAction.CONTINUE:
                        race_replay.controller.advance_session()
                        race_replay.controller.play()
                        race_replay.update(0.0)
                        driver_focus = DriverFocusController()
                        driver_view = DriverViewScreen(
                            build_driver_view_frame(
                                race_replay.controller, driver_focus
                            ),
                            fonts=race_replay.fonts,
                            replay_controls=race_replay.replay_controls,
                            driver_header=race_replay.selected_driver_summary,
                        )
                        replay_transition = None
                        active_screen = ActiveScreen.RACE_REPLAY
                    elif action is ReplayTransitionAction.RESTART:
                        race_replay.controller.reset()
                        race_replay.controller.play()
                        race_replay.update(0.0)
                        replay_transition = None
                        active_screen = ActiveScreen.RACE_REPLAY
                    elif action is ReplayTransitionAction.MAIN_MENU:
                        replay_transition = None
                        race_replay = None
                        driver_view = None
                        driver_focus = None
                        active_screen = ActiveScreen.MAIN_MENU
                elif (
                    active_screen == ActiveScreen.REPLAY_RESULTS
                    and replay_results is not None
                    and race_replay is not None
                ):
                    action = replay_results.handle_event(event, window.get_size())
                    if action is ResultAction.WATCH_AGAIN:
                        race_replay.controller.reset()
                        race_replay.controller.play()
                        race_replay.update(0.0)
                        driver_focus = DriverFocusController()
                        driver_view = DriverViewScreen(
                            build_driver_view_frame(
                                race_replay.controller, driver_focus
                            ),
                            fonts=race_replay.fonts,
                            replay_controls=race_replay.replay_controls,
                            driver_header=race_replay.selected_driver_summary,
                        )
                        replay_results = None
                        active_screen = ActiveScreen.RACE_REPLAY
                    elif action is ResultAction.MAIN_MENU:
                        replay_results = None
                        race_replay = None
                        driver_view = None
                        driver_focus = None
                        active_screen = ActiveScreen.MAIN_MENU
                elif (
                    active_screen == ActiveScreen.REPLAY_PAUSE
                    and replay_pause is not None
                    and race_replay is not None
                ):
                    pause_result = replay_pause.handle_event(event, window.get_size())
                    if pause_result is None:
                        continue
                    origin = pause_result.origin
                    if pause_result.action is ReplayPauseAction.EXIT_MAIN_MENU:
                        race_replay.controller.pause()
                        replay_pause = None
                        race_replay = None
                        driver_view = None
                        driver_focus = None
                        active_screen = ActiveScreen.MAIN_MENU
                        continue
                    if pause_result.action is ReplayPauseAction.RESTART:
                        race_replay.controller.reset()
                        race_replay.controller.play()
                    elif (
                        pause_resume_playing
                        and race_replay.controller.state.current_timestamp
                        < race_replay.controller.session.duration_seconds
                    ):
                        race_replay.controller.play()
                    race_replay.update(0.0)
                    if driver_view is not None:
                        driver_view.set_frame(
                            build_driver_view_frame(
                                race_replay.controller,
                                driver_focus,
                            )
                        )
                    replay_pause = None
                    active_screen = (
                        ActiveScreen.DRIVER_VIEW
                        if origin is ReplayPauseOrigin.DRIVER
                        else ActiveScreen.RACE_REPLAY
                    )
                elif (
                    active_screen == ActiveScreen.RACE_REPLAY
                    and race_replay is not None
                ):
                    action = race_replay.handle_event(event, window.get_size())
                    if action is RaceReplayAction.BACK:
                        race_replay = None
                        driver_view = None
                        driver_focus = None
                        active_screen = ActiveScreen.RACE_DETAILS
                    elif action is RaceReplayAction.PAUSE:
                        race_replay.controller.pause()
                        race_replay.update(0.0)
                    elif action is RaceReplayAction.OPEN_PAUSE_MENU:
                        pause_resume_playing = race_replay.controller.state.is_playing
                        race_replay.controller.pause()
                        race_replay.update(0.0)
                        replay_pause = ReplayPauseScreen(
                            build_replay_pause_context(
                                race_replay.frame,
                                ReplayPauseOrigin.TRACK,
                                season=race_replay.controller.replay.plan.season,
                            )
                        )
                        active_screen = ActiveScreen.REPLAY_PAUSE
                    elif action is RaceReplayAction.OPEN_DRIVER_VIEW:
                        race_replay.controller.lock_driver_selection(
                            race_replay.frame.selected_driver.driver_code
                        )
                        if driver_view is None or driver_focus is None:
                            driver_focus = DriverFocusController()
                            driver_view = DriverViewScreen(
                                build_driver_view_frame(
                                    race_replay.controller,
                                    driver_focus,
                                ),
                                fonts=race_replay.fonts,
                                replay_controls=race_replay.replay_controls,
                                driver_header=race_replay.selected_driver_summary,
                            )
                        else:
                            driver_view.set_frame(
                                build_driver_view_frame(
                                    race_replay.controller,
                                    driver_focus,
                                )
                            )
                        replay_driver_transition = ReplayDriverTransition(
                            ReplayDriverTransitionDirection.OPEN
                        )
                elif (
                    active_screen == ActiveScreen.DRIVER_VIEW
                    and race_replay is not None
                    and driver_view is not None
                ):
                    action = driver_view.handle_event(
                        event,
                        window.get_size(),
                        header_rect=driver_view.detail_header_rect(
                            race_replay.driver_summary_rect(window.get_size())
                        ),
                    )
                    if event.type == pygame.WINDOWFOCUSLOST:
                        if driver_view_resume_after_scrub:
                            race_replay.controller.play()
                        driver_view_resume_after_scrub = None
                    if action is DriverViewAction.BACK:
                        replay_driver_transition = ReplayDriverTransition(
                            ReplayDriverTransitionDirection.CLOSE
                        )
                    elif action is DriverViewAction.PAUSE:
                        race_replay.controller.pause()
                    elif action is DriverViewAction.OPEN_PAUSE_MENU:
                        pause_resume_playing = race_replay.controller.state.is_playing
                        race_replay.controller.pause()
                        race_replay.update(0.0)
                        driver_view.set_frame(
                            build_driver_view_frame(
                                race_replay.controller,
                                driver_focus,
                            )
                        )
                        replay_pause = ReplayPauseScreen(
                            build_replay_pause_context(
                                race_replay.frame,
                                ReplayPauseOrigin.DRIVER,
                                driver_frame=driver_view.frame,
                                season=race_replay.controller.replay.plan.season,
                            )
                        )
                        active_screen = ActiveScreen.REPLAY_PAUSE
                    elif action is DriverViewAction.TOGGLE_PLAYBACK:
                        race_replay.controller.toggle_playback()
                    elif action is DriverViewAction.RESET:
                        race_replay.controller.reset()
                    elif action is DriverViewAction.STEP_BACK:
                        race_replay.controller.seek_relative(-5.0)
                    elif action is DriverViewAction.STEP_FORWARD:
                        race_replay.controller.seek_relative(5.0)
                    elif isinstance(action, DriverViewSeekRequest):
                        if (
                            not action.finished
                            and driver_view_resume_after_scrub is None
                        ):
                            driver_view_resume_after_scrub = (
                                race_replay.controller.state.is_playing
                            )
                            race_replay.controller.pause()
                        race_replay.controller.seek_relative(
                            action.timestamp
                            - race_replay.controller.state.current_timestamp
                        )
                        if (
                            action.finished
                            and driver_view_resume_after_scrub is not None
                        ):
                            if (
                                driver_view_resume_after_scrub
                                and action.timestamp
                                < race_replay.controller.session.duration_seconds
                            ):
                                race_replay.controller.play()
                            driver_view_resume_after_scrub = None
                    elif isinstance(action, DriverViewSpeedRequest):
                        race_replay.controller.set_speed(action.speed)
                    elif isinstance(action, DriverViewSelectRequest):
                        race_replay.controller.lock_driver_selection(action.driver_code)
                    if driver_view is not None:
                        driver_view.set_frame(
                            build_driver_view_frame(
                                race_replay.controller,
                                driver_focus,
                            )
                        )

            if (
                replay_driver_transition is not None
                and race_replay is not None
                and driver_view is not None
            ):
                replay_driver_transition.render(window, race_replay, driver_view)
            elif active_screen == ActiveScreen.MAIN_MENU:
                menu.render(window, status_message)
            elif active_screen == ActiveScreen.SETTINGS:
                settings.render(window)
            elif active_screen == ActiveScreen.START_MENU and start_menu is not None:
                start_menu.render(window)
            elif (
                active_screen == ActiveScreen.RACE_DETAILS and race_details is not None
            ):
                race_details.render(window)
                if start_race_popup is not None:
                    start_race_popup.render(window)
            elif (
                active_screen == ActiveScreen.REPLAY_LOADING
                and replay_loading is not None
            ):
                replay_loading.render(window)
            elif active_screen == ActiveScreen.RACE_REPLAY and race_replay is not None:
                race_replay.render(window)
            elif active_screen == ActiveScreen.DRIVER_VIEW and driver_view is not None:
                header_rect = (
                    driver_view.detail_header_rect(
                        race_replay.driver_summary_rect(window.get_size())
                    )
                    if race_replay is not None
                    else None
                )
                driver_view.render(window, header_rect=header_rect)
            elif (
                active_screen == ActiveScreen.REPLAY_PAUSE and replay_pause is not None
            ):
                replay_pause.render(window)
            elif (
                active_screen == ActiveScreen.REPLAY_TRANSITION
                and replay_transition is not None
            ):
                replay_transition.render(window)
            elif (
                active_screen == ActiveScreen.REPLAY_RESULTS
                and replay_results is not None
            ):
                replay_results.render(window)
            pygame.display.flip()
    finally:
        if "history_writer" in locals():
            history_writer.update(race_replay.controller if race_replay else None,app_settings.project_folder,force=True)
            history_writer.close()
        if "menu" in locals():
            menu.close()
        if "settings" in locals():
            settings.close()
        if "start_menu" in locals() and start_menu is not None:
            start_menu.close()
        if "race_details" in locals() and race_details is not None:
            race_details.close()
        if "replay_loading" in locals() and replay_loading is not None:
            replay_loading.close()
        close_car_renderer()
        pygame.quit()


def _create_window(app_settings: AppSettings) -> pygame.Surface:
    if app_settings.fullscreen:
        return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
    return pygame.display.set_mode(WindowConfig.DEFAULT_WINDOW_SIZE, pygame.RESIZABLE)


def _build_replay_loader(app_settings: AppSettings):
    """Build the FastF1 loader, adding PostgreSQL when it is configured."""
    cache_directory = None
    if app_settings.project_folder is not None:
        cache_directory = app_settings.project_folder / "database" / "cache" / "fastf1"
    fallback = FastF1ReplaySessionLoader(cache_directory=cache_directory)
    if app_settings.project_folder is None:
        return OnlineRequestReplayLoader(fallback)
    config_path = app_settings.project_folder / "database" / "connection.json"
    if not config_path.exists():
        return OnlineRequestReplayLoader(fallback)
    try:
        return DatabaseFirstReplayLoader(DatabaseConfig.from_file(config_path), fallback)
    except Exception:
        return OnlineRequestReplayLoader(fallback)


def _plan_from_availability(
    availability: WeekendReplayAvailability | None,
    scope: ReplayScope,
) -> WeekendReplayPlan:
    """Create the immutable launch hand-off without reloading the schedule."""
    if availability is None:
        raise ValueError("Replay session information is unavailable.")
    option = availability.option_for(scope)
    if not option.is_available:
        raise ValueError(
            option.unavailable_reason or "The selected replay type is unavailable."
        )
    return WeekendReplayPlan(
        season=availability.season,
        round_number=availability.round_number,
        event_name=availability.event_name,
        scope=scope,
        sessions=option.sessions,
    )


def _replay_ready_message(plan: WeekendReplayPlan) -> str:
    session_names = " + ".join(session.display_name for session in plan.sessions)
    return (
        f"{session_names} replay selected. "
        "The replay data hand-off is ready for the main replay screen."
    )
