"""ForeshadowingLifecycleManager - Central state management for foreshadowing.

This module is the ONLY place where foreshadowing state changes happen.
All other modules must submit events to this manager.

State transitions:
    open -> hinted -> partial -> resolved
    open -> abandoned
    abandoned is terminal (no further transitions)
    resolved is terminal (no further transitions)

Progress auto-calculation:
    open: 0
    hinted: 20 (range: 10-30)
    partial: 50 (range: 40-60)
    resolved: 100
"""
from typing import Any

from services.foreshadowing_repository import ForeshadowingRepository
from services.foreshadowing_matcher import ForeshadowingMatcher


# Valid state transitions
VALID_TRANSITIONS = {
    "open": {"hinted", "partial", "resolved", "abandoned"},
    "hinted": {"partial", "resolved", "abandoned"},
    "partial": {"resolved", "abandoned"},
    "resolved": set(),  # Terminal state
    "abandoned": set(),  # Terminal state
}

# Progress ranges for each status (min, default, max)
PROGRESS_RANGES = {
    "open": (0, 0, 0),
    "hinted": (10, 20, 30),
    "partial": (40, 50, 60),
    "resolved": (100, 100, 100),
    "abandoned": (0, 0, 0),  # Abandoned doesn't have meaningful progress
}


class ForeshadowingLifecycleManager:
    """Central state manager for foreshadowing lifecycle.

    Responsibilities:
    - Enforce valid state transitions
    - Calculate progress based on status
    - Track mention_count and last_mentioned
    - Process batch extraction events

    Does NOT handle:
    - Data persistence (use ForeshadowingRepository)
    - Matching logic (use ForeshadowingMatcher)
    - Context building (use ForeshadowingContextBuilder)
    """

    def __init__(
        self,
        repository: ForeshadowingRepository,
        matcher: ForeshadowingMatcher | None = None,
    ):
        """Initialize the lifecycle manager.

        Args:
            repository: ForeshadowingRepository instance
            matcher: ForeshadowingMatcher instance (optional, for batch processing)
        """
        self._repo = repository
        self._matcher = matcher or ForeshadowingMatcher()

    def create_foreshadowing(self, data: dict[str, Any]) -> dict:
        """Create a new foreshadowing with 'open' status and progress 0.

        Args:
            data: Foreshadowing data (content, planted_chapter, etc.)

        Returns:
            Created foreshadowing item
        """
        data["status"] = "open"
        data["progress"] = 0
        data["mention_count"] = 1
        data["last_mentioned"] = data.get("planted_chapter", 0)
        return self._repo.add(data)

    def advance_status(
        self,
        foreshadowing_id: str,
        new_status: str,
        chapter_number: int | None = None,
        progress_override: int | None = None,
        resolution_reason: str | None = None,
    ) -> dict:
        """Advance foreshadowing to a new status.

        This is the ONLY method that should change foreshadowing status.

        Args:
            foreshadowing_id: ID of the foreshadowing
            new_status: Target status
            chapter_number: Current chapter number (for tracking)
            progress_override: Custom progress value (must be within valid range)
            resolution_reason: Reason for resolution (if resolving)

        Returns:
            Updated foreshadowing item

        Raises:
            ValueError: If transition is invalid or progress is out of range
        """
        item = self._repo.get_by_id(foreshadowing_id)
        if item is None:
            raise ValueError(f"Foreshadowing {foreshadowing_id} not found")

        current_status = item.get("status", "open")

        # Validate transition
        if new_status not in VALID_TRANSITIONS.get(current_status, set()):
            raise ValueError(
                f"Invalid state transition: {current_status} -> {new_status}"
            )

        # Calculate progress
        progress = self._calculate_progress(new_status, progress_override)

        # Build updates
        updates = {
            "status": new_status,
            "progress": progress,
        }

        # Track mentions
        if chapter_number is not None:
            updates["last_mentioned"] = chapter_number
            updates["mention_count"] = item.get("mention_count", 1) + 1

        # Track resolution
        if new_status == "resolved":
            updates["resolved_chapter"] = chapter_number
            if resolution_reason:
                updates["resolution_reason"] = resolution_reason

        return self._repo.update(foreshadowing_id, updates)

    def _calculate_progress(
        self,
        status: str,
        progress_override: int | None = None,
    ) -> int:
        """Calculate progress based on status and optional override.

        Args:
            status: Target status
            progress_override: Custom progress value

        Returns:
            Progress value (0-100)

        Raises:
            ValueError: If progress_override is out of range
        """
        min_val, default_val, max_val = PROGRESS_RANGES.get(status, (0, 0, 0))

        if progress_override is not None:
            if not (min_val <= progress_override <= max_val):
                raise ValueError(
                    f"Progress {progress_override} out of range [{min_val}, {max_val}] "
                    f"for status '{status}'"
                )
            return progress_override

        return default_val

    def get_valid_transitions(self, current_status: str) -> set[str]:
        """Get valid target statuses from current status.

        Args:
            current_status: Current foreshadowing status

        Returns:
            Set of valid target statuses
        """
        return VALID_TRANSITIONS.get(current_status, set())

    def process_chapter_extraction(
        self,
        events: list[dict[str, Any]],
        chapter_number: int,
    ) -> list[dict]:
        """Process batch extraction events from a chapter.

        Each event can be:
        - "new": Create a new foreshadowing
        - "progress": Advance an existing foreshadowing

        Args:
            events: List of extraction events
            chapter_number: Current chapter number

        Returns:
            List of processed foreshadowing items (successful ones only)
        """
        results = []

        for event in events:
            try:
                action = event.get("action", "new")

                if action == "new":
                    item = self._create_from_extraction(event, chapter_number)
                    results.append(item)
                elif action == "progress":
                    item = self._progress_from_extraction(event, chapter_number)
                    results.append(item)
                else:
                    # Unknown action, skip
                    continue

            except Exception:
                # Skip failed extractions, continue with others
                continue

        return results

    def _create_from_extraction(
        self,
        event: dict[str, Any],
        chapter_number: int,
    ) -> dict:
        """Create a new foreshadowing from extraction event."""
        data = {
            "content": event.get("content", ""),
            "type": event.get("type", "mystery"),
            "scale": event.get("scale", "medium"),
            "priority": event.get("priority", "medium"),
            "related_characters": event.get("related_characters", []),
            "planted_chapter": chapter_number,
            "planted_text": event.get("planted_text", ""),
            "target_volume": event.get("target_volume"),
            "target_arc": event.get("target_arc"),
            "target_milestone": event.get("target_milestone"),
            "target_chapter_hint": event.get("target_chapter_hint"),
            "recommend_reason": event.get("recommend_reason", ""),
        }
        return self.create_foreshadowing(data)

    def _progress_from_extraction(
        self,
        event: dict[str, Any],
        chapter_number: int,
    ) -> dict:
        """Progress an existing foreshadowing from extraction event."""
        target_id = event.get("target_id")
        if not target_id:
            raise ValueError("target_id required for progress action")

        new_status = event.get("new_status", "hinted")
        return self.advance_status(
            target_id,
            new_status,
            chapter_number=chapter_number,
        )
