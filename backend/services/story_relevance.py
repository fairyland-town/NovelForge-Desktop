"""Story Relevance Engine — 解决 Registry 数据越多越失效的问题。

核心问题：
- 22 个冲突全部进入匹配池
- 真正相关冲突无法排到前面
- 关键词匹配被稀释

解决方案：
- 根据当前上下文（大纲、章节内容、角色名）对每个冲突/目标/问题打分
- 只注入 Top N 最相关的数据

评分维度：
1. 人物名匹配（权重 40%）
2. 地点匹配（权重 20%）
3. 关键词匹配（权重 30%）
4. 最近章节加权（权重 10%）

用法：
    scorer = RelevanceScorer()
    scored = scorer.score_and_sort(conflicts, context)
    top_5 = scored[:5]
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ScoredItem:
    """带分数的数据项。"""
    item: dict[str, Any]
    score: float
    match_details: dict[str, float]


class RelevanceScorer:
    """相关性评分器。"""

    # 权重配置
    WEIGHT_CHARACTERS = 0.40
    WEIGHT_LOCATIONS = 0.20
    WEIGHT_KEYWORDS = 0.30
    WEIGHT_RECENCY = 0.10

    def __init__(
        self,
        character_names: list[str] | None = None,
        location_names: list[str] | None = None,
        current_chapter: int = 0,
    ) -> None:
        """
        Args:
            character_names: 当前出场角色名列表。
            location_names: 当前场景地点列表。
            current_chapter: 当前章节号（用于最近章节加权）。
        """
        self._characters = set(character_names or [])
        self._locations = set(location_names or [])
        self._current_chapter = current_chapter

    def score_conflict(self, conflict: dict[str, Any]) -> ScoredItem:
        """对单个冲突评分。

        优先使用 related_characters/related_locations 字段（结构化数据），
        降级到 description 文本匹配。

        Args:
            conflict: 冲突数据，包含 description、related_characters、related_locations 等字段。

        Returns:
            ScoredItem 包含原始数据和分数。
        """
        desc = conflict.get("description", "")
        chapter = conflict.get("chapter_number", 0)

        # 结构化数据优先
        related_chars = conflict.get("related_characters", [])
        related_locs = conflict.get("related_locations", [])

        scores = {
            "characters": self._score_characters_structured(related_chars) if related_chars else self._score_characters(desc),
            "locations": self._score_locations_structured(related_locs) if related_locs else self._score_locations(desc),
            "keywords": self._score_keywords(desc),
            "recency": self._score_recency(chapter),
        }

        total = (
            scores["characters"] * self.WEIGHT_CHARACTERS
            + scores["locations"] * self.WEIGHT_LOCATIONS
            + scores["keywords"] * self.WEIGHT_KEYWORDS
            + scores["recency"] * self.WEIGHT_RECENCY
        )

        return ScoredItem(item=conflict, score=round(total, 3), match_details=scores)

    def score_question(self, question: dict[str, Any]) -> ScoredItem:
        """对单个戏剧问题评分。"""
        text = question.get("question", "")
        chapter = question.get("chapter_number", 0)

        scores = {
            "characters": self._score_characters(text),
            "locations": self._score_locations(text),
            "keywords": self._score_keywords(text),
            "recency": self._score_recency(chapter),
        }

        total = (
            scores["characters"] * self.WEIGHT_CHARACTERS
            + scores["locations"] * self.WEIGHT_LOCATIONS
            + scores["keywords"] * self.WEIGHT_KEYWORDS
            + scores["recency"] * self.WEIGHT_RECENCY
        )

        return ScoredItem(item=question, score=round(total, 3), match_details=scores)

    def score_target(self, target: dict[str, Any]) -> ScoredItem:
        """对单个未来目标评分。"""
        text = target.get("target", "")
        chapter = target.get("chapter_number", 0)

        scores = {
            "characters": self._score_characters(text),
            "locations": self._score_locations(text),
            "keywords": self._score_keywords(text),
            "recency": self._score_recency(chapter),
        }

        total = (
            scores["characters"] * self.WEIGHT_CHARACTERS
            + scores["locations"] * self.WEIGHT_LOCATIONS
            + scores["keywords"] * self.WEIGHT_KEYWORDS
            + scores["recency"] * self.WEIGHT_RECENCY
        )

        return ScoredItem(item=target, score=round(total, 3), match_details=scores)

    def score_and_sort(
        self, items: list[dict[str, Any]], item_type: str = "conflict"
    ) -> list[ScoredItem]:
        """对列表评分并排序。

        Args:
            items: 数据列表。
            item_type: 数据类型（conflict/question/target）。

        Returns:
            按分数降序排列的 ScoredItem 列表。
        """
        score_fn = {
            "conflict": self.score_conflict,
            "question": self.score_question,
            "target": self.score_target,
        }.get(item_type, self.score_conflict)

        scored = [score_fn(item) for item in items]
        scored.sort(key=lambda s: s.score, reverse=True)
        return scored

    def _score_characters(self, text: str) -> float:
        """人物名匹配评分（0-1），基于文本匹配。"""
        if not self._characters:
            return 0.0

        matched = sum(1 for name in self._characters if name in text)
        return min(matched / max(len(self._characters), 1), 1.0)

    def _score_characters_structured(self, related_characters: list[str]) -> float:
        """人物名匹配评分（0-1），基于结构化数据。"""
        if not self._characters or not related_characters:
            return 0.0

        matched = sum(1 for name in related_characters if name in self._characters)
        return min(matched / max(len(self._characters), 1), 1.0)

    def _score_locations(self, text: str) -> float:
        """地点匹配评分（0-1），基于文本匹配。"""
        if not self._locations:
            return 0.0

        matched = sum(1 for loc in self._locations if loc in text)
        return min(matched / max(len(self._locations), 1), 1.0)

    def _score_locations_structured(self, related_locations: list[str]) -> float:
        """地点匹配评分（0-1），基于结构化数据。"""
        if not self._locations or not related_locations:
            return 0.0

        matched = sum(1 for loc in related_locations if loc in self._locations)
        return min(matched / max(len(self._locations), 1), 1.0)

    def _score_keywords(self, text: str) -> float:
        """关键词匹配评分（0-1）。

        提取文本中的关键词（2-4字中文子串），与角色名和地点名交叉匹配。
        """
        if not text:
            return 0.0

        # 提取关键词
        keywords = set(re.findall(r'[一-鿿]{2,4}', text))
        if not keywords:
            return 0.0

        # 与角色名和地点名交叉
        all_names = self._characters | self._locations
        if not all_names:
            return 0.0

        matched = sum(1 for kw in keywords if any(name in kw or kw in name for name in all_names))
        return min(matched / max(len(all_names), 1), 1.0)

    def _score_recency(self, chapter_number: int) -> float:
        """最近章节加权（0-1）。

        越接近当前章节，分数越高。
        """
        if self._current_chapter <= 0 or chapter_number <= 0:
            return 0.5  # 无章节信息时给中等分

        diff = abs(self._current_chapter - chapter_number)
        # 差距越小分数越高，最大差距100章
        return max(0, 1.0 - diff / 100.0)


def select_relevant_items(
    items: list[dict[str, Any]],
    item_type: str,
    character_names: list[str] | None = None,
    location_names: list[str] | None = None,
    current_chapter: int = 0,
    max_items: int = 5,
) -> list[dict[str, Any]]:
    """选择最相关的 Top N 数据项。

    这是主要的对外接口。

    Args:
        items: 原始数据列表。
        item_type: 数据类型（conflict/question/target）。
        character_names: 当前出场角色名。
        location_names: 当前场景地点。
        current_chapter: 当前章节号。
        max_items: 最大返回数量。

    Returns:
        按相关性排序的 Top N 数据项。
    """
    if not items:
        return []

    if len(items) <= max_items:
        return items

    scorer = RelevanceScorer(
        character_names=character_names,
        location_names=location_names,
        current_chapter=current_chapter,
    )
    scored = scorer.score_and_sort(items, item_type)
    return [s.item for s in scored[:max_items]]
