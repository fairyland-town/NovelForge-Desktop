"""统一状态管理中心 — 所有 Registry 的统一入口。

设计约束（参见 ADR-012）：
- 请求级生命周期，无缓存
- 懒加载模式：首次调用时创建 Registry，后续返回缓存实例
- 通过 workspace + novel_title 隔离
- 不修改现有 CharacterRegistry，通过工厂函数包装
- 新 Registry 通过 StorageDriver 存储
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from data.local_json_driver import LocalJsonDriver
from data.storage_driver import StorageDriver

if TYPE_CHECKING:
    from data.character_registry import CharacterRegistry

logger = logging.getLogger(__name__)


class StateManager:
    """所有 Registry 的统一入口。

    用法：
        sm = StateManager("workspace", "novel_title")
        char_registry = sm.get_character_registry()
        story_registry = sm.get_story_registry()

    设计：
    - 构造函数接收 workspace 和 novel_title
    - 内部创建 StorageDriver 实例
    - 每个 Registry 懒加载（首次调用时创建）
    - 请求级生命周期，不做跨请求缓存
    """

    def __init__(self, workspace: str, novel_title: str) -> None:
        self._workspace = workspace
        self._novel_title = novel_title
        self._storage: StorageDriver = LocalJsonDriver()

        # 懒加载缓存
        self._character_registry: CharacterRegistry | None = None
        self._story_registry: object | None = None
        self._relationship_registry: object | None = None
        # P1 registries (lazy-loaded when implemented)
        self._world_registry: object | None = None
        self._faction_registry: object | None = None
        self._location_registry: object | None = None

    @property
    def workspace(self) -> str:
        return self._workspace

    @property
    def novel_title(self) -> str:
        return self._novel_title

    @property
    def storage(self) -> StorageDriver:
        return self._storage

    def get_character_registry(self) -> CharacterRegistry:
        """获取角色注册表（包装现有实现，不修改其内部逻辑）。"""
        if self._character_registry is None:
            from data.character_registry import get_character_registry
            self._character_registry = get_character_registry(
                self._workspace, self._novel_title
            )
            logger.debug("StateManager: 创建 CharacterRegistry (%s/%s)", self._workspace, self._novel_title)
        return self._character_registry

    def get_story_registry(self) -> object:
        """获取故事注册表（运行时状态层）。"""
        if self._story_registry is None:
            from state.registries.story_registry import StoryRegistry
            self._story_registry = StoryRegistry(
                self._storage, self._workspace, self._novel_title
            )
            logger.debug("StateManager: 创建 StoryRegistry (%s/%s)", self._workspace, self._novel_title)
        return self._story_registry

    def get_relationship_registry(self) -> object:
        """获取关系注册表（独立关系图系统）。"""
        if self._relationship_registry is None:
            from state.registries.relationship_registry import RelationshipRegistry
            self._relationship_registry = RelationshipRegistry(
                self._storage, self._workspace, self._novel_title
            )
            logger.debug("StateManager: 创建 RelationshipRegistry (%s/%s)", self._workspace, self._novel_title)
        return self._relationship_registry

    def get_world_registry(self) -> object:
        """获取世界注册表（P1）。"""
        if self._world_registry is None:
            from state.registries.world_registry import WorldRegistry
            self._world_registry = WorldRegistry(
                self._storage, self._workspace, self._novel_title
            )
            logger.debug("StateManager: 创建 WorldRegistry (%s/%s)", self._workspace, self._novel_title)
        return self._world_registry

    def get_faction_registry(self) -> object:
        """获取势力注册表（P1）。"""
        if self._faction_registry is None:
            from state.registries.faction_registry import FactionRegistry
            self._faction_registry = FactionRegistry(
                self._storage, self._workspace, self._novel_title
            )
            logger.debug("StateManager: 创建 FactionRegistry (%s/%s)", self._workspace, self._novel_title)
        return self._faction_registry

    def get_location_registry(self) -> object:
        """获取地点注册表（P1）。"""
        if self._location_registry is None:
            from state.registries.location_registry import LocationRegistry
            self._location_registry = LocationRegistry(
                self._storage, self._workspace, self._novel_title
            )
            logger.debug("StateManager: 创建 LocationRegistry (%s/%s)", self._workspace, self._novel_title)
        return self._location_registry
