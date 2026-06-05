"""ForeshadowingContextBuilder - Context-driven foreshadowing injection.

This module builds the foreshadowing context for chapter generation.
It filters and ranks foreshadowings based on current context (volume, arc, keywords).

Responsibilities:
- Filter foreshadowings by relevance to current context
- Score and rank foreshadowings
- Build formatted context string for injection

Does NOT handle:
- State transitions (use ForeshadowingLifecycleManager)
- Data persistence (use ForeshadowingRepository)
- Matching logic (use ForeshadowingMatcher)
"""
from typing import Any

from services.foreshadowing_repository import ForeshadowingRepository
from services.foreshadowing_matcher import ForeshadowingMatcher


class ForeshadowingContextBuilder:
    """Builds foreshadowing context for chapter generation.

    The builder filters foreshadowings by:
    - Keyword relevance (from chapter outline)
    - Character overlap (from chapter context)
    - Volume/arc targeting (from foreshadowing metadata)
    - Priority and progress (from foreshadowing state)
    """

    def __init__(
        self,
        repository: ForeshadowingRepository,
        matcher: ForeshadowingMatcher | None = None,
        min_relevance_score: float = 0.1,
    ):
        """Initialize the context builder.

        Args:
            repository: ForeshadowingRepository instance
            matcher: ForeshadowingMatcher instance (optional, for scoring)
            min_relevance_score: Minimum relevance score to include foreshadowing
        """
        self._repo = repository
        self._matcher = matcher or ForeshadowingMatcher()
        self._min_relevance_score = min_relevance_score

    def build_context(
        self,
        current_chapter: int,
        current_volume: int | None = None,
        current_arc_title: str | None = None,
        keywords: list[str] | None = None,
        characters: list[str] | None = None,
        max_items: int = 5,
        max_chars: int = 800,
    ) -> str:
        """Build foreshadowing context for chapter generation.

        Args:
            current_chapter: Current chapter number
            current_volume: Current volume number (optional)
            current_arc_title: Current arc title (optional)
            keywords: Keywords from chapter outline (optional)
            characters: Characters in current chapter (optional)
            max_items: Maximum number of foreshadowings to include
            max_chars: Maximum character count for the context

        Returns:
            Formatted context string for injection into prompt
        """
        # Get all open foreshadowings
        open_items = self._repo.get_open()
        if not open_items:
            return ""

        # Score each foreshadowing
        scored_items = []
        for item in open_items:
            score = self._calculate_relevance_score(
                item,
                current_chapter=current_chapter,
                current_volume=current_volume,
                current_arc_title=current_arc_title,
                keywords=keywords or [],
                characters=characters or [],
            )
            scored_items.append((score, item))

        # Filter by minimum relevance score
        filtered_items = [
            (score, item) for score, item in scored_items
            if score >= self._min_relevance_score
        ]

        # Sort by score (highest first), then by priority
        filtered_items.sort(
            key=lambda x: (
                x[0],
                self._priority_weight(x[1].get("priority", "medium")),
            ),
            reverse=True,
        )

        # Take top N items
        selected_items = [item for _, item in filtered_items[:max_items]]

        # Format context
        return self._format_context(
            selected_items,
            current_chapter=current_chapter,
            max_chars=max_chars,
        )

    def _calculate_relevance_score(
        self,
        item: dict[str, Any],
        current_chapter: int,
        current_volume: int | None,
        current_arc_title: str | None,
        keywords: list[str],
        characters: list[str],
    ) -> float:
        """Calculate relevance score for a foreshadowing item.

        Scoring factors:
        - Keyword overlap (40%)
        - Character overlap (30%)
        - Volume/arc match (20%)
        - Freshness (10%)
        """
        score = 0.0

        # Keyword overlap (40%)
        if keywords:
            item_text = item.get("content", "")
            keyword_score = self._matcher.calculate_keyword_score(
                item_text, " ".join(keywords)
            )
            score += keyword_score * 0.4

        # Character overlap (30%)
        if characters:
            item_characters = item.get("related_characters", [])
            character_score = self._matcher.calculate_character_score(
                item_characters, characters
            )
            score += character_score * 0.3

        # Volume/arc match (20%)
        volume_arc_score = self._calculate_volume_arc_score(
            item, current_volume, current_arc_title
        )
        score += volume_arc_score * 0.2

        # Freshness (10%) - newer foreshadowings score slightly higher
        planted_chapter = item.get("planted_chapter", 0)
        chapters_since = current_chapter - planted_chapter
        freshness_score = max(0, 1.0 - (chapters_since / 100))
        score += freshness_score * 0.1

        return score

    def _calculate_volume_arc_score(
        self,
        item: dict[str, Any],
        current_volume: int | None,
        current_arc_title: str | None,
    ) -> float:
        """Calculate volume/arc relevance score."""
        score = 0.0

        # Volume match
        if current_volume is not None:
            target_volume = item.get("target_volume")
            if target_volume is not None:
                if target_volume == current_volume:
                    score += 0.5
                elif target_volume < current_volume:
                    # Overdue - should be resolved
                    score += 0.3

        # Arc match
        if current_arc_title is not None:
            target_arc = item.get("target_arc")
            if target_arc is not None:
                if target_arc == current_arc_title:
                    score += 0.5

        return score

    def _priority_weight(self, priority: str) -> int:
        """Convert priority string to numeric weight."""
        return {"high": 3, "medium": 2, "low": 1}.get(priority, 2)

    def _format_context(
        self,
        items: list[dict[str, Any]],
        current_chapter: int,
        max_chars: int,
    ) -> str:
        """Format foreshadowings into context string.

        Output format:
        【待推进伏笔】

        1. 内容：...
           当前状态：open
           已揭露：...
           本章建议：...
        """
        if not items:
            return ""

        lines = ["【待推进伏笔】", ""]

        for i, item in enumerate(items, 1):
            # Build item lines
            item_lines = self._format_item(item, i, current_chapter)
            lines.extend(item_lines)
            lines.append("")  # Empty line between items

            # Check character limit
            current_text = "\n".join(lines)
            if len(current_text) > max_chars:
                # Remove last item and stop
                lines = lines[:-(len(item_lines) + 1)]
                break

        return "\n".join(lines).strip()

    def _format_item(
        self,
        item: dict[str, Any],
        index: int,
        current_chapter: int,
    ) -> list[str]:
        """Format a single foreshadowing item."""
        content = item.get("content", "")
        status = item.get("status", "open")
        progress = item.get("progress", 0)
        planted_chapter = item.get("planted_chapter", 0)
        related_chars = item.get("related_characters", [])

        # Status display
        status_display = {
            "open": "未提及",
            "hinted": "已提及",
            "partial": "部分揭露",
            "resolved": "已回收",
            "abandoned": "已废弃",
        }.get(status, status)

        # Build suggestion based on status and progress
        suggestion = self._build_suggestion(item, current_chapter)

        # Format
        lines = [
            f"{index}. 内容：{content}",
            f"   当前状态：{status_display} (进度: {progress}%)",
        ]

        if related_chars:
            lines.append(f"   关联角色：{', '.join(related_chars[:3])}")

        lines.append(f"   埋设章节：第{planted_chapter}章")
        lines.append(f"   本章建议：{suggestion}")

        return lines

    def _build_suggestion(
        self,
        item: dict[str, Any],
        current_chapter: int,
    ) -> str:
        """Build suggestion for how to handle this foreshadowing."""
        status = item.get("status", "open")
        progress = item.get("progress", 0)
        planted_chapter = item.get("planted_chapter", 0)
        chapters_since = current_chapter - planted_chapter

        if status == "open":
            if chapters_since > 30:
                return "长期未提及，建议本章提及或暗示"
            return "可适当提及，埋下伏笔"

        elif status == "hinted":
            return "已提及过，可进一步暗示或揭露部分真相"

        elif status == "partial":
            if progress < 50:
                return "已部分揭露，可继续推进"
            return "接近真相，可考虑本章或近期回收"

        return "维持现状"
