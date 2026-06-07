"""StoryHandler — 监听 MetadataExtracted，更新 StoryRegistry。

流程：
1. 接收 MetadataExtracted 事件
2. 创建 StateManager
3. 从 extraction.story_changes 中提取冲突、戏剧问题、未来目标
4. 调用 StoryRegistry 的 add_conflict()、add_dramatic_question() 等
"""

from __future__ import annotations

import logging

from events.schemas import MetadataExtracted
from state.state_manager import StateManager

logger = logging.getLogger(__name__)


class StoryHandler:
    """MetadataExtracted → StoryRegistry。

    用法：
        handler = StoryHandler()
        event_bus.subscribe(MetadataExtracted, handler)
    """

    def __call__(self, event: MetadataExtracted) -> None:
        """处理 MetadataExtracted 事件。"""
        try:
            self._handle(event)
        except Exception:
            logger.exception(
                "StoryHandler: 处理章节 %d 时异常",
                event.chapter_number,
            )

    def _handle(self, event: MetadataExtracted) -> None:
        """实际处理逻辑。"""
        story_changes = event.extraction.story_changes
        if story_changes is None:
            return

        sm = StateManager(event.workspace, event.novel_title)
        story_registry = sm.get_story_registry()

        # 添加新冲突（支持结构化数据）
        for conflict in story_changes.new_conflicts:
            if hasattr(conflict, 'description'):
                # ConflictExtraction 对象
                desc = conflict.description
                chars = conflict.related_characters
                locs = conflict.related_locations
            else:
                # dict 兼容
                desc = conflict.get("description", conflict.get("desc", ""))
                chars = conflict.get("related_characters", [])
                locs = conflict.get("related_locations", [])
            if desc:
                story_registry.add_conflict(
                    desc, event.chapter_number,
                    related_characters=chars,
                    related_locations=locs,
                )

        # 解决冲突
        for conflict in story_changes.resolved_conflicts:
            conflict_id = conflict.get("id", "")
            if conflict_id:
                story_registry.resolve_conflict(conflict_id, event.chapter_number)

        # 添加戏剧问题
        for dq in story_changes.new_dramatic_questions:
            question = dq.get("question", dq.get("q", ""))
            if question:
                story_registry.add_dramatic_question(question, event.chapter_number)

        # 添加未来目标
        for ft in story_changes.new_future_targets:
            target = ft.get("target", "")
            if target:
                story_registry.add_future_target(target, event.chapter_number)

        logger.info(
            "StoryHandler: 章节 %d 更新完成",
            event.chapter_number,
        )
