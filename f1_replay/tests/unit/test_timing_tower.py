import os
from dataclasses import replace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.models.replay_page import TimingTowerFrame, TimingTowerRowFrame
from f1_replay.ui.components.race_replay import timing_tower as timing_tower_module
from f1_replay.ui.components.race_replay.qualifying_timing_tower import (
    QualifyingTimingTower,
)
from f1_replay.ui.components.race_replay.race_timing_tower import RaceTimingTower
from f1_replay.ui.components.race_replay.sprint_timing_tower import SprintTimingTower
from f1_replay.ui.components.race_replay.timing_tower import (
    TimingTower,
    row_timing_text,
    tyre_display,
)


def _frame(count: int = 20, selected: str | None = "VER") -> TimingTowerFrame:
    codes = (
        "VER",
        "HAM",
        "NOR",
        "LEC",
        "RUS",
        "ALO",
        "OCO",
        "ALB",
        "HUL",
        "TSU",
        "SAI",
        "STR",
        "GAS",
        "MAG",
        "BOT",
        "ZHO",
        "SAR",
        "RIC",
        "PIA",
        "PER",
    )
    teams = ("Red Bull Racing", "Mercedes", "McLaren", "Ferrari", "Unknown Team")
    rows = tuple(
        TimingTowerRowFrame(
            position=index,
            driver_code=codes[(index - 1) % len(codes)],
            team_name=teams[(index - 1) % len(teams)],
            team_colour=((index * 31) % 255, (index * 79) % 255, 220),
            interval_text="Leader" if index == 1 else f"+{index * 1.247:.3f}",
            tyre_text=("SOFT", "MEDIUM", "HARD")[index % 3],
            status_text="OUT" if index == 20 else "",
        )
        for index in range(1, count + 1)
    )
    return TimingTowerFrame(rows, 23, 53, "INTERVAL", selected)


def test_timing_tower_draws_full_prototype_structure_and_restores_clip() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((340, 850))
    original_clip = pygame.Rect(2, 3, 335, 840)
    surface.set_clip(original_clip)
    tower = TimingTower()

    tower.draw(surface, pygame.Rect(10, 10, 292, 797), _frame())

    assert surface.get_clip() == original_clip
    assert surface.get_at((10, 150)) != surface.get_at((40, 150))
    assert len(tower._scaled_images) >= 1
    pygame.quit()


def test_timing_tower_uses_each_live_frames_session_mode() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((340, 850))
    tower = TimingTower()
    race = _frame()
    qualifying = replace(
        race,
        session_mode="qualifying",
        qualifying_part="Q1",
        qualifying_time_remaining_seconds=600.0,
    )

    tower.draw(surface, pygame.Rect(10, 10, 292, 797), qualifying)
    assert tower._qualifying is True
    assert tower.active_mode == "qualifying"
    assert isinstance(tower._mode, QualifyingTimingTower)

    tower.draw(surface, pygame.Rect(10, 10, 292, 797), race)
    assert tower._qualifying is False
    assert tower.active_mode == "race"
    assert isinstance(tower._mode, RaceTimingTower)

    sprint = replace(race, session_mode="sprint")
    tower.draw(surface, pygame.Rect(10, 10, 292, 797), sprint)
    assert tower._qualifying is False
    assert tower.active_mode == "sprint"
    assert isinstance(tower._mode, SprintTimingTower)
    pygame.quit()


def test_race_and_sprint_never_replace_intervals_with_sector_times() -> None:
    tower = TimingTower()
    row = replace(
        _frame(1).rows[0],
        interval_text="+2.500",
        sector_statuses=("purple", "green", "yellow"),
    )
    tower._pulse_remaining[row.driver_code] = 1.0

    for mode in ("race", "sprint"):
        tower._select_mode(replace(_frame(1), session_mode=mode))
        assert tower._live_timing_text(row) == "+2.500"


def test_selected_driver_row_uses_distinct_blue_treatment() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    selected_surface = pygame.Surface((273, 40), pygame.SRCALPHA)
    ordinary_surface = pygame.Surface((273, 40), pygame.SRCALPHA)
    tower = TimingTower()
    row = _frame(1).rows[0]

    tower._draw_row(selected_surface, pygame.Rect(0, 0, 273, 40), row, 1.0, True)
    tower._draw_row(ordinary_surface, pygame.Rect(0, 0, 273, 40), row, 1.0, False)

    selected_left_edge = selected_surface.get_at((5, 20))
    ordinary_left_edge = ordinary_surface.get_at((5, 20))
    assert selected_left_edge.b > ordinary_left_edge.b
    pygame.quit()


