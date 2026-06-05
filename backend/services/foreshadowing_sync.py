"""ForeshadowingSyncService - Synchronize ArcSummary with ForeshadowingRepository.

This module ensures ArcSummary references foreshadowing IDs instead of
maintaining parallel text-based foreshadowing data.

ArcSummary is a READ-ONLY consumer of foreshadowing data.
The ForeshadowingRepository is the single source of truth.

Responsibilities:
- Sync foreshadowing references to ArcSummary
- Query foreshadowings by arc or volume
- Preserve existing ArcSummary data

Does NOT handle:
- State transitions (use ForeshadowingLifecycleManager)
- Data persistence (use ForeshadowingRepository)
- Matching logic (use ForeshadowingMatcher)
"""
from typing import Any

from services.foreshadowing_repository import ForeshadowingRepository


class ForeshadowingSyncService:
    """Synchronizes ArcSummary with ForeshadowingRepository.

    ArcSummary contains:
    - foreshadowing_planted: list of foreshadowing IDs planted in this arc
    - foreshadowing_resolved: list of foreshadowing IDs resolved in this arc

    These are ID references, not text. The actual foreshadowing data
    lives in ForeshadowingRepository.
    """

    def __init__(self, repository: ForeshadowingRepository):
        """Initialize the sync service.

        Args:
            repository: ForeshadowingRepository instance
        """
        self._repo = repository

    def sync_arc_summary(self, arc_summary: dict[str, Any]) -> dict[str, Any]:
        """Sync foreshadowing references to an ArcSummary.

        This method:
        1. Finds all foreshadowings planted in this arc's chapter range
        2. Finds all foreshadowings resolved in this arc's chapter range
        3. Updates the ArcSummary with ID references

        Args:
            arc_summary: ArcSummary data dict

        Returns:
            Updated ArcSummary with foreshadowing references
        """
        start_chapter = arc_summary.get("start_chapter", 0)
        end_chapter = arc_summary.get("end_chapter", 999999)

        # Find planted foreshadowings (planted_chapter in range)
        planted_ids = self._find_planted_in_range(start_chapter, end_chapter)

        # Find resolved foreshadowings (resolved_chapter in range)
        resolved_ids = self._find_resolved_in_range(start_chapter, end_chapter)

        # Update ArcSummary (preserve existing data)
        result = {**arc_summary}
        result["foreshadowing_planted"] = planted_ids
        result["foreshadowing_resolved"] = resolved_ids

        return result

    def _find_planted_in_range(
        self,
        start_chapter: int,
        end_chapter: int,
    ) -> list[str]:
        """Find foreshadowing IDs planted within a chapter range.

        Excludes resolved foreshadowings (they go in foreshadowing_resolved).
        """
        all_items = self._repo.get_all()
        return [
            item["id"]
            for item in all_items
            if start_chapter <= item.get("planted_chapter", 0) <= end_chapter
            and item.get("status") != "resolved"
        ]

    def _find_resolved_in_range(
        self,
        start_chapter: int,
        end_chapter: int,
    ) -> list[str]:
        """Find foreshadowing IDs resolved within a chapter range."""
        all_items = self._repo.get_all()
        return [
            item["id"]
            for item in all_items
            if item.get("status") == "resolved"
            and item.get("resolved_chapter") is not None
            and start_chapter <= item["resolved_chapter"] <= end_chapter
        ]

    def get_foreshadowings_for_arc(
        self,
        arc_title: str | None,
    ) -> list[dict[str, Any]]:
        """Get all foreshadowings targeting a specific arc.

        Args:
            arc_title: Arc title to filter by (None returns all)

        Returns:
            List of foreshadowing items
        """
        all_items = self._repo.get_all()

        if arc_title is None:
            return all_items

        return [
            item for item in all_items
            if item.get("target_arc") == arc_title
        ]

    def get_foreshadowings_for_volume(
        self,
        volume: int,
    ) -> list[dict[str, Any]]:
        """Get all foreshadowings targeting a specific volume.

        Args:
            volume: Volume number to filter by

        Returns:
            List of foreshadowing items
        """
        all_items = self._repo.get_all()
        return [
            item for item in all_items
            if item.get("target_volume") == volume
        ]

    def get_arc_summary_text(
        self,
        arc_title: str,
        start_chapter: int,
        end_chapter: int,
    ) -> str:
        """Generate a text summary of foreshadowings for an arc.

        This is for backward compatibility with systems that expect
        text-based foreshadowing summaries.

        Args:
            arc_title: Arc title
            start_chapter: Arc start chapter
            end_chapter: Arc end chapter

        Returns:
            Text summary of foreshadowings
        """
        # Get planted foreshadowings
        planted = self._find_planted_in_range(start_chapter, end_chapter)
        resolved = self._find_resolved_in_range(start_chapter, end_chapter)

        lines = []

        if planted:
            lines.append("本弧埋下的伏笔：")
            for fs_id in planted:
                item = self._repo.get_by_id(fs_id)
                if item:
                    lines.append(f"- {item.get('content', '')}")

        if resolved:
            lines.append("本弧回收的伏笔：")
            for fs_id in resolved:
                item = self._repo.get_by_id(fs_id)
                if item:
                    lines.append(f"- {item.get('content', '')}")

        return "\n".join(lines) if lines else ""
