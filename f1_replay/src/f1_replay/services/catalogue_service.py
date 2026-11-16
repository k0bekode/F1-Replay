"""Service for querying session catalogues."""

from __future__ import annotations

import logging

from f1_replay.database.replay_repository import ReplayRepository
from f1_replay.models.session_identity import CatalogueItem, JobStatus, SavedDataStatus, SessionKey, SourceAvailability


LOGGER = logging.getLogger(__name__)

class CatalogueService:
    """Merges local saved metadata with the online schedule."""

    def __init__(self, repository: ReplayRepository, online_provider: object):
        self._repository = repository
        self._online_provider = online_provider

    def get_catalogue_item(self, key: SessionKey) -> CatalogueItem:
        """Fetch and merge local status and online availability for a single session."""
        saved_status = self._repository.get_saved_session_status(key)
        
        # Determine online availability based on your provider interface
        # For now, placeholder
        source_availability = SourceAvailability.UNKNOWN
        
        return CatalogueItem(
            key=key,
            scheduled_start=None,  # Replace with actual lookup
            saved_status=saved_status,
            source_availability=source_availability,
            job_status=JobStatus.NONE,
        )

    def list_weekend_sessions(self, season: int, round_number: int) -> list[CatalogueItem]:
        """Return the catalogue for an entire weekend."""
        # Query repository to find all locally saved sessions for this weekend
        # Merge with online provider's session list
        return []
