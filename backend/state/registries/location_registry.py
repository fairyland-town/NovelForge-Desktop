"""地点注册表 — 统一地点管理。

支持城市、宗门、秘境、遗迹等地点类型的状态追踪。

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

_STORAGE_KEY = "location_registry"

LOCATION_TYPES = {"city", "sect", "realm", "ruin"}


class LocationRegistry:
    """地点状态注册表。"""

    def __init__(self, storage: StorageDriver, workspace: str, novel_title: str) -> None:
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        if self._data is None:
            loaded = self._storage.load(_STORAGE_KEY, self._workspace, self._novel_title)
            self._data = loaded if loaded is not None else {"locations": []}
        return self._data

    def _save(self) -> None:
        self._storage.save(_STORAGE_KEY, self._data, self._workspace, self._novel_title)

    def _find_by_id(self, location_id: str) -> dict[str, Any] | None:
        for loc in self._load()["locations"]:
            if loc["id"] == location_id:
                return loc
        return None

    def create_location(
        self, name: str, location_type: str = "city", chapter_number: int = 0, source: str = "metadata_extraction"
    ) -> dict[str, Any]:
        """创建地点。"""
        data = self._load()
        location = {
            "id": str(uuid.uuid4()),
            "name": name,
            "type": location_type,
            "owner": "",
            "population": 0,
            "status": "peace",
            "events": [],
            "chapter_number": chapter_number,
            "source": source,
        }
        data["locations"].append(location)
        self._save()
        logger.info("LocationRegistry: 创建地点 '%s' (%s) (章节 %d)", name, location_type, chapter_number)
        return location

    def update_location(self, location_id: str, updates: dict[str, Any], chapter_number: int = 0) -> dict[str, Any] | None:
        """更新地点。"""
        location = self._find_by_id(location_id)
        if location is None:
            return None
        location.update(updates)
        self._save()
        return location

    def get_location(self, location_id: str) -> dict[str, Any] | None:
        """获取地点。"""
        return self._find_by_id(location_id)

    def get_location_by_name(self, name: str) -> dict[str, Any] | None:
        """按名称获取地点。"""
        for loc in self._load()["locations"]:
            if loc["name"] == name:
                return loc
        return None

    def list_locations(self, location_type: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        """列出地点。"""
        locations = self._load()["locations"]
        if location_type:
            locations = [l for l in locations if l["type"] == location_type]
        if status:
            locations = [l for l in locations if l["status"] == status]
        return locations

    def record_location_event(self, location_id: str, description: str, chapter_number: int, source: str = "metadata_extraction") -> dict[str, Any] | None:
        """记录地点事件。"""
        location = self._find_by_id(location_id)
        if location is None:
            return None
        event = {
            "description": description,
            "chapter_number": chapter_number,
            "source": source,
        }
        location["events"].append(event)
        self._save()
        return event

    def set_owner(self, location_id: str, owner: str, chapter_number: int = 0) -> bool:
        """设置所属势力。"""
        location = self._find_by_id(location_id)
        if location is None:
            return False
        location["owner"] = owner
        self._save()
        return True