def test_timing_tower_handles_twenty_rows_and_tiny_rectangles() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((320, 160))
    tower = TimingTower()

    tower.draw(surface, pygame.Rect(0, 0, 300, 120), _frame(), scale=0.65)
    tower.draw(surface, pygame.Rect(310, 0, 1, 1), _frame(1), scale=0.25)

    pygame.quit()


def test_timing_tower_draws_every_field_driver_beyond_twenty() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((320, 900))
    tower = TimingTower()
    drawn_positions: list[int] = []
    original = tower._draw_row

    def record_row(surface, rect, row, scale, selected):
        drawn_positions.append(row.position)
        original(surface, rect, row, scale, selected)

    tower._draw_row = record_row
    tower.draw(surface, pygame.Rect(0, 0, 300, 880), _frame(22))

    assert drawn_positions == list(range(1, 23))
    pygame.quit()


def test_prototype_tyre_names_are_normalised_to_broadcast_codes() -> None:
    assert tyre_display("SOFT") == ("S", (176, 0, 0))
    assert tyre_display("inter") == ("I", (40, 198, 90))
    assert tyre_display("FULL WET") == ("W", (47, 125, 255))
    assert tyre_display("") is None


@pytest.mark.parametrize("scale", [0.703125, 0.875, 1, 1.125, 1.25])
def test_full_clocks_match_gap_font_size_without_lap_subline(scale):
    pygame.init()
    pygame.display.set_mode((1, 1))
    tower = TimingTower()
    rect = pygame.Rect(0, 0, round(274 * scale), round(38 * scale))
    surface = pygame.Surface(rect.size)
    calls = []
    original = tower._render_fitted_text

    def record(text, width, size, colour):
        rendered = original(text, width, size, colour)
        calls.append((text, size, rendered.get_size()))
        assert tower._fonts.get(size).size(text)[0] <= width
        assert (
            rendered.get_size()
            == tower._fonts.get(size).render(text, True, colour).get_size()
        )
        return rendered

    tower._render_fitted_text = record
    row = replace(_frame(1).rows[0], interval_text="01:12:34.567", timing_lap=32)
    tower._draw_row(surface, rect, row, scale, False)
    tower._draw_row(
        surface,
        rect,
        replace(row, interval_text="+12.345", timing_lap=None),
        scale,
        False,
    )
    assert [call[0] for call in calls] == ["01:12:34.567", "+12.345"]
    assert calls[0][1] == calls[1][1] == round(17 * rect.width / 273)
    assert calls[0][2][1] == calls[1][2][1]
    pygame.quit()


@pytest.mark.parametrize("scale", [0.703125, 0.875, 1, 1.125, 1.25])
def test_full_driver_codes_fit_beside_clock_and_tyres(scale, monkeypatch):
    pygame.init()
    pygame.display.set_mode((1, 1))
    tower = TimingTower()
    rect = pygame.Rect(0, 0, round(274 * scale), round(38 * scale))
    surface = pygame.Surface(rect.size)
    original = timing_tower_module._fit_text
    codes = {row.driver_code for row in _frame().rows}

    def check(font, text, width):
        result = original(font, text, width)
        if text in codes:
            assert result == text
        return result

    monkeypatch.setattr(timing_tower_module, "_fit_text", check)
    for row in _frame().rows:
        tower._draw_row(
            surface, rect, replace(row, interval_text="01:12:34.567"), scale, False
        )
    pygame.quit()


def test_status_text_takes_priority_over_interval_text() -> None:
    row = TimingTowerRowFrame(
        20, "PER", "Red Bull", (30, 65, 255), "+1 Lap", "HARD", "out"
    )

    assert row_timing_text(row) == "OUT"


@pytest.mark.parametrize("scale", [0.703125, 1, 1.25])
def test_fastest_status_label_renders_inside_row_even_without_icon(scale, monkeypatch):
    pygame.init()
    pygame.display.set_mode((1, 1))
    rect = pygame.Rect(0, 0, round(274 * scale), round(40 * scale))
    surface = pygame.Surface(rect.size)
    tower = TimingTower()
    monkeypatch.setattr(tower, "_status_icon", lambda *_: None)
    texts = []
    get_font = tower._fonts.get

    class RecordingFont:
        def __init__(self, size):
            self.font = get_font(size)

        def size(self, value):
            return self.font.size(value)

        def render(self, value, *args):
            texts.append(value)
            return self.font.render(value, *args)

    monkeypatch.setattr(tower._fonts, "get", RecordingFont)
    row = replace(
        _frame(1).rows[0],
        fastest_lap_time_text="01:22.091",
        outside_statuses=("FASTEST LAP",),
    )
    tower._draw_row(surface, rect, row, scale, False)
    assert "FL" in texts
    assert "01:22.091" in texts
    pygame.quit()


