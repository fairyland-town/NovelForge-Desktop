"""势力注册表 — 势力/宗门状态管理。

追踪势力的成员、联盟、敌对关系、影响力、资源。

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

_STORAGE_KEY = "faction_registry"


class FactionRegistry:
    """势力状态注册表。"""

    def __init__(self, storage: StorageDriver, workspace: str, novel_title: str) -> None:
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._data: dict[str, Any] | None = None

    def _load(self) -> dict[str, Any]:
        if self._data is None:
            loaded = self._storage.load(_STORAGE_KEY, self._workspace, self._novel_title)
            self._data = loaded if loaded is not None else {"factions": []}
        return self._data

    def _save(self) -> None:
        self._storage.save(_STORAGE_KEY, self._data, self._workspace, self._novel_title)

    def _find_by_id(self, faction_id: str) -> dict[str, Any] | None:
        for f in self._load()["factions"]:
            if f["id"] == faction_id:
                return f
        return None

    def create_faction(
        self, name: str, leader: str = "", chapter_number: int = 0, source: str = "metadata_extraction"
    ) -> dict[str, Any]:
        """创建势力。"""
        data = self._load()
        faction = {
            "id": str(uuid.uuid4()),
            "name": name,
            "leader": leader,
            "members": [],
            "allies": [],
            "enemies": [],
            "influence": 50,
            "resources": 50,
            "status": "active",
            "chapter_number": chapter_number,
            "source": source,
        }
        data["factions"].append(faction)
        self._save()
        logger.info("FactionRegistry: 创建势力 '%s' (章节 %d)", name, chapter_number)
        return faction

    def update_faction(self, faction_id: str, updates: dict[str, Any], chapter_number: int = 0) -> dict[str, Any] | None:
        """更新势力。"""
        faction = self._find_by_id(faction_id)
        if faction is None:
            return None
        faction.update(updates)
        self._save()
        return faction

    def get_faction(self, faction_id: str) -> dict[str, Any] | None:
        """获取势力。"""
        return self._find_by_id(faction_id)

    def get_faction_by_name(self, name: str) -> dict[str, Any] | None:
        """按名称获取势力。"""
        for f in self._load()["factions"]:
            if f["name"] == name:
                return f
        return None

    def list_factions(self, status: str | None = None) -> list[dict[str, Any]]:
        """列出势力。"""
        factions = self._load()["factions"]
        if status:
            return [f for f in factions if f["status"] == status]
        return factions

    def add_member(self, faction_id: str, character_name: str, chapter_number: int = 0) -> bool:
        """添加成员。"""
        faction = self._find_by_id(faction_id)
        if faction is None:
            return False
        if character_name not in faction["members"]:
            faction["members"].append(character_name)
            self._save()
        return True

    def remove_member(self, faction_id: str, character_name: str, chapter_number: int = 0) -> bool:
        """移除成员。"""
        faction = self._find_by_id(faction_id)
        if faction is None:
            return False
        if character_name in faction["members"]:
            faction["members"].remove(character_name)
            self._save()
        return True

    def set_alliance(self, faction_id_1: str, faction_id_2: str, chapter_number: int = 0) -> bool:
        """建立联盟。"""
        f1 = self._find_by_id(faction_id_1)
        f2 = self._find_by_id(faction_id_2)
        if f1 is None or f2 is None:
            return False
        if f2["name"] not in f1["allies"]:
            f1["allies"].append(f2["name"])
        if f1["name"] not in f2["allies"]:
            f2["allies"].append(f1["name"])
        self._save()
        return True

    def set_enemy(self, faction_id_1: str, faction_id_2: str, chapter_number: int = 0) -> bool:
        """建立敌对关系。"""
        f1 = self._find_by_id(faction_id_1)
        f2 = self._find_by_id(faction_id_2)
        if f1 is None or f2 is None:
            return False
        if f2["name"] not in f1["enemies"]:
            f1["enemies"].append(f2["name"])
        if f1["name"] not in f2["enemies"]:
            f2["enemies"].append(f1["name"])
        self._save()
        return True
