"""[DEPRECATED] 状态提取服务 — 从章节正文中一次性提取角色状态变化和伏笔推进。

.. deprecated::
    本模块已废弃，请使用 `GenerationService.extract_chapter_metadata()` 替代。
    extract_chapter_metadata() 使用统一的 Prompt Schema（ChapterExtractionResult），
    且包含 story_changes 字段。

    本模块将在确认无引用后删除。
"""

from __future__ import annotations

import json
import logging
import warnings
from dataclasses import dataclass, field

from engine.llm_client import LLMClient, LLMClientError

logger = logging.getLogger(__name__)

warnings.warn(
    "state_extraction_service 已废弃，请使用 GenerationService.extract_chapter_metadata() 替代",
    DeprecationWarning,
    stacklevel=2,
)


@dataclass
class CharacterStateChange:
    """单个角色的状态变化。"""
    name: str
    current_level: str = ""
    status: str = ""           # alive / injured / missing / dead
    location: str = ""
    key_items: list[str] = field(default_factory=list)
    relationships: dict[str, str] = field(default_factory=dict)
    significant_events: list[str] = field(default_factory=list)


@dataclass
class ForeshadowingUpdate:
    """单条伏笔的状态更新。"""
    description: str
    status: str = "planted"    # planted / partially_resolved / resolved
    scale: str = "medium"      # small / medium / large
    priority: str = "medium"   # high / medium / low
    related_characters: list[str] = field(default_factory=list)
    target_volume: int | None = None
    target_arc: str | None = None
    target_milestone: int | None = None
    target_chapter_hint: int | None = None
    recommend_reason: str | None = None


@dataclass
class ChapterStateExtraction:
    """一章的状态提取结果。"""
    character_changes: list[CharacterStateChange] = field(default_factory=list)
    foreshadowing_updates: list[ForeshadowingUpdate] = field(default_factory=list)


class StateExtractionService:
    """从章节正文中提取角色状态变化和伏笔推进。"""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self._llm = llm_client or LLMClient()

    async def extract(
        self,
        chapter_content: str,
        chapter_number: int,
        character_names: list[str] | None = None,
        existing_foreshadowing: list[str] | None = None,
    ) -> ChapterStateExtraction:
        """从章节正文中提取角色状态变化和伏笔推进。

        Args:
            chapter_content: 章节正文（截取前 6000 字）
            chapter_number: 章节号
            character_names: 已知角色名列表（引导 LLM 关注这些角色）
            existing_foreshadowing: 已存在的伏笔描述列表（引导 LLM 判断是否推进）

        Returns:
            ChapterStateExtraction 包含角色变化和伏笔更新
        """
        char_hint = ""
        if character_names:
            char_hint = f"\n已知角色列表：{'、'.join(character_names[:30])}"

        foreshadow_hint = ""
        if existing_foreshadowing:
            foreshadow_hint = (
                "\n\n以下是已存在的未解决伏笔，请判断本章是否推进了其中任何一条：\n"
                + "\n".join(f"- {f}" for f in existing_foreshadowing[:20])
            )

        system_prompt = (
            "你是一位资深小说编辑与剧情分析师。你的任务是从章节正文中精准提取两类信息：\n\n"
            "1. **角色状态变化**：本章中出场角色的当前状态（实力等级、身体状况、位置、"
            "持有的关键物品、与其他角色的关系变化、重大事件）。只提取本章有戏份的角色。\n\n"
            "2. **伏笔推进**：判断本章是否埋设了新的伏笔（悬念、未解之谜、暗示），"
            "或推进/回收了已有伏笔。\n\n"
            "【伏笔规模判定标准】\n"
            "- small（小伏笔）：细节伏笔，不涉及核心主线，预计本卷内可回收\n"
            "- medium（中伏笔）：涉及支线或角色关系，预计跨 1-2 卷回收\n"
            "- large（大伏笔）：涉及核心主线、主角身世、世界观本质，预计跨多卷或贯穿全书\n\n"
            "【优先级判定标准】\n"
            "- high：核心伏笔，影响主线走向\n"
            "- medium：普通伏笔，影响支线或角色\n"
            "- low：细节伏笔，丰富世界观\n\n"
            "请严格按以下 JSON 格式输出，不要包含 Markdown 代码块标记：\n"
            "{\n"
            '  "character_changes": [\n'
            '    {"name":"角色名","current_level":"当前实力等级","status":"alive/injured/missing/dead",'
            '"location":"当前位置","key_items":["物品1"],"relationships":{"角色B":"关系描述"},'
            '"significant_events":["事件1"]}\n'
            "  ],\n"
            '  "foreshadowing_updates": [\n'
            '    {"description":"伏笔描述","status":"planted/partially_resolved/resolved",'
            '"scale":"small/medium/large","priority":"high/medium/low",'
            '"related_characters":["角色名"]}\n'
            "  ]\n"
            "}"
        )

        user_prompt = (
            f"【第 {chapter_number} 章正文】\n{chapter_content[:6000]}"
            f"{char_hint}{foreshadow_hint}\n\n"
            "请分析以上章节，提取角色状态变化和伏笔推进情况。"
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.warning("状态提取 LLM 调用失败: %s", exc)
            return ChapterStateExtraction()

        data = self._parse_json(raw)
        return self._build_result(data)

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """安全解析 LLM 返回的 JSON。"""
        import re
        # 尝试提取 JSON
        cleaned = raw.strip()
        m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", cleaned, re.DOTALL)
        if m:
            cleaned = m.group(1).strip()
        # 尝试解析
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
        # 修复常见问题
        try:
            fixed = cleaned.replace("'", '"')
            fixed = re.sub(r",(\s*[}\]])", r"\1", fixed)
            return json.loads(fixed)
        except json.JSONDecodeError:
            logger.warning("状态提取 JSON 解析失败: %s", raw[:200])
            return {}

    @staticmethod
    def _build_result(data: dict) -> ChapterStateExtraction:
        """从解析后的 dict 构建 ChapterStateExtraction。"""
        result = ChapterStateExtraction()

        for cc in data.get("character_changes", []):
            if not cc.get("name"):
                continue
            result.character_changes.append(CharacterStateChange(
                name=cc["name"],
                current_level=cc.get("current_level", ""),
                status=cc.get("status", ""),
                location=cc.get("location", ""),
                key_items=cc.get("key_items", []),
                relationships=cc.get("relationships", {}),
                significant_events=cc.get("significant_events", []),
            ))

        for fu in data.get("foreshadowing_updates", []):
            if not fu.get("description"):
                continue
            result.foreshadowing_updates.append(ForeshadowingUpdate(
                description=fu["description"],
                status=fu.get("status", "planted"),
                scale=fu.get("scale", "medium"),
                priority=fu.get("priority", "medium"),
                related_characters=fu.get("related_characters", []),
            ))

        return result
