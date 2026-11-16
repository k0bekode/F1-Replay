from __future__ import annotations

from dataclasses import replace

import pygame

from f1_replay.models.driver_view import (
    DriverContextKind,
    DriverContextState,
    DriverIdentity,
    DriverViewFrame,
    PitTimingClass,
    QualifyingState,
    RivalSide,
    RivalState,
    SessionState,
)
from f1_replay.ui.components.driver_view.primitives import GREEN, MUTED, RED, WHITE
from f1_replay.ui.components.driver_view.rival_panel import RivalPanel
from f1_replay.ui.components.shared_replay_controls import ReplayControlAction
from f1_replay.ui.screens.driver_view import (
    DriverViewAction,
    DriverViewScreen,
    DriverViewSeekRequest,
    DriverViewSelectRequest,
    DriverViewSpeedRequest,
)


def _frame() -> DriverViewFrame:
    return DriverViewFrame(
        identity=DriverIdentity(
            code="VER", name="Max Verstappen", team="Red Bull Racing", position=1
        )
    )


def test_component_geometry_matches_reference_canvas() -> None:
    assert DriverViewScreen.component_rects((1672, 941)) == {
        "telemetry": pygame.Rect(13, 15, 274, 772),
        "header": pygame.Rect(309, 15, 969, 98),
        "car": pygame.Rect(310, 129, 968, 325),
        "tyre": pygame.Rect(310, 465, 285, 121),
        "speed": pygame.Rect(613, 465, 379, 121),
        "lap": pygame.Rect(1010, 465, 268, 121),
        "graph": pygame.Rect(310, 600, 968, 194),
        "session": pygame.Rect(1295, 15, 357, 773),
        "footer": pygame.Rect(0, 795, 1672, 146),
    }


def test_missing_data_renders_without_inventing_values() -> None:
    pygame.init()
    try:
        surface = pygame.Surface((1672, 941))
        DriverViewScreen(_frame()).render(surface)
        assert surface.get_at((2, 2))[:3] == (1, 5, 9)
    finally:
        pygame.quit()


def test_driver_view_uses_sectors_only_for_qualifying(monkeypatch) -> None:
    pygame.init()
    try:
        surface = pygame.Surface((1672, 941))
        calls = []
        race = replace(_frame(), session=SessionState(session_type="Race"))
        screen = DriverViewScreen(race)
        monkeypatch.setattr(
            screen.sector_times_card,
            "draw",
            lambda *_args: calls.append("sectors"),
        )
        monkeypatch.setattr(
            screen.last_lap_card,
            "draw",
            lambda *_args: calls.append("last_lap"),
        )

        screen.render(surface)
        screen.set_frame(
            replace(_frame(), session=SessionState(session_type="Qualifying"))
        )
        screen.render(surface)

        assert calls == ["last_lap", "sectors"]
    finally:
        pygame.quit()


def test_keyboard_actions_are_exposed_to_app_controller() -> None:
    pygame.init()
    try:
        screen = DriverViewScreen(_frame())
        assert (
            screen.handle_event(
                pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), (1672, 941)
            )
            is DriverViewAction.PAUSE
        )
        assert (
            screen.handle_event(
                pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p), (1672, 941)
            )
            is DriverViewAction.OPEN_PAUSE_MENU
        )
        assert (
            screen.handle_event(
                pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE), (1672, 941)
            )
            is DriverViewAction.TOGGLE_PLAYBACK
        )
        assert (
            screen.handle_event(
                pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE), (1672, 941)
            )
            is DriverViewAction.BACK
        )
        assert (
            screen.handle_event(
                pygame.event.Event(pygame.KEYDOWN, key=pygame.K_d), (1672, 941)
            )
            is DriverViewAction.BACK
        )
    finally:
        pygame.quit()


