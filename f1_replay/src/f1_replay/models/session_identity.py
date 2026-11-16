"""Models identifying a session and describing its availability/status."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from f1_replay.models.replay_session import ReplaySessionType


# 
# - catalogue_service.py ("from f1_replay.models.session_identity import CatalogueItem, JobStatus, SavedDataStatus, SessionKey, SourceAvailability")
# - replay_loading.py ("from f1_replay.models.session_identity import SessionKey")
# - replay_repository.py ("from f1_replay.models.session_identity import SavedDataStatus, SessionKey")
# - replay_session.py ("from f1_replay.models.session_identity import SessionKey")


@dataclass(frozen=True)
class SessionKey:
    """A stable, typed identifier for a session across provider and local storage."""

    provider: str
    season: int
    round_number: int
    session_type: ReplaySessionType
    provider_event_id: str | None = None
    provider_session_id: str | None = None


class SavedDataStatus(str, Enum):
    """The status of a session in the local database."""

    SAVED = "saved"
    NOT_SAVED = "not_saved"
    NEEDS_REPAIR = "needs_repair"
    UNKNOWN = "unknown"


class SourceAvailability(str, Enum):
    """The availability of a session from the online provider."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"


class JobStatus(str, Enum):
    """The status of a preparation job for a session."""

    NONE = "none"
    QUEUED = "queued"
    PREPARING = "preparing"
    READY = "ready"
    FAILED = "failed"


@dataclass(frozen=True)
class CatalogueItem:
    """A merged catalogue entry for a specific session."""

    key: SessionKey
    scheduled_start: datetime | None
    saved_status: SavedDataStatus
    source_availability: SourceAvailability
    job_status: JobStatus
