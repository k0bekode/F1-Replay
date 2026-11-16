"""Standalone production Timing Tower development command."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from f1_replay.timing.data_source import DemoAction, SessionMode, TimingMode
from f1_replay.timing.demo_timing_source import (
    DemoScenario,
    DemoTimingTowerDataSource,
)
from f1_replay.ui.components.race_replay.timing_tower import TimingTower


_DEFAULT_SIZE = (360, 980)
_BACKGROUND = (12, 15, 20)
_KEY_ACTIONS = {
    pygame.K_o: DemoAction.OVERTAKE,
    pygame.K_p: DemoAction.PIT,
    pygame.K_f: DemoAction.FINISH,
    pygame.K_l: DemoAction.FASTEST_LAP,
    pygame.K_i: DemoAction.INVESTIGATION,
    pygame.K_x: DemoAction.RETIREMENT,
}


def parse_size(value: str) -> tuple[int, int]:
    """Parse an explicit ``WIDTHxHEIGHT`` window size."""

    parts = value.lower().split("x")
    if len(parts) != 2 or not all(part.isdecimal() for part in parts):
        raise argparse.ArgumentTypeError(
            "size must use WIDTHxHEIGHT, for example 360x980"
        )
    width, height = (int(part) for part in parts)
    if width < 240 or height < 320:
        raise argparse.ArgumentTypeError("size must be at least 240x320 pixels")
    if width > 7680 or height > 4320:
        raise argparse.ArgumentTypeError("size must not exceed 7680x4320 pixels")
    return width, height


def _screenshot_path(value: str) -> Path:
    path = Path(value).expanduser()
    if path.suffix.casefold() != ".png":
        raise argparse.ArgumentTypeError("export screenshot must use a .png filename")
    return path


def build_parser() -> argparse.ArgumentParser:
    """Return the command parser for tests and the console entry point."""

    parser = argparse.ArgumentParser(
        prog="f1-replay-timing-tower",
        description=(
            "Preview the production Timing Tower with deterministic demo data. "
            "PostgreSQL is not required."
        ),
    )
    parser.add_argument(
        "--mode",
        choices=tuple(mode.value for mode in SessionMode),
        default=SessionMode.RACE.value,
        help="session presentation (default: race)",
    )
    parser.add_argument(
        "--timing",
        choices=tuple(mode.value for mode in TimingMode),
        default=TimingMode.GAP.value,
        help="race timing comparison (default: gap)",
    )
    parser.add_argument(
        "--drivers",
        type=int,
        choices=(5, 20, 22),
        default=20,
        help="number of demo drivers (default: 20)",
    )
    parser.add_argument(
        "--scenario",
        choices=tuple(scenario.value for scenario in DemoScenario),
        default=DemoScenario.STANDARD.value,
        help="deterministic state or animation to preview",
    )
    parser.add_argument(
        "--size",
        type=parse_size,
        default=_DEFAULT_SIZE,
        metavar="WIDTHxHEIGHT",
        help="window or screenshot dimensions (default: 360x980)",
    )
    parser.add_argument(
        "--fps",
        type=int,
        choices=range(15, 241),
        metavar="15-240",
        default=60,
        help="maximum interactive frame rate (default: 60)",
    )
    parser.add_argument(
        "--no-animation",
        action="store_true",
        help="disable automatic demo scenario transitions and show a static state",
    )
    parser.add_argument(
        "--export-screenshot",
        type=_screenshot_path,
        metavar="OUTPUT.png",
        help="render one PNG and exit without opening a visible window",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="allow --export-screenshot to replace an existing file",
    )
    return parser


def _tower_rect(size: tuple[int, int]) -> pygame.Rect:
    width, height = size
    margin = max(6, round(min(width, height) * 0.012))
    status_gutter = max(30, round(width * 0.13))
    return pygame.Rect(
        margin,
        margin,
        max(1, width - margin * 2 - status_gutter),
        max(1, height - margin * 2),
    )


def _draw(
    surface: pygame.Surface,
    renderer: TimingTower,
    source: DemoTimingTowerDataSource,
) -> pygame.Rect:
    surface.fill(_BACKGROUND)
    rect = _tower_rect(surface.get_size())
    scale = min(rect.width / 273.0, rect.height / 957.0)
    renderer.draw(surface, rect, source.frame(), scale=max(0.25, scale))
    return rect


def _logo_hit(renderer: TimingTower, point: tuple[int, int], rect: pygame.Rect) -> bool:
    return renderer.hit_test_logo(point, rect)


def _export(
    path: Path,
    size: tuple[int, int],
    source: DemoTimingTowerDataSource,
    *,
    overwrite: bool,
) -> int:
    resolved = path.resolve()
    if resolved.exists() and not overwrite:
        print(
            f"error: screenshot already exists: {resolved} (pass --overwrite to replace it)",
            file=sys.stderr,
        )
        return 2
    if resolved.exists() and not resolved.is_file():
        print(f"error: screenshot target is not a file: {resolved}", file=sys.stderr)
        return 2
    try:
        resolved.parent.mkdir(parents=True, exist_ok=True)
        pygame.display.set_mode((1, 1), flags=pygame.HIDDEN)
        canvas = pygame.Surface(size, pygame.SRCALPHA)
        _draw(canvas, TimingTower(), source)
        pygame.image.save(canvas, str(resolved))
    except (OSError, pygame.error) as exc:
        print(f"error: could not export screenshot {resolved}: {exc}", file=sys.stderr)
        return 1
    print(f"Timing Tower screenshot exported to {resolved}")
    return 0


def _interactive(
    size: tuple[int, int],
    fps: int,
    source: DemoTimingTowerDataSource,
) -> int:
    try:
        window = pygame.display.set_mode(size, pygame.RESIZABLE)
    except pygame.error as exc:
        print(
            f"error: could not open Timing Tower preview window: {exc}", file=sys.stderr
        )
        return 1
    pygame.display.set_caption("F1 Replay - Timing Tower Preview")
    renderer = TimingTower()
    clock = pygame.time.Clock()
    running = True
    while running:
        elapsed = clock.tick(fps) / 1000.0
        source.update(elapsed)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_q:
                    source.toggle_session_mode()
                elif event.key == pygame.K_t:
                    source.toggle_timing_mode()
                elif event.key == pygame.K_SPACE:
                    source.toggle_pause()
                elif event.key == pygame.K_r:
                    source.reset()
                elif event.key in _KEY_ACTIONS:
                    source.trigger(_KEY_ACTIONS[event.key])
            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and _logo_hit(renderer, event.pos, _tower_rect(window.get_size()))
            ):
                source.toggle_timing_mode()
        _draw(window, renderer, source)
        pygame.display.flip()
    return 0


def run(argv: Sequence[str] | None = None) -> int:
    """Run a preview or screenshot export and return a process exit code."""

    args = build_parser().parse_args(argv)
    if (
        args.mode == SessionMode.QUALIFYING.value
        and args.scenario != DemoScenario.QUALIFYING.value
    ):
        scenario = DemoScenario.QUALIFYING
    else:
        scenario = DemoScenario(args.scenario)
    if scenario is DemoScenario.QUALIFYING and args.timing != TimingMode.GAP.value:
        print(
            "note: --timing is ignored in qualifying because GAP/INTERVAL is race-only",
            file=sys.stderr,
        )
    source = DemoTimingTowerDataSource(
        mode=SessionMode(args.mode),
        timing_mode=TimingMode(args.timing),
        driver_count=args.drivers,
        scenario=scenario,
        animations_enabled=not args.no_animation,
    )
    try:
        pygame.init()
        if args.export_screenshot is not None:
            return _export(
                args.export_screenshot,
                args.size,
                source,
                overwrite=args.overwrite,
            )
        return _interactive(args.size, args.fps, source)
    finally:
        pygame.quit()


def main() -> None:
    """Console-script entry point."""

    raise SystemExit(run())


if __name__ == "__main__":
    main()