def test_footer_controls_are_mouse_accessible() -> None:
    paused = DriverViewScreen(_frame())
    playing = DriverViewScreen(
        DriverViewFrame(
            identity=_frame().identity,
            playing=True,
        )
    )

    assert (
        paused.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=paused.footer.controls.action_rects(
                    paused.footer.controls_rect(paused.FOOTER_RECT, 1.0),
                    paused.footer.controls_frame(paused.frame),
                )[ReplayControlAction.PLAY].center,
                button=1,
            ),
            (1672, 941),
        )
        is DriverViewAction.TOGGLE_PLAYBACK
    )
    assert (
        playing.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=playing.footer.controls.action_rects(
                    playing.footer.controls_rect(playing.FOOTER_RECT, 1.0),
                    playing.footer.controls_frame(playing.frame),
                )[ReplayControlAction.PAUSE].center,
                button=1,
            ),
            (1672, 941),
        )
        is DriverViewAction.PAUSE
    )
    assert (
        paused.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=paused.HEADER_RECT.center,
                button=1,
            ),
            (1672, 941),
        )
        is DriverViewAction.BACK
    )


def test_frame_contract_is_replaceable() -> None:
    screen = DriverViewScreen(_frame())
    replacement = DriverViewFrame(
        identity=DriverIdentity(
            code="NOR", name="Lando Norris", team="McLaren", position=2
        )
    )
    screen.set_frame(replacement)
    assert screen.frame is replacement


def test_driver_view_minimap_keeps_selection_ring_without_callout_label() -> None:
    screen = DriverViewScreen(_frame())

    assert screen.footer.minimap.show_selected_callout is False
    assert screen.footer.minimap.show_pit_lane is False
    assert screen.footer.minimap.marker_radius == 3
    assert screen.footer.minimap.track_colour_override is None
    assert screen.footer.minimap.selected_halo_scale == 0.45
    assert screen.footer.minimap_rect(screen.FOOTER_RECT, 1.0) == pygame.Rect(
        5, 797, 360, 140
    )
    assert screen.footer.controls_rect(screen.FOOTER_RECT, 1.0).left == 367


def test_minimap_uses_the_main_maps_flag_colour_without_local_override() -> None:
    footer = DriverViewScreen(_frame()).footer

    assert footer.minimap.track_colour_override is None


def test_shared_header_override_is_the_driver_view_return_target() -> None:
    screen = DriverViewScreen(_frame())
    header = pygame.Rect(420, 20, 760, 86)

    result = screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=header.center,
            button=1,
        ),
        (1672, 941),
        header_rect=header,
    )

    assert result is DriverViewAction.BACK


def test_rival_card_selects_the_displayed_driver() -> None:
    screen = DriverViewScreen(
        DriverViewFrame(
            identity=_frame().identity,
            session=SessionState(rival=RivalState(code="NOR")),
        )
    )
    rival_rect = screen.session_rail.section_rects(screen.SESSION_RECT)[1]

    result = screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=rival_rect.center,
            button=1,
        ),
        (1672, 941),
    )

    assert result == DriverViewSelectRequest("NOR")


def test_clear_qualifying_track_replaces_rival_interaction_with_status() -> None:
    screen = DriverViewScreen(
        DriverViewFrame(
            identity=_frame().identity,
            session=SessionState(
                rival=RivalState(code="NOR"),
                qualifying=QualifyingState(
                    enabled=True,
                    phase="Q2",
                    traffic_relevant=False,
                ),
            ),
        )
    )
    rival_rect = screen.session_rail.section_rects(screen.SESSION_RECT)[1]

    result = screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=rival_rect.center,
            button=1,
        ),
        (1672, 941),
    )

    assert result is None


