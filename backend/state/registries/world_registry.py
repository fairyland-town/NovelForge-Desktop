"""世界注册表 — 世界观动态状态追踪。

记录世界级别的全局标记、事件、变量。
当前世界的设定（WorldSetting）是静态的，WorldRegistry 追踪运行时变化。

设计约束：
- ADR-013: 只存事实，不存推理结果
- ADR-014: 每条记录包含 chapter_number 和 source
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from data.storage_driver import StorageDriver

logger = logging.getLogger(__name__)

_STORAGE_KEY = "world_registry"


class WorldRegistry:
    """世界观动态状态注册表。"""

    def __init__(self, storage: StorageDriver, workspace: str, novel_title: str) -> None:
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        if self._data is None:
            loaded = self._storage.load(_STORAGE_KEY, self._workspace, self._novel_title)
            self._data = loaded if loaded is not None else {
                "global_flags": {},
                "world_variables": {},
                "world_events": [],
            }
        return self._data

    def _save(self) -> None:
        self._storage.save(_STORAGE_KEY, self._data, self._workspace, self._novel_title)

    def get_world_state(self) -> dict[str, Any]:
        """获取完整世界状态。"""
        return self._load()

    def set_global_flag(self, key: str, value: Any, chapter_number: int, source: str = "metadata_extraction") -> None:
        """设置全局标记。"""
        data = self._load()
        data["global_flags"][key] = value
        self._save()
        logger.info("WorldRegistry: 设置标记 %s=%s (章节 %d)", key, value, chapter_number)

    def get_global_flag(self, key: str, default: Any = None) -> Any:
        """获取全局标记。"""
        return self._load()["global_flags"].get(key, default)

    def update_world_state(self, updates: dict[str, Any], chapter_number: int, source: str = "metadata_extraction") -> None:
        """批量更新世界变量。"""
        data = self._load()
        data["world_variables"].update(updates)
        self._save()
        logger.info("WorldRegistry: 更新 %d 个变量 (章节 %d)", len(updates), chapter_number)

    def get_world_variable(self, key: str, default: Any = None) -> Any:
        """获取世界变量。"""
        return self._load()["world_variables"].get(key, default)

    def record_world_event(self, description: str, chapter_number: int, source: str = "metadata_extraction") -> dict[str, Any]:
        """记录世界事件。"""
        data = self._load()
        event = {
            "id": str(uuid.uuid4()),
            "description": description,
            "chapter_number": chapter_number,
            "source": source,
        }
        data["world_events"].append(event)
        self._save()
        logger.info("WorldRegistry: 记录事件 '%s' (章节 %d)", description, chapter_number)
        return event

    def get_world_events(self) -> list[dict[str, Any]]:
        """获取所有世界事件。"""
        return self._load()["world_events"]
