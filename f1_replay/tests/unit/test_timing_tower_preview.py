from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from f1_replay.timing.data_source import (
    DemoAction,
    SessionMode,
    TimingMode,
    TimingTowerDataSource,
)
from f1_replay.timing.demo_timing_source import (
    DemoScenario,
    DemoTimingTowerDataSource,
)
from f1_replay.tools.timing_tower_preview import build_parser, parse_size, run


@pytest.mark.parametrize("driver_count", [5, 20, 22])
def test_demo_source_supports_each_required_field_size(driver_count: int) -> None:
    source = DemoTimingTowerDataSource(driver_count=driver_count)

    assert isinstance(source, TimingTowerDataSource)
    assert len(source.frame().rows) == driver_count
    assert [row.position for row in source.frame().rows] == list(
        range(1, driver_count + 1)
    )


def test_demo_source_is_deterministic_after_reset() -> None:
    source = DemoTimingTowerDataSource(
        timing_mode=TimingMode.INTERVAL,
        driver_count=22,
    )
    initial = source.frame()
    source.update(8.25)
    source.trigger(DemoAction.PIT)
    source.trigger(DemoAction.OVERTAKE)

    source.reset()

    assert source.frame() == initial


def test_gap_and_interval_have_distinct_semantics() -> None:
    source = DemoTimingTowerDataSource(driver_count=5, timing_mode=TimingMode.GAP)
    gap = source.frame()
    assert gap.rows[0].interval_text == "LEADER"
    assert gap.rows[2].interval_text == "+4.127"

    assert source.toggle_timing_mode() is True
    interval = source.frame()
    assert interval.timing_label == "INTERVAL"
    assert interval.rows[0].interval_text == "INTERVAL"
    assert interval.rows[2].interval_text == "+1.646"

    source.update(4.01)
    assert source.frame().rows[0].interval_text.count(":") == 2


def test_qualifying_frame_has_split_header_and_three_sector_states() -> None:
    source = DemoTimingTowerDataSource(
        mode=SessionMode.QUALIFYING,
        driver_count=20,
        scenario=DemoScenario.QUALIFYING,
    )
    initial = source.frame()

    assert initial.current_lap is None
    assert initial.total_laps is None
    assert initial.qualifying_part == "Q1"
    assert initial.qualifying_time_remaining_seconds == pytest.approx(697.0)
    assert all(len(row.sector_statuses) == 3 for row in initial.rows)
    assert initial.rows[14].display_position == "-"
    assert source.toggle_timing_mode() is False

    source.update(2.5)
    assert source.frame().qualifying_time_remaining_seconds == pytest.approx(694.5)


def test_finish_uses_complete_time_and_outside_flag_not_fin() -> None:
    source = DemoTimingTowerDataSource(driver_count=5)

    source.trigger(DemoAction.FINISH)
    row = source.frame().rows[2]

    assert row.interval_text.count(":") == 2
    assert row.status_text != "FIN"
    assert "FLAG" in row.outside_statuses


def test_demo_source_rejects_invalid_boundaries() -> None:
    for driver_count in (0, 6, 23):
        with pytest.raises(ValueError, match="5, 20, or 22"):
            DemoTimingTowerDataSource(driver_count=driver_count)
    with pytest.raises(ValueError):
        DemoTimingTowerDataSource(mode="practice")
    with pytest.raises(ValueError):
        DemoTimingTowerDataSource(timing_mode="average")

    source = DemoTimingTowerDataSource(driver_count=5)
    for elapsed in (-0.01, float("nan"), float("inf"), True, "1"):
        with pytest.raises(ValueError, match="finite and at least 0"):
            source.update(elapsed)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        source.trigger("unknown")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("value", "expected"),
    [("240x320", (240, 320)), ("360X980", (360, 980)), ("7680x4320", (7680, 4320))],
)
def test_parse_size_accepts_explicit_valid_boundaries(
    value: str,
    expected: tuple[int, int],
) -> None:
    assert parse_size(value) == expected


@pytest.mark.parametrize(
    "value",
    ["", "360", "360*980", "239x320", "240x319", "7681x980", "360x4321", "axb"],
)
def test_parse_size_rejects_invalid_values(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        parse_size(value)


def test_cli_parser_rejects_unknown_modes_counts_and_scenarios() -> None:
    parser = build_parser()
    invalid_arguments = (
        ["--mode", "practice"],
        ["--timing", "average"],
        ["--drivers", "19"],
        ["--scenario", "random"],
        ["--fps", "14"],
        ["--export-screenshot", "tower.jpg"],
    )

    for arguments in invalid_arguments:
        with pytest.raises(SystemExit) as error:
            parser.parse_args(arguments)
        assert error.value.code == 2


def test_cli_exports_a_deterministic_headless_png(tmp_path: Path) -> None:
    output = tmp_path / "tower.png"

    result = run(
        [
            "--drivers",
            "5",
            "--scenario",
            "finish",
            "--size",
            "360x980",
            "--export-screenshot",
            str(output),
        ]
    )

    assert result == 0
    assert output.is_file()
    pygame.init()
    image = pygame.image.load(str(output))
    assert image.get_size() == (360, 980)
    pygame.quit()


def test_cli_refuses_to_overwrite_screenshot_without_explicit_flag(
    tmp_path: Path,
) -> None:
    output = tmp_path / "existing.png"
    output.write_bytes(b"keep-me")

    result = run(["--export-screenshot", str(output)])

    assert result == 2
    assert output.read_bytes() == b"keep-me"


def test_standalone_modules_do_not_import_prototype_code() -> None:
    package = Path(__file__).parents[2] / "src" / "f1_replay"
    paths = (
        package / "timing" / "data_source.py",
        package / "timing" / "demo_timing_source.py",
        package / "tools" / "timing_tower_preview.py",
        package / "ui" / "components" / "race_replay" / "timing_tower.py",
    )

    for path in paths:
        source = path.read_text(encoding="utf-8").casefold()
        assert "import prototypes" not in source
        assert "from prototypes" not in source