def test_pit_and_terminal_cards_disable_rival_selection() -> None:
    for context in (
        DriverContextState(
            kind=DriverContextKind.PIT_IN,
            timer_seconds=4.2,
        ),
        DriverContextState(
            kind=DriverContextKind.PIT_OUT,
            timer_seconds=19.4,
            timing_class=PitTimingClass.SESSION_BEST,
        ),
        DriverContextState(
            kind=DriverContextKind.STATUS,
            primary_status="OUT",
            secondary_status="RETIRED",
            last_position=8,
        ),
    ):
        screen = DriverViewScreen(
            DriverViewFrame(
                identity=_frame().identity,
                session=SessionState(
                    rival=RivalState(code="NOR"),
                    driver_context=context,
                ),
            )
        )
        rival_rect = screen.session_rail.section_rects(screen.SESSION_RECT)[1]

        result = screen.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                pos=rival_rect.center,
                button=1,
            ),
            (1672, 941),
        )

        assert result is None


def test_rival_status_uses_context_instead_of_ambiguous_gap_direction() -> None:
    status = RivalPanel.status

    assert status(RivalSide.AHEAD, "closing") == "CATCHING"
    assert status(RivalSide.AHEAD, "opening") == "PULLING AWAY"
    assert status(RivalSide.BEHIND, "closing") == "UNDER PRESSURE"
    assert status(RivalSide.BEHIND, "opening") == "DROPPING BACK"


def test_rival_status_style_keeps_copy_and_colour_semantics_together() -> None:
    style = RivalPanel.status_style

    assert style(RivalSide.AHEAD, "closing") == ("CATCHING", GREEN)
    assert style(RivalSide.AHEAD, "opening") == ("PULLING AWAY", MUTED)
    assert style(RivalSide.BEHIND, "closing") == (
        "UNDER PRESSURE",
        RivalPanel.WARNING,
    )
    assert style(RivalSide.BEHIND, "closing", critical=True) == (
        "UNDER PRESSURE",
        RED,
    )
    assert style(RivalSide.BEHIND, "stable") == ("STABLE", MUTED)


def test_every_pit_timing_class_has_a_colour_and_bad_input_degrades_safely() -> None:
    assert set(RivalPanel.PIT_TIMING_COLOURS) == set(PitTimingClass)
    assert all(
        RivalPanel.pit_timing_colour(timing_class)
        == RivalPanel.PIT_TIMING_COLOURS[timing_class]
        for timing_class in PitTimingClass
    )
    assert RivalPanel.pit_timing_colour("unexpected") == WHITE


def test_timeline_and_speed_controls_return_typed_requests() -> None:
    screen = DriverViewScreen(
        DriverViewFrame(identity=_frame().identity, duration_seconds=100.0)
    )
    footer = screen.FOOTER_RECT
    controls_rect = screen.footer.controls_rect(footer, 1.0)
    controls_frame = screen.footer.controls_frame(screen.frame)
    timeline = screen.footer.controls.timeline_rect(controls_rect, 1.0)
    seek = screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            pos=(timeline.centerx, timeline.centery),
            button=1,
        ),
        (1672, 941),
    )
    assert isinstance(seek, DriverViewSeekRequest)
    assert seek.timestamp == 50.0

    screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=(timeline.centerx, timeline.centery),
            button=1,
        ),
        (1672, 941),
    )
    speed_button = screen.footer.controls.action_rects(
        controls_rect, controls_frame, 1.0
    )[ReplayControlAction.SET_SPEED_2]
    speed = screen.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONUP,
            pos=speed_button.center,
            button=1,
        ),
        (1672, 941),
    )
    assert speed == DriverViewSpeedRequest(2.0)


def test_detail_header_is_smaller_than_main_replay_header() -> None:
    replay = pygame.Rect(310, 19, 824, 93)
    detail = DriverViewScreen.detail_header_rect(replay)

    assert detail.width == round(replay.width * 0.95)
    assert detail.height == round(replay.height * 0.90)
    assert detail.midtop == replay.midtop


def test_prepare_warms_driver_view_off_screen() -> None:
    pygame.init()
    try:
        screen = DriverViewScreen(_frame())
        screen.prepare((640, 360))
    finally:
        pygame.quit()
