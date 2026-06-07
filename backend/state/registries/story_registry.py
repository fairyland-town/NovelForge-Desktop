"""故事注册表 — 运行时故事状态层。

追踪活跃冲突、已解决冲突、戏剧问题、未来目标。
与 StoryArc（规划层）互补，不替代。

设计约束：
- ADR-013: 只存事实，不存推理结果
- ADR-014: 每条记录包含 chapter_number 和 source

存储：通过 StorageDriver 持久化到 registries/story_registry.json
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from data.storage_driver import StorageDriver

logger = logging.getLogger(__name__)

_STORAGE_KEY = "story_registry"


class StoryRegistry:
    """运行时故事状态注册表。

    用法：
        registry = StoryRegistry(storage, workspace, novel_title)
        registry.add_conflict("魔道入侵", chapter_number=10)
        registry.resolve_conflict(conflict_id, chapter_number=50)
        active = registry.get_active_conflicts()
    """

    def __init__(self, storage: StorageDriver, workspace: str, novel_title: str) -> None:
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        """加载数据，懒加载模式。"""
        if self._data is None:
            loaded = self._storage.load(
                _STORAGE_KEY, self._workspace, self._novel_title
            )
            self._data = loaded if loaded is not None else {
                "active_conflicts": [],
                "resolved_conflicts": [],
                "dramatic_questions": [],
                "future_targets": [],
            }
        return self._data

    def _save(self) -> None:
        """持久化到 StorageDriver。"""
        self._storage.save(
            _STORAGE_KEY, self._data, self._workspace, self._novel_title
        )

    # ── 冲突管理 ──────────────────────────────────────────

    def add_conflict(
        self,
        description: str,
        chapter_number: int,
        source: str = "metadata_extraction",
        related_characters: list[str] | None = None,
        related_locations: list[str] | None = None,
    ) -> dict[str, Any]:
        """添加活跃冲突。

        Args:
            description: 冲突描述（事实性描述，必须包含相关角色名）。
            chapter_number: 来源章节号。
            source: 变更来源。
            related_characters: 涉及的角色名列表。
            related_locations: 涉及的地点列表。

        Returns:
            创建的冲突记录。
        """
        data = self._load()
        conflict = {
            "id": str(uuid.uuid4()),
            "description": description,
            "chapter_number": chapter_number,
            "source": source,
            "related_characters": related_characters or [],
            "related_locations": related_locations or [],
        }
        data["active_conflicts"].append(conflict)
        self._save()
        logger.info("StoryRegistry: 添加冲突 '%s' (章节 %d)", description, chapter_number)
        return conflict

    def resolve_conflict(self, conflict_id: str, chapter_number: int) -> bool:
        """解决冲突（从活跃移到已解决）。

        Args:
            conflict_id: 冲突 ID。
            chapter_number: 解决章节号。

        Returns:
            True 表示成功，False 表示未找到。
        """
        data = self._load()
        for i, c in enumerate(data["active_conflicts"]):
            if c["id"] == conflict_id:
                conflict = data["active_conflicts"].pop(i)
                conflict["resolved_chapter"] = chapter_number
                data["resolved_conflicts"].append(conflict)
                self._save()
                logger.info("StoryRegistry: 解决冲突 '%s' (章节 %d)", conflict["description"], chapter_number)
                return True
        logger.warning("StoryRegistry: 未找到冲突 %s", conflict_id)
        return False

    def get_active_conflicts(self) -> list[dict[str, Any]]:
        """获取所有活跃冲突。"""
        return self._load()["active_conflicts"]

    def get_resolved_conflicts(self) -> list[dict[str, Any]]:
        """获取所有已解决冲突。"""
        return self._load()["resolved_conflicts"]

    # ── 戏剧问题 ──────────────────────────────────────────

    def add_dramatic_question(self, question: str, chapter_number: int, source: str = "metadata_extraction") -> dict[str, Any]:
        """添加戏剧问题。

        Args:
            question: 问题描述（事实性描述）。
            chapter_number: 来源章节号。
            source: 变更来源。

        Returns:
            创建的戏剧问题记录。
        """
        data = self._load()
        dq = {
            "id": str(uuid.uuid4()),
            "question": question,
            "chapter_number": chapter_number,
            "source": source,
        }
        data["dramatic_questions"].append(dq)
        self._save()
        logger.info("StoryRegistry: 添加戏剧问题 '%s' (章节 %d)", question, chapter_number)
        return dq

    def resolve_dramatic_question(self, question_id: str, chapter_number: int) -> bool:
        """解决戏剧问题（移除）。

        Args:
            question_id: 问题 ID。
            chapter_number: 解决章节号。

        Returns:
            True 表示成功，False 表示未找到。
        """
        data = self._load()
        for i, dq in enumerate(data["dramatic_questions"]):
            if dq["id"] == question_id:
                removed = data["dramatic_questions"].pop(i)
                self._save()
                logger.info("StoryRegistry: 解决戏剧问题 '%s' (章节 %d)", removed["question"], chapter_number)
                return True
        logger.warning("StoryRegistry: 未找到戏剧问题 %s", question_id)
        return False

    def get_dramatic_questions(self) -> list[dict[str, Any]]:
        """获取所有未解决的戏剧问题。"""
        return self._load()["dramatic_questions"]

    # ── 未来目标 ──────────────────────────────────────────

    def add_future_target(self, target: str, chapter_number: int, source: str = "metadata_extraction") -> dict[str, Any]:
        """添加未来目标。

        Args:
            target: 目标描述（事实性描述）。
            chapter_number: 来源章节号。
            source: 变更来源。

        Returns:
            创建的未来目标记录。
        """
        data = self._load()
        ft = {
            "id": str(uuid.uuid4()),
            "target": target,
            "chapter_number": chapter_number,
            "source": source,
        }
        data["future_targets"].append(ft)
        self._save()
        logger.info("StoryRegistry: 添加未来目标 '%s' (章节 %d)", target, chapter_number)
        return ft

    def remove_future_target(self, target_id: str) -> bool:
        """移除未来目标。

        Args:
            target_id: 目标 ID。

        Returns:
            True 表示成功，False 表示未找到。
        """
        data = self._load()
        for i, ft in enumerate(data["future_targets"]):
            if ft["id"] == target_id:
                removed = data["future_targets"].pop(i)
                self._save()
                logger.info("StoryRegistry: 移除未来目标 '%s'", removed["target"])
                return True
        return False

    def get_future_targets(self) -> list[dict[str, Any]]:
        """获取所有未来目标。"""
        return self._load()["future_targets"]

    # ── Prompt 注入 ──────────────────────────────────────────

    def build_context_for_chapter(
        self,
        max_chars: int = 1500,
        max_conflicts: int = 5,
        max_questions: int = 3,
        max_targets: int = 3,
        character_names: list[str] | None = None,
        location_names: list[str] | None = None,
        current_chapter: int = 0,
    ) -> str:
        """构建故事状态上下文，用于注入到章节生成 prompt。

        使用相关性评分引擎选择最相关的 Top N 数据，而非简单取最新的。

        输出格式：
        【当前核心冲突】
        - 冲突描述（第X章）

        【当前戏剧问题】
        - 问题描述（第X章）

        【未来剧情目标】
        - 目标描述（第X章）

        Args:
            max_chars: 最大字符数限制。
            max_conflicts: 最大冲突数（默认5）。
            max_questions: 最大戏剧问题数（默认3）。
            max_targets: 最大未来目标数（默认3）。
            character_names: 当前出场角色名（用于相关性评分）。
            location_names: 当前场景地点（用于相关性评分）。
            current_chapter: 当前章节号（用于最近章节加权）。

        Returns:
            格式化的故事状态上下文字符串。无数据时返回空字符串。
        """
        from services.story_relevance import select_relevant_items

        data = self._load()
        all_conflicts = data.get("active_conflicts", [])
        all_questions = data.get("dramatic_questions", [])
        all_targets = data.get("future_targets", [])

        # 使用相关性引擎选择 Top N
        active_conflicts = select_relevant_items(
            all_conflicts, "conflict", character_names, location_names, current_chapter, max_conflicts
        )
        dramatic_questions = select_relevant_items(
            all_questions, "question", character_names, location_names, current_chapter, max_questions
        )
        future_targets = select_relevant_items(
            all_targets, "target", character_names, location_names, current_chapter, max_targets
        )

        if not active_conflicts and not dramatic_questions and not future_targets:
            return ""

        lines = ["【故事当前状态】"]
        lines.append("以下是当前故事的活跃冲突、未解决问题和未来目标，撰写时必须保持一致：")
        lines.append("")

        char_count = sum(len(line) for line in lines)

        # 活跃冲突
        if active_conflicts:
            lines.append("【当前核心冲突】")
            for c in active_conflicts:
                desc = c.get("description", "")
                ch = c.get("chapter_number", "?")
                line = f"- {desc}（第{ch}章）"
                if char_count + len(line) > max_chars:
                    lines.append(f"...（还有 {len(active_conflicts)} 个冲突未显示）")
                    break
                lines.append(line)
                char_count += len(line)
            lines.append("")

        # 戏剧问题
        if dramatic_questions:
            lines.append("【当前戏剧问题】")
            for dq in dramatic_questions:
                question = dq.get("question", "")
                ch = dq.get("chapter_number", "?")
                line = f"- {question}（第{ch}章）"
                if char_count + len(line) > max_chars:
                    lines.append(f"...（还有 {len(dramatic_questions)} 个问题未显示）")
                    break
                lines.append(line)
                char_count += len(line)
            lines.append("")

        # 未来目标
        if future_targets:
            lines.append("【未来剧情目标】")
            for ft in future_targets:
                target = ft.get("target", "")
                ch = ft.get("chapter_number", "?")
                line = f"- {target}（第{ch}章）"
                if char_count + len(line) > max_chars:
                    lines.append(f"...（还有 {len(future_targets)} 个目标未显示）")
                    break
                lines.append(line)
                char_count += len(line)
            lines.append("")

        return "\n".join(lines)
