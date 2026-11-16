"""Load complete replays from PostgreSQL before contacting FastF1."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
import logging

from f1_replay.database import DatabaseConfig, database_read_transaction, database_transaction
from f1_replay.database.replay_repository import ReplayRepository
from f1_replay.errors import DatabaseConnectionError, DatabaseOperationError
from f1_replay.errors.database import DatabaseCommitUnknownError
from f1_replay.database.save_attempts import begin_attempt, mark_saved
from f1_replay.models.replay_loading import (
    LoadedWeekendReplay,
    ReplayLoadError,
    ReplayLoadProgress,
    ReplayLoadStage,
    ReplayLoadStageState,
    ReplayRequest,
)


# 
# - app.py ("from f1_replay.importers.database_first_replay_loader import DatabaseFirstReplayLoader")


LOGGER = logging.getLogger(__name__)


class DatabaseFirstReplayLoader:
    """A cache-aside loader: PostgreSQL hit, otherwise FastF1 then persist."""

    def __init__(self, config: DatabaseConfig, fallback_loader: object) -> None:
        self._config = config
        self._fallback = fallback_loader

    def load(
        self,
        request: ReplayRequest,
        progress: Callable[[ReplayLoadProgress], None] | None = None,
        *, commit_gate=None,
    ) -> LoadedWeekendReplay:
        plan = request.plan
        report = progress or (lambda _update: None)
        report(ReplayLoadProgress(ReplayLoadStage.FINDING, ReplayLoadStageState.ACTIVE, "Checking PostgreSQL replay cache"))
        cached_sessions = {}
        database_available = True
        try:
            with database_read_transaction(self._config) as connection:
                repository = ReplayRepository(connection)
                for decision in request.decisions:
                    if plan.refresh_requested or decision.source == "online":
                        continue
                    session = repository.load_session(plan, decision.key)
                    if session is not None:
                        cached_sessions[decision.key] = session
        except (DatabaseConnectionError, DatabaseOperationError) as error:
            LOGGER.warning("PostgreSQL replay read failed; using FastF1: %s", error)
            database_available = False
        except (ValueError, KeyError, TypeError) as error:
            raise ReplayLoadError(
                "Saved replay data is incompatible or damaged. Review it in Database settings."
            ) from error

        sessions = []
        warnings = []
        for decision in request.decisions:
            scheduled = next(s for s in plan.sessions if s.get_session_key("fastf1", plan.season, plan.round_number) == decision.key)
            cached = cached_sessions.get(decision.key)
            if cached is not None:
                sessions.append(cached)
                continue
            if plan.saved_only or decision.source == "local":
                raise ReplayLoadError("This saved session is unavailable. Check PostgreSQL in Database settings.")
            single_plan = replace(plan, sessions=(scheduled,))
            loaded = self._fallback.load(single_plan, progress)
            # Validate the fallback contract before saving or rendering anything.
            LoadedWeekendReplay(single_plan, loaded.sessions)
            if loaded.plan.season != plan.season or loaded.plan.round_number != plan.round_number:
                raise ReplayLoadError("The downloaded replay belongs to a different event.")
            if decision.save_intent and database_available:
                try:
                    with database_transaction(self._config) as connection:
                        token = begin_attempt(self._config, connection, single_plan)
                        saved = ReplayRepository(connection).save_weekend(loaded, save_token=token)
                        mark_saved(connection, token)
                        if commit_gate is not None:
                            commit_gate.authorise()
                    if commit_gate is not None:
                        commit_gate.completed()
                    if isinstance(saved, LoadedWeekendReplay):
                        loaded = saved
                except (DatabaseConnectionError, DatabaseOperationError) as error:
                    database_available = False
                    warnings.append("Save outcome unknown; check saved sessions before retrying."
                        if isinstance(error, DatabaseCommitUnknownError) else
                        "Ready to watch; saving failed. Check Database settings.")
                    LOGGER.warning("Replay persistence failed: %s", error)
            sessions.extend(loaded.sessions)
        
        save_requested = any(d.save_intent for d in request.decisions)
        if save_requested and not database_available and not warnings:
            warnings.append("Ready to watch; PostgreSQL unavailable, new sessions were not saved.")
        detail = warnings[-1] if warnings else "Replay ready"
        for stage in ReplayLoadStage.ordered():
            report(ReplayLoadProgress(stage, ReplayLoadStageState.COMPLETE, detail))
        return LoadedWeekendReplay(plan, tuple(sessions), tuple(warnings))

    def load_with_commit_gate(self, request, progress, gate):
        return self.load(request, progress, commit_gate=gate)
