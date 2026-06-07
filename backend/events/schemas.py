"""事件 Schema 定义。

所有事件统一继承 BaseEvent。
使用 Pydantic v2 BaseModel。

参见 ADR-012（事件驱动架构）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel


# ── 基础事件 ──────────────────────────────────────────

class BaseEvent(BaseModel):
    """所有事件的基类。

    包含 workspace、novel_title、timestamp 三个公共字段。
    """

    workspace: str
    novel_title: str
    timestamp: str  # ISO format


# ── 章节事件 ──────────────────────────────────────────

class ChapterSaved(BaseEvent):
    """章节保存成功后由 StorageDriver 发布。

    触发条件：save_chapter() 成功后。
    消费者：StateExtractionHandler。
    """

    chapter_number: int
    chapter_data: dict[str, Any]


# ── 元数据事件 ──────────────────────────────────────

@dataclass
class CharacterStateChange:
    """角色状态变化（从章节内容中提取）。"""

    name: str = ""
    current_level: str = ""
    status: str = "alive"
    location: str = ""
    key_items: list[str] = field(default_factory=list)
    relationships: dict[str, str] = field(default_factory=dict)
    significant_events: list[str] = field(default_factory=list)


@dataclass
class ForeshadowingUpdate:
    """伏笔更新（从章节内容中提取）。"""

    description: str = ""
    status: str = "planted"
    scale: str = "small"
    priority: str = "medium"
    related_characters: list[str] = field(default_factory=list)
    target_volume: int | None = None
    target_arc: str | None = None
    target_milestone: int | None = None
    target_chapter_hint: int | None = None
    recommend_reason: str | None = None


@dataclass
class StoryChanges:
    """故事状态变化（从章节内容中提取）。"""

    new_conflicts: list[dict[str, Any]] = field(default_factory=list)
    resolved_conflicts: list[dict[str, Any]] = field(default_factory=list)
    new_dramatic_questions: list[dict[str, Any]] = field(default_factory=list)
    new_future_targets: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ChapterStateExtraction:
    """章节状态提取结果。

    由 StateExtractionHandler 从章节内容中提取。
    携带在 MetadataExtracted 事件中，驱动所有下游 Registry 更新。
    """

    character_changes: list[CharacterStateChange] = field(default_factory=list)
    foreshadowing_updates: list[ForeshadowingUpdate] = field(default_factory=list)
    story_changes: StoryChanges | None = None


class MetadataExtracted(BaseEvent):
    """StateExtractionHandler 从章节内容提取结构化状态后发布。

    携带 ChapterStateExtraction 数据，驱动所有下游 Registry 更新。
    消费者：CharacterHandler、ForeshadowHandler、StoryHandler。
    """

    chapter_number: int
    extraction: ChapterStateExtraction
