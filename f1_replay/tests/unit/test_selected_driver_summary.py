import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.models.replay_page import SelectedDriverFrame
from f1_replay.ui.components.race_replay.selected_driver_summary import (
    SelectedDriverSummary,
)


def _frame(**changes: object) -> SelectedDriverFrame:
    values: dict[str, object] = {
        "position": 1,
        "driver_code": "VER",
        "driver_name": "Max Verstappen",
        "team_name": "Red Bull Racing",
        "team_colour": (35, 88, 255),
        "driver_number": "1",
        "current_lap": 23,
        "total_laps": 53,
        "speed_kmh": 289.2,
        "tyre_compound": "MEDIUM",
        "x_coordinate": 5121.3,
        "y_coordinate": 2348.7,
    }
    values.update(changes)
    return SelectedDriverFrame(**values)  # type: ignore[arg-type]


def test_selected_driver_strip_draws_telemetry_logo_and_restores_clip() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((1020, 200))
    original_clip = pygame.Rect(4, 5, 1010, 190)
    surface.set_clip(original_clip)
    summary = SelectedDriverSummary()

    summary.draw(surface, pygame.Rect(10, 10, 968, 166), _frame())

    assert surface.get_clip() == original_clip
    assert surface.get_at((11, 90)).b > surface.get_at((25, 90)).b
    assert {path.name for path, _, _ in summary._scaled_images} == {
        "Red Bull Logo.png",
        "medium.png",
    }
    pygame.quit()


@pytest.mark.parametrize(
    ("compound", "filename"),
    [
        ("SOFT", "soft.png"),
        ("MEDIUM", "medium.png"),
        ("HARD", "hard.png"),
        ("INTERMEDIATE", "intermediate.png"),
        ("WET", "full wet.png"),
    ],
)
def test_selected_driver_strip_uses_supplied_tyre_image(
    compound: str, filename: str
) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((1020, 200))
    summary = SelectedDriverSummary()

    summary.draw(
        surface,
        pygame.Rect(10, 10, 968, 166),
        _frame(tyre_compound=compound),
    )

    assert filename in {path.name for path, _, _ in summary._scaled_images}
    pygame.quit()


def test_selected_driver_strip_handles_unavailable_tyre_without_image() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((1020, 200))
    summary = SelectedDriverSummary()

    summary.draw(
        surface,
        pygame.Rect(10, 10, 968, 166),
        _frame(tyre_compound=""),
    )

    assert all(path.parent.name != "tyres" for path, _, _ in summary._scaled_images)
    pygame.quit()


def test_detail_header_replaces_speed_and_tyre_with_lap_metrics() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((1020, 200))
    summary = SelectedDriverSummary()

    summary.draw(
        surface,
        pygame.Rect(10, 10, 968, 166),
        _frame(best_lap_seconds=69.491, current_lap_seconds=10.0),
        detail=True,
    )

    loaded_names = {path.name for path, _, _ in summary._scaled_images}
    assert "Red Bull Logo.png" in loaded_names
    assert "medium.png" not in loaded_names
    pygame.quit()


def test_qualifying_detail_header_uses_phase_and_gap_to_p1() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((1020, 200))

    SelectedDriverSummary().draw(
        surface,
        pygame.Rect(10, 10, 968, 166),
        _frame(
            best_lap_seconds=69.491,
            qualifying_phase="Q2",
            qualifying_time_remaining_seconds=240.0,
            qualifying_gap_to_p1_seconds=0.218,
        ),
        detail=True,
    )

    assert pygame.mask.from_surface(surface).count() > 0
    pygame.quit()


def test_selected_driver_strip_handles_missing_values_long_text_and_small_rect() -> (
    None
):
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((400, 130))
    frame = _frame(
        position=None,
        driver_name="A Driver Name Deliberately Too Long For The Identity Column",
        team_name="Unknown Team With A Deliberately Long Name",
        current_lap=None,
        total_laps=None,
        speed_kmh=None,
        x_coordinate=None,
        y_coordinate=None,
    )

    SelectedDriverSummary().draw(
        surface,
        pygame.Rect(4, 4, 380, 110),
        frame,
        scale=0.55,
    )

    pygame.quit()
