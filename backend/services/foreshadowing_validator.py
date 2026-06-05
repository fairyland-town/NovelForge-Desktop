"""ForeshadowingValidator - Post-generation verification.

This module verifies foreshadowing status after chapter generation.
It checks which foreshadowings were advanced, resolved, or forgotten.

Responsibilities:
- Analyze chapter content for foreshadowing mentions
- Update last_mentioned and mention_count
- Report advanced/resolved/unchanged foreshadowings

Does NOT handle:
- State transitions (use ForeshadowingLifecycleManager)
- Data persistence (use ForeshadowingRepository)
- Matching logic (use ForeshadowingMatcher)
"""
from typing import Any

from services.foreshadowing_repository import ForeshadowingRepository
from services.foreshadowing_matcher import ForeshadowingMatcher


class ForeshadowingValidator:
    """Post-generation foreshadowing verifier.

    After a chapter is generated, this validator:
    1. Checks which open foreshadowings are mentioned in the chapter
    2. Updates last_mentioned and mention_count for mentioned ones
    3. Reports which foreshadowings were advanced, resolved, or unchanged
    """

    def __init__(
        self,
        repository: ForeshadowingRepository,
        matcher: ForeshadowingMatcher | None = None,
    ):
        """Initialize the validator.

        Args:
            repository: ForeshadowingRepository instance
            matcher: ForeshadowingMatcher instance (optional, for matching)
        """
        self._repo = repository
        self._matcher = matcher or ForeshadowingMatcher()

    def verify_chapter(
        self,
        chapter_content: str,
        chapter_number: int,
        related_characters: list[str] | None = None,
        resolved_foreshadowing_ids: list[str] | None = None,
    ) -> dict[str, list[dict]]:
        """Verify foreshadowing status after chapter generation.

        Args:
            chapter_content: Generated chapter content
            chapter_number: Chapter number
            related_characters: Characters in this chapter
            resolved_foreshadowing_ids: IDs of foreshadowings resolved in this chapter

        Returns:
            Dict with:
            - advanced: Foreshadowings that were mentioned/progressed
            - resolved: Foreshadowings that were resolved
            - unchanged: Foreshadowings that were not mentioned
        """
        open_items = self._repo.get_open()
        mentioned_ids = set()
        advanced = []
        resolved = []
        unchanged = []

        # Check for resolved foreshadowings
        if resolved_foreshadowing_ids:
            for fs_id in resolved_foreshadowing_ids:
                item = self._repo.get_by_id(fs_id)
                if item:
                    self._update_mention(item, chapter_number)
                    resolved.append({
                        "id": fs_id,
                        "content": item.get("content", ""),
                        "action": "resolved",
                    })
                    mentioned_ids.add(fs_id)

        # Check for mentioned foreshadowings
        for item in open_items:
            if item["id"] in mentioned_ids:
                continue

            if self._is_mentioned_in_chapter(
                item, chapter_content, related_characters or []
            ):
                self._update_mention(item, chapter_number)
                advanced.append({
                    "id": item["id"],
                    "content": item.get("content", ""),
                    "action": "mentioned",
                })
                mentioned_ids.add(item["id"])
            else:
                unchanged.append({
                    "id": item["id"],
                    "content": item.get("content", ""),
                    "action": "unchanged",
                })

        return {
            "advanced": advanced,
            "resolved": resolved,
            "unchanged": unchanged,
        }

    def _is_mentioned_in_chapter(
        self,
        foreshadowing: dict[str, Any],
        chapter_content: str,
        related_characters: list[str],
    ) -> bool:
        """Check if a foreshadowing is mentioned in the chapter.

        Uses keyword matching and character overlap.
        """
        content = foreshadowing.get("content", "")
        fs_characters = foreshadowing.get("related_characters", [])

        # Check keyword overlap
        keyword_score = self._matcher.calculate_keyword_score(
            content, chapter_content
        )

        # Check character overlap
        character_score = self._matcher.calculate_character_score(
            fs_characters, related_characters
        )

        # Consider mentioned if either score is high enough
        return keyword_score > 0.2 or character_score > 0.3

    def _update_mention(
        self,
        foreshadowing: dict[str, Any],
        chapter_number: int,
    ) -> None:
        """Update last_mentioned and mention_count."""
        self._repo.update(foreshadowing["id"], {
            "last_mentioned": chapter_number,
            "mention_count": foreshadowing.get("mention_count", 1) + 1,
        })