def test_legacy_pit_timer_data_does_not_replace_tower_timing(monkeypatch):
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((274, 40))
    tower = TimingTower()
    texts = []
    render = tower._render_fitted_text

    def record(value, *args):
        texts.append(value)
        return render(value, *args)

    monkeypatch.setattr(tower, "_render_fitted_text", record)
    row = replace(
        _frame(1).rows[0], interval_text="+2.500", pit_timer_text="IN PIT 00:12.345"
    )
    tower._draw_row(surface, surface.get_rect(), row, 1, False)
    assert texts == ["+2.500"]
    pygame.quit()


def test_repeated_draw_does_not_resolve_assets_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((320, 900))
    tower = TimingTower()
    calls = 0
    original = timing_tower_module.resolve_asset

    def counted_resolve(relative_path):
        nonlocal calls
        calls += 1
        return original(relative_path)

    monkeypatch.setattr(timing_tower_module, "resolve_asset", counted_resolve)
    tower.draw(surface, pygame.Rect(0, 0, 292, 880), _frame())
    first_draw_calls = calls
    tower.draw(surface, pygame.Rect(0, 0, 292, 880), _frame())

    assert first_draw_calls > 0
    assert calls == first_draw_calls
    pygame.quit()


def test_logo_hit_target_is_centered_and_has_explicit_edges() -> None:
    rect = pygame.Rect(12, 20, 273, 957)
    logo = TimingTower.logo_rect(rect)

    assert logo.centerx == rect.centerx
    assert TimingTower.hit_test_logo(logo.center, rect)
    assert not TimingTower.hit_test_logo((rect.left - 1, logo.centery), rect)
    assert not TimingTower.hit_test_logo((logo.centerx, logo.bottom + 1), rect)


def test_supplied_replay_logo_is_used_and_remains_readable_on_dark_panel() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((273, 150), pygame.SRCALPHA)
    tower = TimingTower()

    tower._draw_brand(surface, pygame.Rect(0, 0, 273, 145))

    assert any(
        path.as_posix() == "Logos/F1-REPLAY-Logo.png" for path in tower._resolved_assets
    )
    lower_wordmark = surface.subsurface(pygame.Rect(0, 72, 273, 73))
    readable_pixels = sum(
        1
        for x in range(lower_wordmark.get_width())
        for y in range(lower_wordmark.get_height())
        if min(lower_wordmark.get_at((x, y))[:3]) >= 180
    )
    assert readable_pixels > 100
    pygame.quit()


def test_race_header_is_centered_as_one_lap_string() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((300, 80), pygame.SRCALPHA)
    tower = TimingTower()
    rect = pygame.Rect(10, 10, 273, 50)

    tower._draw_session_header(surface, rect, _frame(5), 1.0)

    occupied = pygame.mask.from_surface(surface).get_bounding_rects()
    assert occupied
    combined = occupied[0].unionall(occupied[1:])
    assert abs(combined.centerx - rect.centerx) <= 2
    pygame.quit()


def test_qualifying_header_splits_phase_left_and_countdown_right() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((300, 80), pygame.SRCALPHA)
    tower = TimingTower()
    rect = pygame.Rect(10, 10, 273, 50)
    frame = TimingTowerFrame(
        _frame(5).rows,
        None,
        None,
        "Q1",
        session_mode="qualifying",
        qualifying_part="Q1",
        qualifying_time_remaining_seconds=697.0,
    )

    tower._draw_session_header(surface, rect, frame, 1.0)

    occupied = pygame.mask.from_surface(surface).get_bounding_rects()
    assert len(occupied) >= 2
    assert min(region.left for region in occupied) < rect.centerx - 50
    assert max(region.right for region in occupied) > rect.centerx + 50
    pygame.quit()


