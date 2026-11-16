from pathlib import Path
from threading import Event

import pygame
import pytest

from f1_replay.models.driver_view import DriverIdentity
from f1_replay.ui import car_models
from f1_replay.ui.components.driver_view import car_renderer
from f1_replay.ui.components.driver_view.car_stage import DriverCarStage


@pytest.mark.parametrize("team,filename", [
    ("Audi", "audi-r26"), ("Cadillac", "cadillac-mac-26"),
    ("Scuderia Ferrari", "ferrari-sf-26"), ("McLaren", "mclaren-mcl40"),
    ("Mercedes", "mercedes-w17"), ("Oracle Red Bull Racing", "redbull-rb22"),
])
def test_model_selection_is_team_and_season_specific(monkeypatch, team, filename):
    monkeypatch.setattr(car_models, "resolve_asset", Path)
    assert car_models.car_model_for(team, 2026) == Path(f"cars/2026/{filename}.glb")
    assert car_models.car_model_for(team, 2025) is None
    assert car_models.car_model_for(team, 2027) is None


def test_missing_or_unmodelled_teams_do_not_get_a_substitute(monkeypatch):
    def missing(_):
        raise FileNotFoundError
    monkeypatch.setattr(car_models, "resolve_asset", missing)
    assert car_models.car_model_for("Ferrari", 2026) is None
    assert car_models.car_model_for("Racing Bulls", 2026) is None


def test_drag_capture_zoom_limits_and_reset(monkeypatch):
    stage = DriverCarStage()
    identity = DriverIdentity("LEC", "Charles Leclerc", "Ferrari", car_model=Path("car.glb"))
    rect = pygame.Rect(100, 100, 600, 250)
    event = pygame.event.Event
    assert not stage.handle_event(event(pygame.MOUSEBUTTONDOWN, button=1, pos=(10, 10)), rect, identity)
    assert stage.handle_event(event(pygame.MOUSEBUTTONDOWN, button=1, pos=(200, 200)), rect, identity)
    assert stage.handle_event(event(pygame.MOUSEMOTION, pos=(900, 900), rel=(100, 1000)), rect, identity)
    assert stage.pitch == 1.35
    assert stage.handle_event(event(pygame.MOUSEBUTTONUP, button=1, pos=(900, 900)), rect, identity)
    assert not stage.dragging
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (200, 200))
    for _ in range(10):
        stage.handle_event(event(pygame.MOUSEWHEEL, y=10), rect, identity)
    assert stage.zoom == 1.8
    stage.handle_event(event(pygame.MOUSEBUTTONDOWN, button=3, pos=(200, 200)), rect, identity)
    assert (stage.yaw, stage.pitch, stage.zoom) == (1.05, 0.30, 1.0)
    stage.dragging = True
    stage.cancel_interaction()
    assert not stage.dragging


def test_worker_coalesces_pending_requests_and_releases_renderer(monkeypatch):
    started, unblock, done, closed = (Event() for _ in range(4))
    calls = []

    class Renderer:
        def render(self, request):
            calls.append(request)
            if len(calls) == 1:
                started.set()
                assert unblock.wait(3)
            else:
                done.set()
            return b"pixels"

        def close(self):
            closed.set()

    monkeypatch.setattr(car_renderer, "CarRenderer", Renderer)
    worker = car_renderer.CarRenderWorker()
    try:
        worker.submit(("first",))
        assert started.wait(3)
        worker.submit(("skipped",))
        worker.submit(("latest",))
        unblock.set()
        assert done.wait(3)
    finally:
        unblock.set()
        worker.close()
    assert calls == [("first",), ("latest",)]
    assert closed.is_set()


def test_worker_reports_failure_without_retrying_same_request(monkeypatch):
    failed = Event()

    class Renderer:
        def render(self, request):
            failed.set()
            raise ValueError("bad model")

        def close(self):
            pass

    monkeypatch.setattr(car_renderer, "CarRenderer", Renderer)
    worker = car_renderer.CarRenderWorker()
    worker.submit(("bad",))
    assert failed.wait(3)
    worker.close()
    assert worker.result == (("bad",), None, "3D view unavailable")
