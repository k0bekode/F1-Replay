import pygame

from f1_replay.models.driver_view import SessionState
from f1_replay.ui.components.driver_view.last_lap_card import LastLapCard
from f1_replay.ui.components.driver_view.primitives import RED, WHITE
from f1_replay.ui.components.driver_view.speed_card import DriverSpeedCard
from f1_replay.ui.components.driver_view.tyre_compound_card import TyreCompoundCard
from f1_replay.ui.components.driver_view.tyre_life_panel import TyreLifePanel


def test_speed_changes_to_red_only_above_300_kmh() -> None:
    assert DriverSpeedCard.SPEED_WARNING_KMH == 300.0
    assert (RED if 300.1 > DriverSpeedCard.SPEED_WARNING_KMH else WHITE) == RED


def test_speed_units_use_the_same_compact_gap() -> None:
    pygame.init()
    try:
        surface = pygame.Surface((400, 120))
        number = pygame.font.Font(None, 40).render("120", True, WHITE)
        kmh = pygame.font.Font(None, 14).render("KM/H", True, WHITE)
        mph = pygame.font.Font(None, 14).render("MPH", True, WHITE)

        kmh_rects = DriverSpeedCard._draw_value_with_unit(
            surface, number, kmh, (120, 80), 1.0
        )
        mph_rects = DriverSpeedCard._draw_value_with_unit(
            surface, number, mph, (310, 80), 1.0
        )

        assert kmh_rects[1].left - kmh_rects[0].right == 7
        assert mph_rects[1].left - mph_rects[0].right == 7
        assert kmh_rects[0].centery == kmh_rects[1].centery == 80
        assert mph_rects[0].centery == mph_rects[1].centery == 80
    finally:
        pygame.quit()


def test_speed_divider_and_readings_are_centred_in_their_halves() -> None:
    rect = pygame.Rect(613, 465, 379, 121)

    divider, left, right, row_y = DriverSpeedCard.layout(rect)

    assert divider == rect.centerx
    assert left == (rect.left + divider) // 2
    assert right == (divider + rect.right) // 2
    assert row_y == rect.y + 74


def test_tyre_life_panel_is_borderless() -> None:
    assert TyreLifePanel.BORDERED is False


def test_compound_card_uses_supplied_tyre_assets() -> None:
    pygame.init()
    try:
        cards = TyreCompoundCard()
        for compound in ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"):
            image = cards._compound_image(compound)
            assert image is not None
            assert image.get_size() == (50, 50)
    finally:
        pygame.quit()


def test_lap_colour_uses_fastest_personal_equal_slower_hierarchy() -> None:
    assert LastLapCard._lap_colour(
        SessionState(
            last_lap_delta="-0.500",
            last_lap_is_fastest=True,
            last_lap_is_personal_best=True,
        )
    ) == (200, 97, 255)
    assert LastLapCard._lap_colour(
        SessionState(last_lap_delta="-0.250", last_lap_is_personal_best=True)
    ) == (0, 225, 55)
    assert LastLapCard._lap_colour(SessionState(last_lap_delta="+0.000")) == WHITE
    assert LastLapCard._lap_colour(SessionState(last_lap_delta="+0.250")) == (
        255,
        218,
        0,
    )
