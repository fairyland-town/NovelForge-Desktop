"""关系注册表 — 独立关系图系统。

支持双向查询、关系类型扩展、数值追踪。
与 CharacterState.relationships 共存（方案 B），不替代。

设计约束：
- ADR-013: 只存事实，不存推理结果
- ADR-014: 每条记录包含 chapter_number 和 source

存储：通过 StorageDriver 持久化到 registries/relationship_registry.json
"""

from __future__ import annotations

import logging
from typing import Any

from data.storage_driver import StorageDriver

logger = logging.getLogger(__name__)

_STORAGE_KEY = "relationship_registry"

# 预定义关系类型（可扩展）
RELATION_TYPES = {"friend", "enemy", "love", "master", "disciple", "family", "ally", "rival"}


class RelationshipRegistry:
    """独立关系图系统。

    用法：
        registry = RelationshipRegistry(storage, workspace, novel_title)
        registry.create_relation("苏尘", "林雪儿", "love", 90, chapter_number=10)
        relations = registry.get_relations_for("苏尘")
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
            self._data = loaded if loaded is not None else {"relations": []}
        return self._data

    def _save(self) -> None:
        """持久化到 StorageDriver。"""
        self._storage.save(
            _STORAGE_KEY, self._data, self._workspace, self._novel_title
        )

    def _find_relation(self, source: str, target: str, rel_type: str) -> dict[str, Any] | None:
        """查找关系（精确匹配 source + target + type）。"""
        data = self._load()
        for r in data["relations"]:
            if r["source"] == source and r["target"] == target and r["type"] == rel_type:
                return r
        return None

    def create_relation(
        self,
        source: str,
        target: str,
        rel_type: str,
        value: int = 50,
        chapter_number: int = 0,
        source_ref: str = "metadata_extraction",
    ) -> dict[str, Any]:
        """创建关系。如果已存在则更新。

        Args:
            source: 源角色名。
            target: 目标角色名。
            rel_type: 关系类型。
            value: 关系值（0-100）。
            chapter_number: 来源章节号。
            source_ref: 变更来源。

        Returns:
            创建/更新的关系记录。
        """
        existing = self._find_relation(source, target, rel_type)
        if existing:
            existing["value"] = value
            existing["chapter_number"] = chapter_number
            existing["source_ref"] = source_ref
            self._save()
            logger.info("RelationshipRegistry: 更新关系 %s -> %s (%s=%d)", source, target, rel_type, value)
            return existing

        data = self._load()
        relation = {
            "source": source,
            "target": target,
            "type": rel_type,
            "value": value,
            "chapter_number": chapter_number,
            "source_ref": source_ref,
        }
        data["relations"].append(relation)
        self._save()
        logger.info("RelationshipRegistry: 创建关系 %s -> %s (%s=%d)", source, target, rel_type, value)
        return relation

    def update_relation(
        self,
        source: str,
        target: str,
        rel_type: str,
        value: int,
        chapter_number: int = 0,
    ) -> dict[str, Any] | None:
        """更新关系值。

        Args:
            source: 源角色名。
            target: 目标角色名。
            rel_type: 关系类型。
            value: 新的关系值。
            chapter_number: 更新章节号。

        Returns:
            更新后的关系记录，未找到返回 None。
        """
        existing = self._find_relation(source, target, rel_type)
        if existing is None:
            return None
        existing["value"] = value
        existing["chapter_number"] = chapter_number
        self._save()
        return existing

    def delete_relation(self, source: str, target: str, rel_type: str) -> bool:
        """删除关系。

        Args:
            source: 源角色名。
            target: 目标角色名。
            rel_type: 关系类型。

        Returns:
            True 表示成功，False 表示未找到。
        """
        data = self._load()
        for i, r in enumerate(data["relations"]):
            if r["source"] == source and r["target"] == target and r["type"] == rel_type:
                data["relations"].pop(i)
                self._save()
                logger.info("RelationshipRegistry: 删除关系 %s -> %s (%s)", source, target, rel_type)
                return True
        return False

    def get_relation(self, source: str, target: str, rel_type: str) -> dict[str, Any] | None:
        """获取单个关系。

        Args:
            source: 源角色名。
            target: 目标角色名。
            rel_type: 关系类型。

        Returns:
            关系记录，未找到返回 None。
        """
        return self._find_relation(source, target, rel_type)

    def get_relations_for(self, character_name: str) -> list[dict[str, Any]]:
        """获取某角色的所有关系（作为 source 或 target）。

        Args:
            character_name: 角色名。

        Returns:
            该角色的所有关系记录。
        """
        data = self._load()
        return [
            r for r in data["relations"]
            if r["source"] == character_name or r["target"] == character_name
        ]

    def get_relations_by_type(self, rel_type: str) -> list[dict[str, Any]]:
        """按类型批量查询关系。

        Args:
            rel_type: 关系类型。

        Returns:
            该类型的所有关系记录。
        """
        data = self._load()
        return [r for r in data["relations"] if r["type"] == rel_type]

    # ── Prompt 注入 ──────────────────────────────────────────

    # 关系类型中文映射
    _REL_TYPE_CN = {
        "friend": "朋友",
        "enemy": "敌对",
        "love": "恋爱",
        "master": "师徒（师）",
        "disciple": "师徒（徒）",
        "family": "家人",
        "ally": "盟友",
        "rival": "对手",
    }

    def build_context_for_chapter(
        self,
        character_names: list[str],
        max_chars: int = 1500,
        max_relations: int = 5,
    ) -> str:
        """构建人物关系上下文，用于注入到章节生成 prompt。

        只输出与本章出场人物相关的关系，按强度排序取 Top N。

        Args:
            character_names: 本章出场角色名列表。
            max_chars: 最大字符数限制。
            max_relations: 最大关系数（默认5）。

        Returns:
            格式化的人物关系上下文字符串。无数据时返回空字符串。
        """
        if not character_names:
            return ""

        data = self._load()
        all_relations = data.get("relations", [])
        if not all_relations:
            return ""

        # 筛选与出场角色相关的关系
        name_set = set(character_names)
        relevant = [
            r for r in all_relations
            if r["source"] in name_set or r["target"] in name_set
        ]
        if not relevant:
            return ""

        # 去重（同一对角色可能有多条关系，取最近的）
        seen = set()
        deduped = []
        for r in relevant:
            key = tuple(sorted([r["source"], r["target"]]) + [r["type"]])
            if key not in seen:
                seen.add(key)
                deduped.append(r)

        # 按强度降序排序，取 Top N
        deduped.sort(key=lambda r: r.get("value", 0), reverse=True)
        deduped = deduped[:max_relations]

        lines = ["【核心人物关系】"]
        lines.append("以下是本章出场角色之间的关系，撰写互动时必须保持一致：")
        lines.append("")

        char_count = sum(len(line) for line in lines)

        for r in deduped:
            source = r["source"]
            target = r["target"]
            rel_type_cn = self._REL_TYPE_CN.get(r["type"], r["type"])
            value = r.get("value", 50)

            line = f"- {source} ↔ {target}  关系：{rel_type_cn}  强度：{value}"
            if char_count + len(line) > max_chars:
                lines.append(f"...（还有关系未显示）")
                break
            lines.append(line)
            char_count += len(line)

        return "\n".join(lines)
