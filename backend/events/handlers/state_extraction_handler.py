"""StateExtractionHandler — 监听 ChapterSaved 事件，发布 MetadataExtracted 事件。

流程：
1. 接收 ChapterSaved 事件
2. 调用提取函数从章节内容中提取结构化状态
3. 构建 ChapterStateExtraction
4. 发布 MetadataExtracted 事件

提取函数通过构造函数注入，便于测试和后续替换。
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable

from events.event_bus import EventBus
from events.schemas import (
    CharacterStateChange,
    ChapterSaved,
    ChapterStateExtraction,
    ForeshadowingUpdate,
    MetadataExtracted,
    StoryChanges,
)

logger = logging.getLogger(__name__)

# 提取函数类型：接收 (chapter_data, chapter_number) 返回 dict
ExtractionFn = Callable[[dict[str, Any], int], dict[str, Any]]


def default_extraction_fn(chapter_data: dict[str, Any], chapter_number: int) -> dict[str, Any]:
    """默认提取函数（空实现，待替换为 GenerationService.extract_chapter_metadata）。

    返回与 _do_extraction 兼容的 raw dict 格式。
    """
    logger.warning("使用默认空提取函数，请注入实际的提取逻辑")
    return {
        "character_changes": [],
        "foreshadowing_updates": [],
    }


def _build_character_changes(raw: list[dict[str, Any]]) -> list[CharacterStateChange]:
    """从 raw dict 列表构建 CharacterStateChange 列表。"""
    changes = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        changes.append(CharacterStateChange(
            name=item.get("name", ""),
            current_level=item.get("current_level", ""),
            status=item.get("status", "alive"),
            location=item.get("location", ""),
            key_items=item.get("key_items", []),
            relationships=item.get("relationships", {}),
            significant_events=item.get("significant_events", []),
        ))
    return changes


def _build_foreshadowing_updates(raw: list[dict[str, Any]]) -> list[ForeshadowingUpdate]:
    """从 raw dict 列表构建 ForeshadowingUpdate 列表。"""
    updates = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        updates.append(ForeshadowingUpdate(
            description=item.get("description", ""),
            status=item.get("status", "planted"),
            scale=item.get("scale", "small"),
            priority=item.get("priority", "medium"),
            related_characters=item.get("related_characters", []),
            target_volume=item.get("target_volume"),
            target_arc=item.get("target_arc"),
            target_milestone=item.get("target_milestone"),
            target_chapter_hint=item.get("target_chapter_hint"),
            recommend_reason=item.get("recommend_reason"),
        ))
    return updates


def _build_story_changes(raw: dict[str, Any] | None) -> StoryChanges | None:
    """从 raw dict 构建 StoryChanges。"""
    if raw is None:
        return None
    return StoryChanges(
        new_conflicts=raw.get("new_conflicts", []),
        resolved_conflicts=raw.get("resolved_conflicts", []),
        new_dramatic_questions=raw.get("new_dramatic_questions", []),
        new_future_targets=raw.get("new_future_targets", []),
    )


class StateExtractionHandler:
    """ChapterSaved → MetadataExtracted 的事件处理器。

    用法：
        handler = StateExtractionHandler(event_bus, extraction_fn=my_extract)
        event_bus.subscribe(ChapterSaved, handler)

    extraction_fn 签名：fn(chapter_data: dict, chapter_number: int) -> dict
    返回格式与 _do_extraction 兼容：
    {
        "character_changes": [...],
        "foreshadowing_updates": [...],
        "story_changes": {...}  # 可选
    }
    """

    def __init__(
        self,
        event_bus: EventBus,
        extraction_fn: ExtractionFn | None = None,
    ) -> None:
        self._event_bus = event_bus
        self._extraction_fn = extraction_fn or default_extraction_fn

    def __call__(self, event: ChapterSaved) -> None:
        """处理 ChapterSaved 事件。"""
        try:
            self._handle(event)
        except Exception:
            logger.exception(
                "StateExtractionHandler: 处理章节 %d 时异常",
                event.chapter_number,
            )

    def _handle(self, event: ChapterSaved) -> None:
        """实际处理逻辑。"""
        logger.info(
            "StateExtractionHandler: 提取章节 %d 状态 (workspace=%s, novel=%s)",
            event.chapter_number,
            event.workspace,
            event.novel_title,
        )

        # 调用提取函数
        raw = self._extraction_fn(event.chapter_data, event.chapter_number)

        # 构建 ChapterStateExtraction
        extraction = ChapterStateExtraction(
            character_changes=_build_character_changes(
                raw.get("character_changes", [])
            ),
            foreshadowing_updates=_build_foreshadowing_updates(
                raw.get("foreshadowing_updates", [])
            ),
            story_changes=_build_story_changes(
                raw.get("story_changes")
            ),
        )

        # 发布 MetadataExtracted 事件
        metadata_event = MetadataExtracted(
            workspace=event.workspace,
            novel_title=event.novel_title,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
            chapter_number=event.chapter_number,
            extraction=extraction,
        )
        self._event_bus.publish(metadata_event)

        logger.info(
            "StateExtractionHandler: 章节 %d 提取完成 (%d 角色变化, %d 伏笔更新)",
            event.chapter_number,
            len(extraction.character_changes),
            len(extraction.foreshadowing_updates),
        )