def test_timing_values_use_one_fixed_right_anchor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    tower = TimingTower()
    anchors: list[tuple[int, int]] = []

    class RenderedText:
        def get_rect(self, **kwargs):
            if "midright" in kwargs:
                anchors.append(kwargs["midright"])
            return pygame.Rect(0, 0, 10, 10)

    class RecordingFont:
        def render(self, *_args, **_kwargs):
            return RenderedText()

        def size(self, text):
            return (len(text) * 4, 10)

    class RecordingTarget:
        def blit(self, _source, _destination):
            return None

    monkeypatch.setattr(tower._fonts, "get", lambda _size: RecordingFont())
    monkeypatch.setattr(tower, "_draw_position", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(tower, "_draw_team_logo", lambda *_args, **_kwargs: None)
    row_one, row_two = _frame(2).rows
    target = RecordingTarget()
    tower._draw_row(target, pygame.Rect(0, 0, 273, 40), row_one, 1.0, False)
    tower._draw_row(target, pygame.Rect(0, 40, 273, 40), row_two, 1.0, False)

    assert [anchor[0] for anchor in anchors] == [238, 238]
    pygame.quit()


def test_qualifying_bars_exclude_position_and_span_beneath_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    tower = TimingTower()
    surface = pygame.Surface((340, 80), pygame.SRCALPHA)
    row = TimingTowerRowFrame(
        1,
        "NOR",
        "McLaren",
        (255, 128, 0),
        "1:16.003",
        "S",
        sector_statuses=("purple", "green", "yellow"),
    )
    bars: list[pygame.Rect] = []
    original_draw_rect = pygame.draw.rect

    def record_rect(surface, colour, rect, *args, **kwargs):
        bars.append(pygame.Rect(rect))
        return original_draw_rect(surface, colour, rect, *args, **kwargs)

    monkeypatch.setattr(pygame.draw, "rect", record_rect)
    tower._select_mode(
        replace(_frame(1), session_mode="qualifying", qualifying_part="Q1")
    )
    tower._draw_sector_bars(surface, pygame.Rect(10, 10, 273, 50), row, 1.0)

    assert len(bars) == 3
    assert bars[0].left == 52  # x + 42: after the fixed position anchor.
    assert (
        bars[-1].right <= 272
    )  # x + 262: beneath the team/driver/tyre content region.
    assert all(bar.centery == bars[0].centery for bar in bars)
    pygame.quit()


def test_race_and_sprint_do_not_draw_qualifying_sector_bars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    tower = TimingTower()
    surface = pygame.Surface((340, 80), pygame.SRCALPHA)
    row = replace(
        _frame(1).rows[0], sector_statuses=("purple", "green", "yellow")
    )
    bars = []
    monkeypatch.setattr(
        tower._sector_pills,
        "draw",
        lambda *_args, **_kwargs: bars.append(True),
    )

    for mode in ("race", "sprint"):
        tower._select_mode(replace(_frame(1), session_mode=mode))
        tower._draw_sector_bars(
            surface, pygame.Rect(10, 10, 273, 50), row, 1.0
        )

    assert bars == []
    pygame.quit()


def test_position_assets_include_leader_and_unclassified_marker() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((320, 120), pygame.SRCALPHA)
    tower = TimingTower()
    race_row = _frame(1).rows[0]
    qualifying_row = TimingTowerRowFrame(
        15,
        "PIA",
        "McLaren",
        (255, 128, 0),
        "NO TIME",
        "S",
        display_position="-",
    )

    tower._draw_position(surface, race_row, 22, 25, pygame.Rect(0, 0, 273, 50), 1.0)
    tower._draw_position(
        surface,
        qualifying_row,
        22,
        75,
        pygame.Rect(0, 50, 273, 50),
        1.0,
    )

    assert any(path.as_posix() == "positions/1.png" for path in tower._resolved_assets)
    assert any(path.as_posix() == "positions/-.png" for path in tower._resolved_assets)
    pygame.quit()


def test_outside_status_is_drawn_beyond_the_tower_border() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((360, 140), pygame.SRCALPHA)
    tower = TimingTower()
    row = TimingTowerRowFrame(
        3,
        "PIA",
        "McLaren",
        (255, 128, 0),
        "+4.127",
        "M",
        outside_statuses=("PIT",),
    )
    rect = pygame.Rect(10, 20, 273, 50)

    tower._draw_outside_statuses(surface, rect, row, 1.0)

    outside = surface.subsurface(pygame.Rect(rect.right, rect.y, 60, rect.height))
    assert pygame.mask.from_surface(outside).count() > 0
    pygame.quit()


def test_retired_team_logo_is_faded(monkeypatch: pytest.MonkeyPatch) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    surface = pygame.Surface((100, 50), pygame.SRCALPHA)
    logo = pygame.Surface((20, 20), pygame.SRCALPHA)
    logo.fill((255, 255, 255, 255))
    tower = TimingTower()
    monkeypatch.setattr(tower, "_load_scaled_asset", lambda *_args, **_kwargs: logo)
    row = TimingTowerRowFrame(20, "LEC", "Ferrari", (255, 0, 0))

    tower._draw_team_logo(surface, row, 20, 25, 1.0)
    tower._draw_team_logo(surface, row, 70, 25, 1.0, muted=True)

    assert surface.get_at((20, 25)).a == 255
    assert surface.get_at((70, 25)).a < 128
    pygame.quit()
