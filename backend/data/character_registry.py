"""角色状态注册表 — 追踪每个角色的实时状态，防止超长篇角色崩盘。

职责：
- 维护每个角色的当前状态（实力、位置、物品、关系、重大事件）
- 每章生成后由 state_extraction_service 更新
- 生成新章节时注入相关角色的当前状态到 prompt

持久化：{workspace}/{novel_title}/character_registry.json
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class CharacterState:
    """单个角色的当前状态快照。"""
    name: str
    current_level: str = ""
    status: str = "alive"       # alive / injured / missing / dead
    location: str = ""
    key_items: list[str] = field(default_factory=list)
    relationships: dict[str, str] = field(default_factory=dict)
    last_updated_chapter: int = 0
    significant_events: list[str] = field(default_factory=list)  # 最多 5 条


class CharacterRegistry:
    """角色状态注册表。

    按 workspace + novel_title 隔离，持久化到 character_registry.json。
    """

    def __init__(
        self,
        registry_path: Path,
        storage: object | None = None,
        workspace: str = "",
        novel_title: str = "",
    ) -> None:
        self._path = registry_path
        self._storage = storage
        self._workspace = workspace
        self._novel_title = novel_title
        self._characters: dict[str, CharacterState] = {}
        self._load()

    # ── 持久化 ──────────────────────────────────────────

    def _load(self) -> None:
        """从磁盘加载注册表。"""
        if self._storage is not None:
            # 走 StorageDriver
            data = self._storage.load("character_registry", self._workspace, self._novel_title)
            if data is None:
                return
            for name, state_dict in data.get("characters", {}).items():
                self._characters[name] = CharacterState(**state_dict)
            logger.info("角色注册表加载成功: %d 个角色", len(self._characters))
            return

        # 原有逻辑：直接文件 I/O
        if not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for name, state_dict in data.get("characters", {}).items():
                self._characters[name] = CharacterState(**state_dict)
            logger.info("角色注册表加载成功: %d 个角色", len(self._characters))
        except (json.JSONDecodeError, OSError, TypeError) as exc:
            logger.warning("角色注册表加载失败: %s", exc)

    def save(self) -> None:
        """原子写入注册表到磁盘。"""
        payload = {
            "version": 1,
            "characters": {name: asdict(state) for name, state in self._characters.items()},
        }

        if self._storage is not None:
            # 走 StorageDriver
            self._storage.save("character_registry", payload, self._workspace, self._novel_title)
            logger.info("角色注册表保存成功: %d 个角色", len(self._characters))
            return

        # 原有逻辑：直接文件 I/O
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        import os
        os.replace(tmp_path, self._path)
        logger.info("角色注册表保存成功: %d 个角色", len(self._characters))

    # ── 查询 ──────────────────────────────────────────

    def get(self, name: str) -> CharacterState | None:
        """获取角色当前状态。"""
        return self._characters.get(name)

    def get_states(self, names: list[str]) -> list[CharacterState]:
        """批量获取角色状态，忽略不存在的角色。"""
        return [self._characters[n] for n in names if n in self._characters]

    def get_all(self) -> dict[str, CharacterState]:
        """获取全部角色状态。"""
        return dict(self._characters)

    def get_alive_characters(self) -> list[CharacterState]:
        """获取所有存活角色。"""
        return [s for s in self._characters.values() if s.status != "dead"]

    # ── 更新 ──────────────────────────────────────────

    def update_character(
        self,
        name: str,
        chapter_number: int,
        current_level: str = "",
        status: str = "",
        location: str = "",
        key_items: list[str] | None = None,
        relationships: dict[str, str] | None = None,
        significant_events: list[str] | None = None,
    ) -> None:
        """更新单个角色的状态。只更新非空字段。"""
        existing = self._characters.get(name)
        if existing:
            if current_level:
                existing.current_level = current_level
            if status:
                existing.status = status
            if location:
                existing.location = location
            if key_items:
                existing.key_items = key_items
            if relationships:
                existing.relationships.update(relationships)
            if significant_events:
                existing.significant_events = (existing.significant_events + significant_events)[-5:]
            existing.last_updated_chapter = chapter_number
        else:
            self._characters[name] = CharacterState(
                name=name,
                current_level=current_level,
                status=status or "alive",
                location=location,
                key_items=key_items or [],
                relationships=relationships or {},
                last_updated_chapter=chapter_number,
                significant_events=significant_events or [],
            )

    def apply_extraction(
        self,
        extraction: list,  # list[CharacterStateChange]
        chapter_number: int,
    ) -> int:
        """应用状态提取结果，返回更新的角色数。"""
        count = 0
        for change in extraction:
            self.update_character(
                name=change.name,
                chapter_number=chapter_number,
                current_level=change.current_level,
                status=change.status,
                location=change.location,
                key_items=change.key_items,
                relationships=change.relationships,
                significant_events=change.significant_events,
            )
            count += 1
        if count > 0:
            self.save()
        return count

    # ── Prompt 注入 ──────────────────────────────────

    def build_context_for_chapter(
        self,
        character_names: list[str],
        max_chars: int = 1500,
    ) -> str:
        """构建角色状态上下文，用于注入到章节生成 prompt。

        只注入本章涉及的角色状态。
        """
        states = self.get_states(character_names)
        if not states:
            return ""

        lines = ["【角色当前状态】"]
        lines.append("以下是出场角色的最新状态，撰写时必须与之一致：")
        lines.append("")

        char_count = 0
        for s in states:
            block = f"◆ {s.name}"
            parts = []
            if s.current_level:
                parts.append(f"实力：{s.current_level}")
            if s.status and s.status != "alive":
                parts.append(f"状态：{s.status}")
            if s.location:
                parts.append(f"位置：{s.location}")
            if s.key_items:
                parts.append(f"持有：{'、'.join(s.key_items)}")
            if s.relationships:
                rel_str = "；".join(f"{k}→{v}" for k, v in list(s.relationships.items())[:5])
                parts.append(f"关系：{rel_str}")
            if s.significant_events:
                parts.append(f"近期：{'；'.join(s.significant_events[-3:])}")

            if parts:
                block += " | " + "；".join(parts)
            lines.append(block)
            char_count += len(block)
            if char_count > max_chars:
                lines.append(f"...（还有 {len(states) - lines.index(block)} 个角色未显示）")
                break

        # ── 角色硬约束（违反即为严重BUG） ──
        lines.append("")
        lines.append("【角色硬约束 — 违反即为严重BUG】")
        for s in states:
            constraints = []
            if s.location:
                constraints.append(f"当前位置={s.location}，不可出现在其他地点（除非有合理的场景转换描写）")
            if s.current_level:
                constraints.append(f"当前实力={s.current_level}，不可使用超出此等级的能力")
            if s.status and s.status != "alive":
                constraints.append(f"状态={s.status}，不可正常出场（除非有合理的剧情安排）")
            # 关系约束：敌对关系不可突变友好，友好关系不可无敌意
            for entity, relation in list(s.relationships.items())[:3]:
                relation_lower = relation.lower()
                if any(kw in relation_lower for kw in ["敌", "仇", "恨", "背叛", "抛弃", "威胁", "对手", "竞争"]):
                    constraints.append(f"与{entity}关系={relation}，不可突然信任或友好")
                elif any(kw in relation_lower for kw in ["爱", "信任", "忠诚", "盟友", "伙伴", "师徒"]):
                    constraints.append(f"与{entity}关系={relation}，不可无敌意或背叛")
            if constraints:
                lines.append(f"  ◆ {s.name}：" + "；".join(constraints))

        return "\n".join(lines)


def get_character_registry(
    workspace: str,
    novel_title: str,
    storage: object | None = None,
) -> CharacterRegistry:
    """获取角色注册表实例（每次新建，依赖文件持久化）。

    Args:
        workspace: 工作区标识。
        novel_title: 小说标题。
        storage: 可选 StorageDriver 实例。传入后走 StorageDriver 存储。
    """
    from data.local_json_driver import _novel_dir
    path = _novel_dir(workspace, novel_title) / "character_registry.json"
    return CharacterRegistry(path, storage=storage, workspace=workspace, novel_title=novel_title)
