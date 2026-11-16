"""Orchestrate FastF1 loading, session composition and prepared caching."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import fastf1

from f1_replay.importers.fastf1_access import AUTH_HELP, is_auth_error
from f1_replay.importers.replay_session_cache import (
    ReplaySessionCache,
    default_cache_directory,
)
from f1_replay.importers.replay_session_composer import ReplaySessionComposer
from f1_replay.models.replay_loading import (
    LoadedWeekendReplay,
    ReplayLoadError,
    ReplayLoadProgress,
    ReplayLoadStage,
    ReplayLoadStageState,
)
from f1_replay.models.replay_session import WeekendReplayPlan


ProgressCallback = Callable[[ReplayLoadProgress], None]
SessionFactory = Callable[[int, int, str], Any]


class FastF1ReplaySessionLoader:
    """Load every selected session without leaking pandas objects to the UI."""

    def __init__(
        self,
        session_factory: SessionFactory | None = None,
        *,
        fallback_sample_interval: float = 1.0,
        cache_directory: str | Path | None = None,
    ) -> None:
        if fallback_sample_interval <= 0:
            raise ValueError("fallback_sample_interval must be greater than zero")
        self._session_factory = session_factory or fastf1.get_session
        self._composer = ReplaySessionComposer(fallback_sample_interval)
        if cache_directory is None and session_factory is None:
            cache_directory = default_cache_directory()
        self._cache = ReplaySessionCache(
            cache_directory,
            fallback_sample_interval,
        )

    def load(
        self,
        plan: WeekendReplayPlan,
        progress: ProgressCallback | None = None,
    ) -> LoadedWeekendReplay:
        """Load and normalise the ordered sessions in ``plan``."""

        report = progress or (lambda _update: None)
        self._stage(report, ReplayLoadStage.FINDING, ReplayLoadStageState.ACTIVE)
        try:
            self._cache.enable()
            cached = None if plan.refresh_requested else self._cache.load(plan)
            if cached is not None:
                self._stage(
                    report,
                    ReplayLoadStage.FINDING,
                    ReplayLoadStageState.COMPLETE,
                )
                for stage in (
                    ReplayLoadStage.LOADING,
                    ReplayLoadStage.WRAP_COMPOSITION,
                    ReplayLoadStage.PROCESSING,
                ):
                    self._stage(report, stage, ReplayLoadStageState.ACTIVE)
                    self._stage(report, stage, ReplayLoadStageState.COMPLETE)
                return cached
            raw_sessions = tuple(
                (
                    scheduled,
                    self._session_factory(
                        plan.season,
                        plan.round_number,
                        scheduled.fastf1_identifier,
                    ),
                )
                for scheduled in plan.sessions
            )
        except Exception as error:
            self._fail_stage(report, ReplayLoadStage.FINDING)
            raise ReplayLoadError(
                "The selected replay session could not be found.",
                detail=str(error),
            ) from error
        self._stage(report, ReplayLoadStage.FINDING, ReplayLoadStageState.COMPLETE)

        self._stage(report, ReplayLoadStage.LOADING, ReplayLoadStageState.ACTIVE)
        try:
            for _, raw_session in raw_sessions:
                raw_session.load(
                    laps=True,
                    telemetry=True,
                    weather=True,
                    messages=True,
                )
        except Exception as error:
            self._fail_stage(report, ReplayLoadStage.LOADING)
            if is_auth_error(error):
                raise ReplayLoadError(
                    "Sign in to your F1 account to download replay data.",
                    detail=f"{error}. {AUTH_HELP}",
                ) from error
            raise ReplayLoadError(
                "Replay data could not be downloaded for this session.",
                detail=str(error),
            ) from error
        self._stage(report, ReplayLoadStage.LOADING, ReplayLoadStageState.COMPLETE)

        self._stage(
            report,
            ReplayLoadStage.WRAP_COMPOSITION,
            ReplayLoadStageState.ACTIVE,
        )
        try:
            prepared = tuple(
                self._composer.compose(plan.event_name, scheduled, raw_session)
                for scheduled, raw_session in raw_sessions
            )
        except ReplayLoadError:
            self._fail_stage(report, ReplayLoadStage.WRAP_COMPOSITION)
            raise
        except Exception as error:
            self._fail_stage(report, ReplayLoadStage.WRAP_COMPOSITION)
            raise ReplayLoadError(
                "The downloaded session data could not be assembled.",
                detail=str(error),
            ) from error
        self._stage(
            report,
            ReplayLoadStage.WRAP_COMPOSITION,
            ReplayLoadStageState.COMPLETE,
        )

        self._stage(report, ReplayLoadStage.PROCESSING, ReplayLoadStageState.ACTIVE)
        if not any(session.sample_count for session in prepared):
            self._fail_stage(report, ReplayLoadStage.PROCESSING)
            raise ReplayLoadError("Position data for this session is unavailable.")
        self._stage(report, ReplayLoadStage.PROCESSING, ReplayLoadStageState.COMPLETE)
        loaded = LoadedWeekendReplay(plan, prepared)
        self._cache.save(loaded)
        return loaded

    @staticmethod
    def _stage(
        report: ProgressCallback,
        stage: ReplayLoadStage,
        state: ReplayLoadStageState,
    ) -> None:
        report(ReplayLoadProgress(stage, state))

    @classmethod
    def _fail_stage(
        cls,
        report: ProgressCallback,
        stage: ReplayLoadStage,
    ) -> None:
        cls._stage(report, stage, ReplayLoadStageState.FAILED)
