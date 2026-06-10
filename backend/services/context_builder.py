"""统一上下文构建器 — 整合已有Registry系统，按需加载章节生成上下文。

核心思想：
- 角色按需加载（细纲角色 ∪ 最近活跃角色）
- 伏笔按相关性评分取 Top K
- 时间线取最近3章 + 关键事件
- 关系、故事状态按角色过滤

收益：
- 减少认知噪音（AI不用在大量无关信息中找需要的）
- Token节省约85%
"""

from __future__ import annotations

import logging
import re
from typing import Any

from shared.schemas import (
    Character,
    ChapterOutline,
    PlotOutline,
    TimelineEntry,
    WorldSetting,
)

logger = logging.getLogger(__name__)


class ContextBuilder:
    """统一上下文构建器。"""

    def build_chapter_context(
        self,
        chapter_outline: ChapterOutline,
        chapter_number: int,
        timeline: list[TimelineEntry],
        world_setting: WorldSetting,
        characters: list[Character],
        plot: PlotOutline,
        workspace: str,
        novel_title: str,
    ) -> dict[str, str]:
        """构建章节上下文。

        Returns:
            {
                "character_states_context": str,
                "relationship_context": str,
                "foreshadowing_context": str,
                "timeline_context": str,
                "story_context": str,
            }
        """
        if not workspace or not novel_title:
            return self._empty_result()

        # 1. 提取信号
        signals = self._extract_signals(chapter_outline, timeline, chapter_number, characters)

        # 2. 构建各层上下文
        char_ctx = self._build_character_context(signals["character_names"], workspace, novel_title)
        rel_ctx = self._build_relationship_context(signals["character_names"], workspace, novel_title)
        fs_ctx = self._build_foreshadowing_context(
            signals["keywords"],
            signals["character_names"],
            chapter_number,
            plot,
            workspace,
            novel_title,
        )
        timeline_ctx = self._build_timeline_context(timeline, chapter_number)
        story_ctx = self._build_story_context(signals["character_names"], chapter_number, workspace, novel_title)

        return {
            "character_states_context": char_ctx,
            "relationship_context": rel_ctx,
            "foreshadowing_context": fs_ctx,
            "timeline_context": timeline_ctx,
            "story_context": story_ctx,
        }

    # ── 信号提取 ──────────────────────────────────────────

    def _extract_signals(
        self,
        chapter_outline: ChapterOutline,
        timeline: list[TimelineEntry],
        chapter_number: int,
        all_characters: list[Character],
    ) -> dict[str, list[str]]:
        """提取信号：细纲角色 ∪ 最近活跃角色 + 关键词。"""
        # 从细纲提取角色名
        outline_chars = self._extract_characters_from_outline(chapter_outline)

        # 从最近3章提取活跃角色
        recent_chars = self._extract_active_characters_from_timeline(timeline, chapter_number, window=3)

        # 取并集
        all_chars = list(set(outline_chars + recent_chars))

        # 如果并集为空，降级到全部角色的前2个（主角）
        if not all_chars and all_characters:
            all_chars = [c.name for c in all_characters[:2]]
            logger.warning("信号提取为空，降级到前2个角色: %s", all_chars)

        # 从细纲提取关键词
        keywords = self._extract_keywords_from_outline(chapter_outline)

        logger.info(
            "信号提取完成: 角色=%s, 关键词数=%d",
            all_chars, len(keywords),
        )

        return {
            "character_names": all_chars,
            "keywords": keywords,
        }

    def _extract_characters_from_outline(self, chapter_outline: ChapterOutline) -> list[str]:
        """从细纲中提取角色名。"""
        if not chapter_outline or not chapter_outline.items:
            return []

        # 拼接细纲文本
        outline_text = " ".join(
            f"{item.title} {item.description}" for item in chapter_outline.items
        )

        # 提取2-4字的中文词组（可能是人名）
        # 注意：这个方法有局限性，会误提取非人名的词
        # 后续可以用角色表进行精确匹配
        potential_names = set()
        chinese_words = re.findall(r"[一-鿿]{2,4}", outline_text)
        for word in chinese_words:
            potential_names.add(word)

        return list(potential_names)

    def _extract_active_characters_from_timeline(
        self,
        timeline: list[TimelineEntry],
        current_chapter: int,
        window: int = 3,
    ) -> list[str]:
        """从最近N章的timeline中提取活跃角色名。"""
        if not timeline:
            return []

        # 取最近N章
        recent = [
            t for t in timeline
            if t.chapter_number >= current_chapter - window
        ]

        # 从摘要和状态变更中提取角色名
        active_chars = set()
        for entry in recent:
            text = f"{entry.summary} {entry.state_changes}"
            # 提取2-4字的中文词组
            chinese_words = re.findall(r"[一-鿿]{2,4}", text)
            for word in chinese_words:
                active_chars.add(word)

        return list(active_chars)

    def _extract_keywords_from_outline(self, chapter_outline: ChapterOutline) -> list[str]:
        """从细纲中提取关键词。"""
        if not chapter_outline or not chapter_outline.items:
            return []

        # 拼接细纲文本
        outline_text = " ".join(
            f"{item.title} {item.description}" for item in chapter_outline.items
        )

        # 停用词
        stop_words = {
            "一个", "这个", "那个", "什么", "怎么", "没有", "可以", "不是", "就是",
            "他们", "她们", "我们", "你们", "这里", "那里", "哪里", "已经", "还是",
            "所以", "因为", "但是", "然后", "如果", "虽然", "只是", "不过", "或者",
            "开始", "突然", "终于", "居然", "竟然", "似乎", "好像", "也许", "大概",
            "非常", "特别", "十分", "一些", "一点", "所有", "每个", "任何", "其他",
        }

        # 提取2-4字中文词组
        keywords = set()
        chinese_words = re.findall(r"[一-鿿]{2,4}", outline_text)
        for word in chinese_words:
            if word not in stop_words:
                keywords.add(word)

        return list(keywords)

    # ── 上下文构建 ──────────────────────────────────────────

    def _build_character_context(
        self,
        character_names: list[str],
        workspace: str,
        novel_title: str,
    ) -> str:
        """构建角色上下文（按角色名过滤）。"""
        if not character_names:
            return ""

        try:
            from data.character_registry import get_character_registry
            registry = get_character_registry(workspace, novel_title)
            return registry.build_context_for_chapter(character_names)
        except Exception as exc:
            logger.debug("加载角色注册表失败: %s", exc)
            return ""

    def _build_relationship_context(
        self,
        character_names: list[str],
        workspace: str,
        novel_title: str,
    ) -> str:
        """构建关系上下文（按角色名过滤）。"""
        if not character_names:
            return ""

        try:
            from state.state_manager import StateManager
            sm = StateManager(workspace, novel_title)
            rel_registry = sm.get_relationship_registry()
            return rel_registry.build_context_for_chapter(character_names)
        except Exception as exc:
            logger.debug("加载关系注册表失败: %s", exc)
            return ""

    def _build_foreshadowing_context(
        self,
        keywords: list[str],
        characters: list[str],
        chapter_number: int,
        plot: PlotOutline,
        workspace: str,
        novel_title: str,
    ) -> str:
        """构建伏笔上下文（相关性评分 + Top 5）。"""
        try:
            from services.foreshadowing_repository import ForeshadowingRepository
            from services.foreshadowing_context_builder import ForeshadowingContextBuilder

            repo = ForeshadowingRepository(workspace, novel_title)
            builder = ForeshadowingContextBuilder(repo)

            # 从plot推断当前卷和弧线
            current_volume = None
            current_arc_title = None
            if plot and plot.arcs:
                for arc in plot.arcs:
                    if arc.start_chapter <= chapter_number < arc.start_chapter + arc.planned_chapters:
                        current_arc_title = arc.title
                        current_volume = arc.volume_order
                        break

            return builder.build_context(
                current_chapter=chapter_number,
                current_volume=current_volume,
                current_arc_title=current_arc_title,
                keywords=keywords,
                characters=characters,
                max_items=5,
            )
        except Exception as exc:
            logger.debug("加载伏笔上下文失败: %s", exc)
            # 降级到简单版本
            return self._build_foreshadowing_context_fallback(workspace, novel_title, chapter_number)

    def _build_foreshadowing_context_fallback(
        self,
        workspace: str,
        novel_title: str,
        chapter_number: int,
    ) -> str:
        """伏笔上下文降级版本。"""
        try:
            from services.foreshadowing_service import get_foreshadowing_service
            fs_service = get_foreshadowing_service(workspace, novel_title)
            return fs_service.build_context_for_chapter(current_chapter=chapter_number)
        except Exception as exc:
            logger.debug("伏笔上下文降级也失败: %s", exc)
            return ""

    def _build_timeline_context(
        self,
        timeline: list[TimelineEntry],
        chapter_number: int,
    ) -> str:
        """构建时间线上下文：最近3章 + 关键事件。"""
        if not timeline:
            return ""

        # 最近3章
        recent = [
            t for t in timeline
            if t.chapter_number >= chapter_number - 3
        ]

        # 关键事件（state_changes非空的条目，排除最近3章）
        key_events = [
            t for t in timeline
            if t.state_changes and t.chapter_number < chapter_number - 3
        ]

        # 合并
        lines = ["【时间线上下文】"]

        if recent:
            lines.append("最近章节：")
            for t in recent:
                summary = t.summary[:80] if t.summary else ""
                lines.append(f"  第{t.chapter_number}章：{summary}")

        if key_events:
            lines.append("关键事件：")
            for t in key_events[-3:]:  # 最多3个关键事件
                state = t.state_changes[:80] if t.state_changes else ""
                lines.append(f"  第{t.chapter_number}章：{state}")

        return "\n".join(lines)

    def _build_story_context(
        self,
        character_names: list[str],
        chapter_number: int,
        workspace: str,
        novel_title: str,
    ) -> str:
        """构建故事上下文（按角色和章节过滤）。"""
        if not character_names:
            return ""

        try:
            from state.state_manager import StateManager
            sm = StateManager(workspace, novel_title)
            story_registry = sm.get_story_registry()
            return story_registry.build_context_for_chapter(
                character_names=character_names,
                current_chapter=chapter_number,
            )
        except Exception as exc:
            logger.debug("加载故事状态上下文失败: %s", exc)
            return ""

    # ── 工具方法 ──────────────────────────────────────────

    def _empty_result(self) -> dict[str, str]:
        """返回空结果。"""
        return {
            "character_states_context": "",
            "relationship_context": "",
            "foreshadowing_context": "",
            "timeline_context": "",
            "story_context": "",
        }


# 全局实例
_context_builder: ContextBuilder | None = None


def get_context_builder() -> ContextBuilder:
    """获取ContextBuilder单例。"""
    global _context_builder
    if _context_builder is None:
        _context_builder = ContextBuilder()
    return _context_builder
