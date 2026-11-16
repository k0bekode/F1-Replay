"""Manage provider and authenticated prepared-replay caches."""

from __future__ import annotations

import os
import pickle
import sys
from dataclasses import fields, replace
from hashlib import sha256
from pathlib import Path

from f1_replay.importers.fastf1_access import configure_cache
from f1_replay.models.race_timing import (
    DriverStatusEvent,
    DriverTimingUpdate,
    LapCompletion,
    PitVisit,
    TyreCompoundUpdate,
)
from f1_replay.models.replay_loading import (
    DriverReplaySample,
    DriverReplaySeries,
    LoadedReplaySession,
    LoadedWeekendReplay,
    RaceControlReplayEvent,
    WeatherReplaySample,
)
from f1_replay.models.replay_session import WeekendReplayPlan
from f1_replay.replay.cache_security import dump_signed, load_signed


def default_cache_directory() -> Path:
    """Use the platform's user cache location, preserving the Windows default."""
    if sys.platform == "win32":
        appdata = os.getenv("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "F1Replay" / "cache" / "fastf1"
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        xdg_cache = os.getenv("XDG_CACHE_HOME")
        base = Path(xdg_cache) if xdg_cache else Path.home() / ".cache"
        if not base.is_absolute():
            base = Path.home() / ".cache"
    return base / "F1Replay" / "fastf1"


class ReplaySessionCache:
    """Own FastF1 cache setup and authenticated prepared-session persistence.

    A missing directory disables caching, as used by custom session factories.
    """

    def __init__(
        self,
        directory: str | Path | None,
        fallback_sample_interval: float = 1.0,
    ) -> None:
        self._cache_directory = Path(directory) if directory is not None else None
        self._fallback_sample_interval = float(fallback_sample_interval)

    def enable(self) -> None:
        """Use an application-owned cache instead of FastF1's temp fallback."""

        if self._cache_directory is None:
            return
        self._cache_directory.mkdir(parents=True, exist_ok=True)
        configure_cache(str(self._cache_directory))

    def prepared_path(self, plan: WeekendReplayPlan) -> Path | None:
        if self._cache_directory is None:
            return None
        identity = "|".join(
            (
                "prepared-v17-authenticated-session-identity",
                str(self._fallback_sample_interval),
                str(plan.season),
                str(plan.round_number),
                plan.event_name,
                "single" if len(plan.sessions) == 1 else plan.scope.value,
                *(
                    "|".join(
                        (
                            session.fastf1_identifier,
                            str(session.session_number),
                            session.scheduled_start.isoformat()
                            if session.scheduled_start is not None
                            else "unscheduled",
                        )
                    )
                    for session in plan.sessions
                ),
            )
        )
        digest = sha256(identity.encode("utf-8")).hexdigest()[:20]
        return self._cache_directory / "prepared" / f"{digest}.pickle"

    def load(
        self, plan: WeekendReplayPlan
    ) -> LoadedWeekendReplay | None:
        path = self.prepared_path(plan)
        if path is None or not path.is_file():
            return None
        try:
            with path.open("rb") as stream:
                loaded = load_signed(stream)
        except (OSError, EOFError, pickle.PickleError, AttributeError, ValueError):
            return None
        if (
            not isinstance(loaded, LoadedWeekendReplay)
            or replace(
                loaded.plan,
                scope=plan.scope,
                save_requested=plan.save_requested,
                saved_only=plan.saved_only,
                resume_requested=plan.resume_requested,
                refresh_requested=plan.refresh_requested,
            ) != plan
            or not self.is_compatible(loaded)
        ):
            return None
        return replace(loaded, plan=plan)

    @staticmethod
    def is_compatible(loaded: LoadedWeekendReplay) -> bool:
        """Reject pickles created before the current slotted record schema."""

        def has_model_fields(instance: object, model: type) -> bool:
            return all(hasattr(instance, field.name) for field in fields(model))

        if not has_model_fields(loaded, LoadedWeekendReplay):
            return False
        if len(loaded.sessions) != len(loaded.plan.sessions):
            return False
        if any(
            session.scheduled_session.session_type is not scheduled.session_type
            or session.scheduled_session.session_number != scheduled.session_number
            for session, scheduled in zip(
                loaded.sessions, loaded.plan.sessions, strict=True
            )
        ):
            return False
        for session in loaded.sessions:
            if not has_model_fields(session, LoadedReplaySession):
                return False
            for driver in session.drivers:
                if not has_model_fields(driver, DriverReplaySeries):
                    return False
                if driver.samples and not has_model_fields(
                    driver.samples[0], DriverReplaySample
                ):
                    return False
                for records, model in (
                    (driver.timing_updates, DriverTimingUpdate),
                    (driver.status_events, DriverStatusEvent),
                    (driver.pit_visits, PitVisit),
                    (driver.lap_completions, LapCompletion),
                    (driver.tyre_updates, TyreCompoundUpdate),
                ):
                    if records and not has_model_fields(records[0], model):
                        return False
            if session.weather_samples and not has_model_fields(
                session.weather_samples[0], WeatherReplaySample
            ):
                return False
            if session.race_control_events and not has_model_fields(
                session.race_control_events[0], RaceControlReplayEvent
            ):
                return False
        return True

    def save(self, loaded: LoadedWeekendReplay) -> None:
        path = self.prepared_path(loaded.plan)
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".temporary")
            with temporary.open("w+b") as stream:
                dump_signed(loaded, stream)
            temporary.replace(path)
        except (OSError, pickle.PickleError, ValueError):
            # A derived-cache failure must not turn valid replay data into a
            # user-visible loading failure.
            return
