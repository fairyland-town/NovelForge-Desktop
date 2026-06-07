"""CharacterHandler — 监听 MetadataExtracted，更新 CharacterRegistry 和 RelationshipRegistry。

流程：
1. 接收 MetadataExtracted 事件
2. 创建 StateManager
3. 更新 CharacterRegistry（角色状态变化）
4. 更新 RelationshipRegistry（关系变化）
5. 同步 CharacterState.relationships（共存方案 B）
"""

from __future__ import annotations

import logging

from events.schemas import MetadataExtracted
from state.state_manager import StateManager

logger = logging.getLogger(__name__)


class CharacterHandler:
    """MetadataExtracted → CharacterRegistry + RelationshipRegistry。

    用法：
        handler = CharacterHandler()
        event_bus.subscribe(MetadataExtracted, handler)
    """

    def __call__(self, event: MetadataExtracted) -> None:
        """处理 MetadataExtracted 事件。"""
        try:
            self._handle(event)
        except Exception:
            logger.exception(
                "CharacterHandler: 处理章节 %d 时异常",
                event.chapter_number,
            )

    def _handle(self, event: MetadataExtracted) -> None:
        """实际处理逻辑。"""
        changes = event.extraction.character_changes
        if not changes:
            return

        sm = StateManager(event.workspace, event.novel_title)

        # 更新 CharacterRegistry（直接传递 CharacterStateChange 对象）
        char_registry = sm.get_character_registry()
        applied = char_registry.apply_extraction(changes, event.chapter_number)

        # 更新 RelationshipRegistry（从角色变化中提取关系）
        rel_registry = sm.get_relationship_registry()
        for change in changes:
            if not change.relationships:
                continue
            for target_name, rel_desc in change.relationships.items():
                # 从关系描述推断类型和值
                rel_type = _infer_relation_type(rel_desc)
                rel_registry.create_relation(
                    source=change.name,
                    target=target_name,
                    rel_type=rel_type,
                    value=_get_default_strength(rel_type),
                    chapter_number=event.chapter_number,
                )

        logger.info(
            "CharacterHandler: 章节 %d 更新完成 (%d 角色变化)",
            event.chapter_number,
            applied,
        )


def _infer_relation_type(description: str) -> str:
    """从关系描述推断关系类型（简单规则，后续可替换为 LLM）。"""
    desc = description.lower()
    if any(k in desc for k in ["love", "爱", "恋人", "伴侣"]):
        return "love"
    if any(k in desc for k in ["master", "师", "师父"]):
        return "master"
    if any(k in desc for k in ["disciple", "徒", "弟子"]):
        return "disciple"
    if any(k in desc for k in ["family", "家人", "兄弟", "姐妹", "父", "母"]):
        return "family"
    if any(k in desc for k in ["enemy", "敌", "仇"]):
        return "enemy"
    if any(k in desc for k in ["ally", "盟"]):
        return "ally"
    if any(k in desc for k in ["rival", "对手"]):
        return "rival"
    return "friend"


# 关系类型默认强度映射
# 后续可通过 LLM 提取真实强度替代
DEFAULT_RELATION_STRENGTH: dict[str, int] = {
    "love": 90,
    "enemy": 95,
    "family": 85,
    "master": 75,
    "disciple": 75,
    "friend": 70,
    "ally": 65,
    "rival": 60,
}


def _get_default_strength(rel_type: str) -> int:
    """获取关系类型的默认强度值。"""
    return DEFAULT_RELATION_STRENGTH.get(rel_type, 50)
