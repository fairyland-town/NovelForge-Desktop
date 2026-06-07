"""小说质量评分体系 — 自动评估章节生成质量。

评估维度：
- 人物一致性：角色行为是否与 CharacterRegistry 一致
- 关系一致性：角色互动是否与 RelationshipRegistry 一致
- 冲突延续性：活跃冲突是否在章节中有体现
- 伏笔回收率：已埋伏笔是否被提及
- 剧情推进率：未来目标是否有推进

用法：
    benchmark = QualityBenchmark(workspace, novel_title)
    report = benchmark.evaluate_chapter(chapter_number, chapter_content)
    print(report.summary())
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import re

from state.state_manager import StateManager

logger = logging.getLogger(__name__)


def _extract_keywords(text: str) -> list[str]:
    """从文本中提取关键词（支持中英文）。

    - 英文：按空格分词，取长度>=3的词
    - 中文：取长度>=2的连续中文字符子串
    """
    keywords = []
    # 英文单词
    english_words = re.findall(r'[a-zA-Z]{3,}', text)
    keywords.extend(english_words)
    # 中文字符子串（2-4字）
    chinese_chunks = re.findall(r'[一-鿿]{2,4}', text)
    keywords.extend(chinese_chunks)
    return keywords


@dataclass
class DimensionScore:
    """单维度评分。"""
    name: str
    score: float  # 0-10
    details: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)


@dataclass
class QualityReport:
    """质量评分报告。"""
    chapter_number: int
    dimensions: list[DimensionScore] = field(default_factory=list)

    @property
    def overall_score(self) -> float:
        """综合评分（各维度平均）。"""
        if not self.dimensions:
            return 0.0
        return sum(d.score for d in self.dimensions) / len(self.dimensions)

    def summary(self) -> str:
        """输出评分摘要。"""
        lines = [f"【第{self.chapter_number}章质量评分报告】"]
        lines.append(f"综合评分：{self.overall_score:.1f}/10")
        lines.append("")
        for dim in self.dimensions:
            lines.append(f"- {dim.name}：{dim.score:.1f}/10")
            for detail in dim.details:
                lines.append(f"  · {detail}")
            for suggestion in dim.suggestions:
                lines.append(f"  → 建议：{suggestion}")
        return "\n".join(lines)


class QualityBenchmark:
    """小说质量评分工具。"""

    def __init__(self, workspace: str, novel_title: str) -> None:
        self._workspace = workspace
        self._novel_title = novel_title
        self._sm = StateManager(workspace, novel_title)

    def evaluate_chapter(self, chapter_number: int, chapter_content: str) -> QualityReport:
        """评估单章内容质量。

        Args:
            chapter_number: 章节号。
            chapter_content: 章节正文。

        Returns:
            QualityReport 评分报告。
        """
        report = QualityReport(chapter_number=chapter_number)

        # 评估各维度
        report.dimensions.append(self._evaluate_character_consistency(chapter_content))
        report.dimensions.append(self._evaluate_relationship_consistency(chapter_content))
        report.dimensions.append(self._evaluate_conflict_continuity(chapter_content))
        report.dimensions.append(self._evaluate_foreshadowing(chapter_content))
        report.dimensions.append(self._evaluate_plot_progress(chapter_content))

        return report

    def _evaluate_character_consistency(self, content: str) -> DimensionScore:
        """评估人物一致性：角色行为是否与 CharacterRegistry 一致。"""
        score = 7.0  # 默认基础分
        details = []
        suggestions = []

        try:
            char_registry = self._sm.get_character_registry()
            all_chars = char_registry.get_all()

            # 检查内容中出现的角色是否在 Registry 中
            mentioned_chars = []
            for name, state in all_chars.items():
                if name in content:
                    mentioned_chars.append(name)
                    # 检查角色状态一致性
                    if state.status == "dead" and f"{name}活" in content:
                        score -= 2.0
                        details.append(f"角色{name}已死亡但被描述为存活")
                    if state.location and state.location in content:
                        score += 0.5
                        details.append(f"角色{name}位置与 Registry 一致")

            if mentioned_chars:
                details.append(f"本章出场角色：{', '.join(mentioned_chars)}")
            else:
                suggestions.append("本章无已注册角色出场，考虑是否需要更新角色状态")

        except Exception as exc:
            logger.debug("评估人物一致性失败: %s", exc)

        return DimensionScore(
            name="人物一致性",
            score=max(0, min(10, score)),
            details=details,
            suggestions=suggestions,
        )

    def _evaluate_relationship_consistency(self, content: str) -> DimensionScore:
        """评估关系一致性：角色互动是否与 RelationshipRegistry 一致。"""
        score = 7.0
        details = []
        suggestions = []

        try:
            rel_registry = self._sm.get_relationship_registry()
            # 检查内容中出现的角色关系
            all_chars = self._sm.get_character_registry().get_all()
            mentioned = [name for name in all_chars if name in content]

            if len(mentioned) >= 2:
                # 检查关系是否存在
                for i, name1 in enumerate(mentioned):
                    for name2 in mentioned[i+1:]:
                        relations = rel_registry.get_relations_for(name1)
                        has_relation = any(
                            r["source"] == name2 or r["target"] == name2
                            for r in relations
                        )
                        if has_relation:
                            score += 1.0
                            details.append(f"{name1}↔{name2} 关系已记录")
                        else:
                            suggestions.append(f"{name1}↔{name2} 无关系记录，考虑是否需要补充")

        except Exception as exc:
            logger.debug("评估关系一致性失败: %s", exc)

        return DimensionScore(
            name="关系一致性",
            score=max(0, min(10, score)),
            details=details,
            suggestions=suggestions,
        )

    def _evaluate_conflict_continuity(self, content: str) -> DimensionScore:
        """评估冲突延续性：活跃冲突是否在章节中有体现。"""
        score = 7.0
        details = []
        suggestions = []

        try:
            story_registry = self._sm.get_story_registry()
            active_conflicts = story_registry.get_active_conflicts()

            if not active_conflicts:
                details.append("无活跃冲突")
                return DimensionScore(name="冲突延续性", score=7.0, details=details)

            mentioned_conflicts = 0
            for conflict in active_conflicts:
                desc = conflict.get("description", "")
                # 提取关键词：按空格分词（英文）+ 连续中文字符
                keywords = _extract_keywords(desc)
                if any(kw in content for kw in keywords[:5]):
                    mentioned_conflicts += 1
                    details.append(f"冲突「{desc[:20]}...」在本章有体现")

            if mentioned_conflicts > 0:
                score = 7.0 + mentioned_conflicts * 1.0
            else:
                score = 4.0
                suggestions.append("本章未体现任何活跃冲突，考虑是否需要推进冲突")

        except Exception as exc:
            logger.debug("评估冲突延续性失败: %s", exc)

        return DimensionScore(
            name="冲突延续性",
            score=max(0, min(10, score)),
            details=details,
            suggestions=suggestions,
        )

    def _evaluate_foreshadowing(self, content: str) -> DimensionScore:
        """评估伏笔回收率：已埋伏笔是否被提及。"""
        score = 7.0
        details = []
        suggestions = []

        try:
            from services.foreshadowing_service import get_foreshadowing_service
            fs_service = get_foreshadowing_service(self._workspace, self._novel_title)
            open_items = fs_service.get_open_items()

            if not open_items:
                details.append("无未解决伏笔")
                return DimensionScore(name="伏笔回收率", score=7.0, details=details)

            mentioned = 0
            for item in open_items[:10]:  # 只检查最新的10个
                desc = item.get("content", "")
                keywords = _extract_keywords(desc)
                if any(kw in content for kw in keywords[:5]):
                    mentioned += 1

            if mentioned > 0:
                score = 7.0 + mentioned * 0.5
                details.append(f"本章提及 {mentioned} 个伏笔")
            else:
                suggestions.append("本章未提及任何伏笔，考虑是否需要推进")

        except Exception as exc:
            logger.debug("评估伏笔回收率失败: %s", exc)

        return DimensionScore(
            name="伏笔回收率",
            score=max(0, min(10, score)),
            details=details,
            suggestions=suggestions,
        )

    def _evaluate_plot_progress(self, content: str) -> DimensionScore:
        """评估剧情推进率：未来目标是否有推进。"""
        score = 7.0
        details = []
        suggestions = []

        try:
            story_registry = self._sm.get_story_registry()
            future_targets = story_registry.get_future_targets()

            if not future_targets:
                details.append("无未来目标")
                return DimensionScore(name="剧情推进率", score=7.0, details=details)

            for target in future_targets:
                desc = target.get("target", "")
                keywords = _extract_keywords(desc)
                if any(kw in content for kw in keywords[:5]):
                    score += 1.0
                    details.append(f"目标「{desc[:20]}...」有推进")

        except Exception as exc:
            logger.debug("评估剧情推进率失败: %s", exc)

        return DimensionScore(
            name="剧情推进率",
            score=max(0, min(10, score)),
            details=details,
            suggestions=suggestions,
        )
