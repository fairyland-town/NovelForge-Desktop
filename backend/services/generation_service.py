from __future__ import annotations

"""业务编排服务 — 串联 Prompt 管理、LLM 调用与数据模型组装。"""

import json
import logging
import re
import time
from typing import AsyncGenerator

from engine.llm_client import LLMClient, LLMClientError
from engine.prompt_manager import PromptManager
from engine.token_budget import TokenBudget
from config.settings import settings
from shared.schemas import (
    Act,
    ArcPhase,
    ArcSummary,
    Chapter,
    ChapterOutline,
    ChapterOutlineItem,
    Character,
    Foreshadowing,
    PlotOutline,
    QuickArc,
    ReviewDimension,
    ReviewResult,
    StoryArc,
    StyleAnalysis,
    Volume,
    StyleProfile,
    TimelineEntry,
    WorldSetting,
)

logger = logging.getLogger(__name__)

# ── 统一截断策略 ──────────────────────────────────────────

_TRUNCATE_THRESHOLD = 20000  # 超过此字符数触发截断
_CHUNK_SIZE = 7000           # 每段截取的字符数


def _truncate_chapter(content: str) -> str:
    """统一截断策略：超长章节取开头+中段+结尾。

    所有提取 Prompt 必须使用此函数，禁止各系统自行定义截断逻辑。

    Args:
        content: 章节正文。

    Returns:
        截断后的文本，或原文（如果未超长）。
    """
    if len(content) <= _TRUNCATE_THRESHOLD:
        return content

    start = content[:_CHUNK_SIZE]
    mid_start = (len(content) - _CHUNK_SIZE) // 2
    middle = content[mid_start : mid_start + _CHUNK_SIZE]
    end = content[-_CHUNK_SIZE:]
    return f"{start}\n\n... [中间部分] ...\n\n{middle}\n\n... [后续部分] ...\n\n{end}"


def _extract_json(raw: str) -> str:
    """从 LLM 输出中提取纯 JSON 字符串（委托给共享工具模块）。"""
    from utils.json_extractor import extract_json_raw
    return extract_json_raw(raw)  # 保留此别名，内部大量调用


class GenerationServiceError(Exception):
    """生成服务异常基类。"""


class GenerationService:
    """世界观 / 角色 / 剧情等生成业务编排。"""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        prompt_manager: PromptManager | None = None,
    ) -> None:
        self._llm = llm_client or LLMClient()
        self._pm = prompt_manager or PromptManager()
        # 前文摘要缓存 — 用于降级策略
        self._last_valid_summary: str | None = None
        # ── 上下文缓存 — 章节写作阶段内复用，避免重复构建 ──
        self._cached_world_ctx: str | None = None
        self._cached_chars_ctx: str | None = None
        self._cached_world_hash: str | None = None
        self._cached_chars_hash: str | None = None
        # ── 市场风向数据（从 API 路由注入）──
        self._market_context: str = ""

    def set_market_context(self, context: str) -> None:
        """设置市场风向上下文（由 API 路由在调用前注入）。"""
        self._market_context = context

    def get_world_context(self, world_setting: WorldSetting | None, budget: TokenBudget | None = None, max_len: int = 800) -> str:
        """带缓存的世界观上下文构建。数据未变时直接返回缓存。world_setting 为 None 时返回空字符串。"""
        if world_setting is None:
            return ""
        current_hash = hash(str(world_setting))
        if self._cached_world_ctx is not None and self._cached_world_hash == current_hash:
            return self._cached_world_ctx
        ctx = self._pm.build_world_context(world_setting, budget=budget, max_len=max_len)
        self._cached_world_ctx = ctx
        self._cached_world_hash = current_hash
        return ctx

    def get_characters_context(
        self,
        characters: list[Character] | None,
        budget: TokenBudget | None = None,
        current_chapter: int | None = None,
        max_len: int = 5000,
    ) -> str:
        """带缓存的角色表上下文构建。数据未变时直接返回缓存。characters 为 None 时返回空字符串。"""
        if characters is None:
            return ""
        current_hash = hash(str(characters))
        if self._cached_chars_ctx is not None and self._cached_chars_hash == current_hash:
            return self._cached_chars_ctx
        ctx = self._pm.build_characters_context(characters, budget=budget, current_chapter=current_chapter, max_len=max_len)
        self._cached_chars_ctx = ctx
        self._cached_chars_hash = current_hash
        return ctx

    def invalidate_cache(self) -> None:
        """世界观/角色数据变化时清除缓存。"""
        self._cached_world_ctx = None
        self._cached_chars_ctx = None

    # ------------------------------------------------------------------
    # 世界观生成
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # 风格分析
    # ------------------------------------------------------------------

    async def analyze_style(self, genre: str, raw_text: str) -> StyleProfile:
        """调用 LLM 分析爆款文段，返回 StyleProfile（含组合 style_prompt）。"""
        system_prompt = self._pm.build_style_analysis_system_prompt()
        user_prompt = self._pm.build_style_analysis_user_prompt(raw_text)

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"风格分析失败: {exc}") from exc

        data = self._parse_json(raw, "style_analysis")

        analysis = StyleAnalysis(
            writing_style=data.get("writing_style", ""),
            pacing=data.get("pacing", ""),
            characteristics=data.get("characteristics", ""),
        )

        # 组合 style_prompt
        style_prompt_parts = [f"文风：{analysis.writing_style}"]
        if analysis.pacing:
            style_prompt_parts.append(f"节奏：{analysis.pacing}")
        if analysis.characteristics:
            style_prompt_parts.append(f"行文特点：{analysis.characteristics}")

        return StyleProfile(
            genre=genre,
            raw_text=raw_text[:2000],
            analysis=analysis,
            style_prompt="\n".join(style_prompt_parts),
        )

    async def generate_world(
        self,
        user_input: str,
        style_hint: str = "",
        style_profile: StyleProfile | None = None,
    ) -> WorldSetting:
        """生成世界观设定。"""
        system_prompt = self._pm.build_world_system_prompt(style_hint, style_profile)
        user_prompt = self._pm.build_world_user_prompt(user_input)

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"世界观生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "world")
        return WorldSetting(
            name=data.get("name", user_input[:50]),
            novel_title=data.get("novel_title", ""),
            power_system=data.get("power_system", []),
            core_rules=data.get("core_rules", raw_text[:500]),
            historical_background=data.get("historical_background", raw_text[:500]),
            geography=data.get("geography", []),
            technological_level=data.get("technological_level"),
            cultural_features=data.get("cultural_features", []),
            world_tone=data.get("world_tone"),
        )

    # ------------------------------------------------------------------
    # 角色生成
    # ------------------------------------------------------------------

    async def generate_character(
        self,
        world_setting: WorldSetting,
        character_hint: str,
        style_profile: StyleProfile | None = None,
        male_lead_name: str | None = None,
        female_lead_name: str | None = None,
        plot_outline: PlotOutline | None = None,
        existing_characters: list[Character] | None = None,
    ) -> Character:
        """基于世界观生成角色设定。

        支持【导演模式】主角定制：
        - male_lead_name / female_lead_name 传递到 System Prompt 强制约束。
        - 当 plot_outline 存在时，AI 会同时推断 first_appearance_chapter。
        """
        world_context = self.get_world_context(world_setting)
        system_prompt = self._pm.build_character_system_prompt(
            style_profile,
            male_lead_name=male_lead_name,
            female_lead_name=female_lead_name,
        )
        user_prompt = self._pm.build_character_user_prompt(
            world_context, character_hint,
            plot=plot_outline,
            existing_characters=existing_characters,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"角色生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "character")
        return Character(
            world_id=world_setting.id,
            name=data.get("name", character_hint[:50]),
            age=data.get("age"),
            gender=data.get("gender"),
            personality=data.get("personality", []),
            occupation=data.get("occupation"),
            abilities=data.get("abilities", []),
            background_story=data.get("background_story", raw_text[:500]),
            appearance=data.get("appearance"),
            motivation=data.get("motivation", raw_text[:200]),
            faction=data.get("faction"),
            first_appearance_chapter=data.get("first_appearance_chapter"),
            first_appearance_reason=data.get("first_appearance_reason"),
        )

    async def generate_main_characters_batch(
        self,
        world_setting: WorldSetting,
        style_profile: StyleProfile | None = None,
        names: list[str] | None = None,
        plot_outline: PlotOutline | None = None,
        existing_characters: list[Character] | None = None,
    ) -> list[Character]:
        """批量生成角色 — 一次 LLM 调用生成完整人物卡数组。

        核心逻辑：
        - 若 names 非空 → AI 必须为列表中每个名字生成标准人物卡
        - 若 names 为空/None → AI 根据世界观自然衍生一男一女核心主角
        - 当 plot_outline 存在时，AI 会同时推断 first_appearance_chapter。
        """
        world_context = self.get_world_context(world_setting)
        system_prompt = self._pm.build_batch_characters_system_prompt(
            style_profile,
            names=names,
        )
        user_prompt = self._pm.build_batch_characters_user_prompt(
            world_context,
            plot=plot_outline,
            existing_characters=existing_characters,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"批量角色生成失败: {exc}") from exc

        data_list = self._parse_json(raw_text, "characters_batch")
        if isinstance(data_list, dict):
            # 兜底：如果 LLM 返回的是 {characters: [...]} 而不是纯数组
            data_list = data_list.get("characters", data_list.get("roles", [data_list]))

        if not isinstance(data_list, list):
            logger.warning("批量角色生成返回非数组，降级: %s", raw_text[:200])
            return []

        characters: list[Character] = []
        for data in data_list:
            if not data.get("name"):
                continue
            characters.append(
                Character(
                    world_id=world_setting.id,
                    name=data.get("name", "未命名"),
                    age=data.get("age"),
                    gender=data.get("gender"),
                    personality=data.get("personality", []),
                    occupation=data.get("occupation"),
                    abilities=data.get("abilities", []),
                    background_story=data.get("background_story", ""),
                    appearance=data.get("appearance"),
                    motivation=data.get("motivation"),
                    faction=data.get("faction"),
                    first_appearance_chapter=data.get("first_appearance_chapter"),
                    first_appearance_reason=data.get("first_appearance_reason"),
                )
            )

        return characters

    async def generate_extra_character(
        self,
        world_setting: WorldSetting,
        character_hint: str,
        style_profile: StyleProfile | None = None,
        plot_outline: PlotOutline | None = None,
        existing_characters: list[Character] | None = None,
    ) -> Character:
        """生成配角 — 不涉及主角核心设定约束，用户自由描述。

        当 plot_outline 存在时，AI 会同时推断 first_appearance_chapter。
        """
        world_context = self.get_world_context(world_setting)
        system_prompt = self._pm.build_extra_character_system_prompt(style_profile)
        user_prompt = self._pm.build_extra_character_user_prompt(
            world_context, character_hint,
            plot=plot_outline,
            existing_characters=existing_characters,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"配角生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "extra_character")
        return Character(
            world_id=world_setting.id,
            name=data.get("name", character_hint[:50]),
            age=data.get("age"),
            gender=data.get("gender"),
            personality=data.get("personality", []),
            occupation=data.get("occupation"),
            abilities=data.get("abilities", []),
            background_story=data.get("background_story", raw_text[:500]),
            appearance=data.get("appearance"),
            motivation=data.get("motivation", raw_text[:200]),
            faction=data.get("faction"),
            first_appearance_chapter=data.get("first_appearance_chapter"),
            first_appearance_reason=data.get("first_appearance_reason"),
        )

    # ------------------------------------------------------------------
    # 剧情大纲生成
    # ------------------------------------------------------------------

    async def generate_plot(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_hint: str,
        style_profile: StyleProfile | None = None,
        target_total_chapters: int | None = None,
    ) -> PlotOutline:
        """基于世界观和角色生成剧情大纲。

        当 target_total_chapters 不为 None 时，生成弧线级大纲（arcs）。
        """
        world_context = self.get_world_context(world_setting)
        characters_context = self.get_characters_context(characters)
        system_prompt = self._pm.build_plot_system_prompt(style_profile)
        user_prompt = self._pm.build_plot_user_prompt(
            world_context,
            characters_context,
            plot_hint,
            target_total_chapters=target_total_chapters,
        )

        # ── 第一步：LLM 生成卷结构 ──
        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"剧情生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "plot")
        volumes_data = data.get("volumes", [])
        if not isinstance(volumes_data, list):
            volumes_data = []
        logger.info(
            "LLM 返回卷结构：%d 卷, target=%s",
            len(volumes_data),
            target_total_chapters,
        )
        for _i, _v in enumerate(volumes_data):
            logger.info("  卷%d: estimated_chapters=%s", _i + 1, _v.get("estimated_chapters"))

        # ── 解析卷结构（只生成卷，不含弧） ──
        volumes: list[Volume] = []
        all_arcs: list[StoryArc] = []  # 此时为空，弧后续分步生成

        if volumes_data:
            for vi, v in enumerate(volumes_data):
                volumes.append(
                    Volume(
                        title=v.get("title", f"第{vi + 1}卷"),
                        summary=v.get("summary", ""),
                        order=vi + 1,
                        estimated_chapters=v.get("estimated_chapters", 200),
                        division_criteria=v.get("division_criteria", ""),
                        arcs=[],
                        status="active" if vi == 0 else "planned",
                    )
                )

        # ── 章数分配：后端按目标硬算，不依赖 LLM 填写的数值 ──
        if target_total_chapters and target_total_chapters > 0 and volumes:
            # LLM 返回的章数仅供参考（经常不准），后端统一按目标重算
            llm_total = sum(v.estimated_chapters for v in volumes)
            if llm_total > 0:
                scale = target_total_chapters / llm_total
                # 如果 LLM 的比例严重偏离（<50% 或 >200%），说明它完全无视了目标
                if scale < 0.5 or scale > 2.0:
                    logger.warning(
                        "LLM 章数严重偏离：LLM总=%d, 目标=%d, 比例=%.2f — 按目标重算",
                        llm_total,
                        target_total_chapters,
                        scale,
                    )
                # 按 LLM 原始比例缩放到目标总量
                remainder = target_total_chapters
                for i, v in enumerate(volumes):
                    if i < len(volumes) - 1:
                        v.estimated_chapters = max(10, round(v.estimated_chapters * scale))
                        remainder -= v.estimated_chapters
                    else:
                        v.estimated_chapters = max(10, remainder)
            else:
                # LLM 返回的章数全为 0 的极端情况：均分
                avg = target_total_chapters // len(volumes)
                for i, v in enumerate(volumes):
                    if i < len(volumes) - 1:
                        v.estimated_chapters = avg
                    else:
                        v.estimated_chapters = target_total_chapters - avg * (len(volumes) - 1)

            logger.info(
                "章数分配：%d 卷, LLM原始=%d章, 调整后=%d章",
                len(volumes),
                llm_total,
                sum(v.estimated_chapters for v in volumes),
            )

        # ── 兼容：如果 LLM 返回 acts 而非 volumes，自动转换 ──
        if not volumes:
            acts_data = data.get("acts", [])
            if acts_data:
                logger.info("LLM 返回 acts 格式，自动转换为 volumes")
                for ai, a in enumerate(acts_data):
                    # 清理标题中的「第X幕」前缀，避免卷/幕混用
                    raw_title = a.get("title", f"第{ai + 1}卷")
                    clean_title = re.sub(r"^第[一二三四五六七八九十\d]+幕[：:]\s*", "", raw_title)
                    if not clean_title.strip():
                        clean_title = raw_title
                    volumes.append(
                        Volume(
                            title=clean_title,
                            summary=a.get("summary", ""),
                            order=a.get("order", ai + 1),
                            estimated_chapters=a.get("planned_chapters", 200),
                            division_criteria="",
                            arcs=[],
                            status="active" if ai == 0 else "planned",
                        )
                    )

        # ── acts 向后兼容（仅在 volumes 也为空时保留） ──
        acts: list[Act] = []
        if not volumes:
            acts_data = data.get("acts", [])
            if not isinstance(acts_data, list) or len(acts_data) == 0:
                raise GenerationServiceError(
                    "LLM 未返回有效的卷结构（volumes/acts 均为空或格式错误）。请检查 LLM 配置或重试。"
                )
            acts = [
                Act(
                    title=a.get("title", f"第{i + 1}卷"),
                    summary=a.get("summary", ""),
                    order=a.get("order", i + 1),
                    planned_chapters=a.get("planned_chapters"),
                )
                for i, a in enumerate(acts_data)
            ]

        return PlotOutline(
            world_id=world_setting.id,
            main_characters=[ch.id for ch in characters],
            core_conflict=data.get("core_conflict", raw_text[:300]),
            volumes=volumes,
            acts=acts,
            arcs=all_arcs,
            theme=data.get("theme"),
            narrative_perspective=data.get("narrative_perspective"),
        )

    # ------------------------------------------------------------------
    # 大卷拆分算法
    # ------------------------------------------------------------------

    async def _split_oversized_volumes(
        self,
        volumes_data: list[dict],
        max_chapters_per_vol: int,
    ) -> list[dict]:
        """检查每个卷，如果章数超过上限则调用 LLM 拆分为子卷。"""
        result: list[dict] = []
        pm = PromptManager()

        for vol in volumes_data:
            chapters = vol.get("estimated_chapters", 200)
            if chapters <= max_chapters_per_vol:
                result.append(vol)
                continue

            # 需要拆分：调用 LLM 生成子卷
            title = vol.get("title", "未命名卷")
            summary = vol.get("summary", "")
            try:
                sub_data = await self._llm.generate(
                    prompt=pm.build_volume_split_user_prompt(
                        title,
                        summary,
                        chapters,
                        max_chapters_per_vol,
                    ),
                    system_prompt=pm.build_volume_split_system_prompt(),
                )
                parsed = self._parse_json(sub_data, "volume_split")
                sub_volumes = parsed.get("sub_volumes", [])

                if sub_volumes and len(sub_volumes) >= 2:
                    # 用子卷替换原卷
                    for sv in sub_volumes:
                        result.append(
                            {
                                "title": sv.get("title", title),
                                "summary": sv.get("summary", summary),
                                "estimated_chapters": sv.get("estimated_chapters", chapters // 2),
                                "division_criteria": sv.get(
                                    "division_criteria", vol.get("division_criteria", "")
                                ),
                            }
                        )
                else:
                    # LLM 拆分失败，保留原卷
                    result.append(vol)
            except Exception:
                # 拆分出错，保留原卷
                result.append(vol)

        return result

    # ------------------------------------------------------------------
    # 弧线冲突解决检查
    # ------------------------------------------------------------------

    async def check_arc_resolution(
        self,
        arc_core_conflict: str,
        arc_resolution: str,
        timeline: list[dict],
    ) -> dict:
        """检查弧线的核心冲突是否已解决。

        Args:
            arc_core_conflict: 弧线核心冲突描述
            arc_resolution: 弧线收束条件
            timeline: 最近的 timeline 条目列表

        Returns:
            {"resolved": bool, "reason": str}
        """
        recent_text = (
            "\n".join(
                f"第{t.get('chapter_number', '')}章：{t.get('summary', '')}" for t in timeline[-10:]
            )
            if timeline
            else "暂无章节记录"
        )

        prompt = self._pm.build_arc_resolution_check_prompt(
            arc_core_conflict,
            arc_resolution,
            recent_text,
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=prompt,
                system_prompt="你是一位资深小说编辑，擅长分析剧情结构。请以 JSON 格式回复。",
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"弧线冲突检查失败: {exc}") from exc

        data = self._parse_json(raw, "arc_resolution_check")
        return {
            "resolved": bool(data.get("resolved", False)),
            "reason": str(data.get("reason", "")),
        }

    # ------------------------------------------------------------------
    # 为指定卷生成弧线（分步生成第二步）
    # ------------------------------------------------------------------

    async def generate_arcs_for_volume(
        self,
        volume: Volume,
        world_setting: WorldSetting,
        characters: list[Character],
        target_total_chapters: int,
        novel_summary: dict | None = None,
        arc_summaries: list[dict] | None = None,
        timeline: list[dict] | None = None,
        volume_order: int = 1,
        estimated_chapters: int = 200,
        start_chapter: int = 1,
        all_volumes: list[dict] | None = None,
    ) -> list[dict]:
        """为指定卷生成弧线结构。

        Args:
            volume: 卷信息
            world_setting: 世界观
            characters: 角色列表
            target_total_chapters: 全书预期章数
            novel_summary: 全书摘要
            arc_summaries: 已完成弧线的摘要列表（含伏笔记录）
            timeline: 最近的 timeline 条目
            volume_order: 卷序号
            estimated_chapters: 本卷预计章数
            all_volumes: 全书所有卷的摘要信息（含 order/title/summary/estimated_chapters）

        Returns:
            弧线字典列表
        """
        world_ctx = self.get_world_context(world_setting, max_len=800)
        end_chapter = start_chapter + estimated_chapters
        chars_ctx = self.get_characters_context(characters, max_len=1500, current_chapter=end_chapter)

        # 全书摘要
        novel_summary_text = (
            novel_summary.get("summary", "暂无全书摘要") if novel_summary else "暂无全书摘要"
        )

        # 构建全书卷结构概览
        all_volumes_text = "暂无全书卷结构"
        if all_volumes and len(all_volumes) > 1:
            vol_lines = []
            for v in all_volumes:
                marker = " ◀ 当前卷" if v.get("order") == volume_order else ""
                vol_lines.append(
                    f"第{v.get('order', '?')}卷「{v.get('title', '')}」（约{v.get('estimated_chapters', '?')}章）："
                    f"{v.get('summary', '无概要')[:300]}{marker}"
                )
            all_volumes_text = "\n".join(vol_lines)

        # 前面弧线摘要
        previous_arcs_text = "暂无已完成弧线"
        foreshadowing_text = "暂无伏笔记录"
        if arc_summaries:
            arcs_lines = []
            foreshadow_lines = []
            for a in arc_summaries:
                arcs_lines.append(
                    f"弧线「{a.get('arc_title', '')}」（第{a.get('start_chapter', '')}-{a.get('end_chapter', '')}章）：{a.get('summary', '')[:400]}"
                )
                planted = a.get("foreshadowing_planted", [])
                resolved = a.get("foreshadowing_resolved", [])
                if planted:
                    foreshadow_lines.append(
                        f"「{a.get('arc_title', '')}」埋下的伏笔：{'；'.join(planted)}"
                    )
                if resolved:
                    foreshadow_lines.append(
                        f"「{a.get('arc_title', '')}」回收的伏笔：{'；'.join(resolved)}"
                    )
            previous_arcs_text = "\n".join(arcs_lines)
            if foreshadow_lines:
                foreshadowing_text = "\n".join(foreshadow_lines)

        system_prompt = self._pm.build_volume_arc_generation_system_prompt()
        user_prompt = self._pm.build_volume_arc_generation_user_prompt(
            world_context=world_ctx,
            characters_context=chars_ctx,
            volume_title=volume.title,
            volume_summary=volume.summary,
            division_criteria=volume.division_criteria,
            volume_order=volume_order,
            estimated_chapters=estimated_chapters,
            novel_summary_text=novel_summary_text,
            previous_arcs_text=previous_arcs_text,
            foreshadowing_text=foreshadowing_text,
            start_chapter=start_chapter,
            all_volumes_text=all_volumes_text,
        )

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt)
        except LLMClientError as exc:
            raise GenerationServiceError(f"卷弧线生成失败: {exc}") from exc

        data = self._parse_json(raw, "volume_arcs")
        arcs_data = data.get("arcs", [])
        if not isinstance(arcs_data, list) or len(arcs_data) == 0:
            raise GenerationServiceError(
                "LLM 未返回有效的弧线结构（arcs 为空或格式错误）。请检查 LLM 配置或重试。"
            )

        arcs_out = []
        for i, a in enumerate(arcs_data):
            arc_planned = a.get("planned_chapters", estimated_chapters // max(1, len(arcs_data)))

            # 解析阶段里程碑
            phases_raw = a.get("phases", [])
            phases = []
            if phases_raw:
                for pi, p in enumerate(phases_raw):
                    phases.append(
                        {
                            "phase_order": p.get("phase_order", pi + 1),
                            "title": p.get("title", f"阶段{pi + 1}"),
                            "start_offset": p.get("start_offset", 0),
                            "end_offset": p.get("end_offset", arc_planned),
                            "narrative_task": p.get("narrative_task", ""),
                            "forbidden_rush": p.get("forbidden_rush", ""),
                        }
                    )
            # 降级：LLM 未输出 phases 时，生成默认 3 阶段
            if not phases:
                third = max(1, arc_planned // 3)
                phases = [
                    {
                        "phase_order": 1,
                        "title": "铺垫引入",
                        "start_offset": 0,
                        "end_offset": third,
                        "narrative_task": "建立场景、引入矛盾萌芽、展开角色关系",
                        "forbidden_rush": "禁止直接推进核心冲突",
                    },
                    {
                        "phase_order": 2,
                        "title": "发展深化",
                        "start_offset": third,
                        "end_offset": third * 2,
                        "narrative_task": "深化冲突、推高紧张度、展开角色抉择",
                        "forbidden_rush": "禁止提前解决核心冲突",
                    },
                    {
                        "phase_order": 3,
                        "title": "高潮收束",
                        "start_offset": third * 2,
                        "end_offset": arc_planned,
                        "narrative_task": "推向冲突爆发点、收拢支线、完成弧线收束",
                        "forbidden_rush": "",
                    },
                ]

            arcs_out.append(
                {
                    "title": a.get("title", f"弧线{i + 1}"),
                    "summary": a.get("summary", ""),
                    "planned_chapters": arc_planned,
                    "core_conflict": a.get("core_conflict", ""),
                    "key_characters": a.get("key_characters", []),
                    "resolution": a.get("resolution", ""),
                    "foreshadowing_to_resolve": a.get("foreshadowing_to_resolve", []),
                    "foreshadowing_to_plant": a.get("foreshadowing_to_plant", []),
                    "phases": phases,
                    "emotional_arc": a.get("emotional_arc", ""),
                }
            )
        return arcs_out

    # ------------------------------------------------------------------
    # 为单个弧线生成阶段里程碑
    # ------------------------------------------------------------------

    async def generate_phases_for_arc(
        self,
        arc: StoryArc,
        world_setting: WorldSetting,
        characters: list[Character],
        style_profile: StyleProfile | None = None,
    ) -> list[dict]:
        """为单个弧线生成阶段里程碑。

        Args:
            arc: 故事弧线
            world_setting: 世界观
            characters: 角色列表
            style_profile: 风格配置（可选）

        Returns:
            阶段里程碑字典列表
        """
        world_ctx = self.get_world_context(world_setting, max_len=800)
        chars_ctx = self.get_characters_context(characters, max_len=1500, current_chapter=arc.start_chapter + arc.planned_chapters)

        system_prompt = self._pm.build_phases_for_arc_system_prompt()
        user_prompt = self._pm.build_phases_for_arc_user_prompt(
            arc_title=arc.title,
            arc_summary=arc.summary or "",
            arc_core_conflict=arc.core_conflict or "",
            arc_resolution=arc.resolution or "",
            arc_planned_chapters=arc.planned_chapters,
            arc_key_characters=arc.key_characters or [],
            world_context=world_ctx,
            characters_context=chars_ctx,
        )

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt)
        except LLMClientError as exc:
            raise GenerationServiceError(f"阶段里程碑生成失败: {exc}") from exc

        data = self._parse_json(raw, "phases_for_arc")
        phases_raw = data.get("phases", [])

        if not isinstance(phases_raw, list) or len(phases_raw) == 0:
            # 降级：生成默认 3 阶段
            third = max(1, arc.planned_chapters // 3)
            return [
                {
                    "phase_order": 1,
                    "title": "铺垫引入",
                    "start_offset": 0,
                    "end_offset": third,
                    "narrative_task": "建立场景、引入矛盾萌芽、展开角色关系",
                    "forbidden_rush": "禁止直接推进核心冲突",
                },
                {
                    "phase_order": 2,
                    "title": "发展深化",
                    "start_offset": third,
                    "end_offset": third * 2,
                    "narrative_task": "深化冲突、推高紧张度、展开角色抉择",
                    "forbidden_rush": "禁止提前解决核心冲突",
                },
                {
                    "phase_order": 3,
                    "title": "高潮收束",
                    "start_offset": third * 2,
                    "end_offset": arc.planned_chapters,
                    "narrative_task": "推向冲突爆发点、收拢支线、完成弧线收束",
                    "forbidden_rush": "",
                },
            ]

        # 解析阶段里程碑
        phases = []
        for pi, p in enumerate(phases_raw):
            phases.append(
                {
                    "phase_order": p.get("phase_order", pi + 1),
                    "title": p.get("title", f"阶段{pi + 1}"),
                    "start_offset": p.get("start_offset", 0),
                    "end_offset": p.get("end_offset", arc.planned_chapters),
                    "narrative_task": p.get("narrative_task", ""),
                    "forbidden_rush": p.get("forbidden_rush", ""),
                }
            )

        return phases

    # ------------------------------------------------------------------
    # 时间线与记忆系统 — 记忆提取引擎
    # ------------------------------------------------------------------

    async def extract_chapter_metadata(
        self,
        chapter_content: str,
        chapter_number: int,
        world_setting: WorldSetting | None = None,
        characters: list[Character] | None = None,
        character_names: list[str] | None = None,
        existing_foreshadowing: list[str] | None = None,
        plot: PlotOutline | None = None,
    ) -> dict:
        """保存后一次性提取全部元数据：时间线 + 衔接摘要 + 伏笔 + 角色状态。

        合并原 generate_timeline_update / generate_structured_prev_summary /
        ForeshadowingService.extract_from_chapter / StateExtractionService.extract
        为单次 LLM 调用，章节正文只发送一遍。

        world_setting 和 characters 为可选参数，传入时注入辅助上下文帮助 LLM 理解。
        plot 为可选参数，传入时同时为伏笔推荐回收目标（卷→弧→里程碑）。

        Returns:
            包含以下字段的 dict:
            - summary, state_changes, scene_location, emotional_state,
              cliffhanger, pending_actions, tension_level (时间线)
            - structured_prev_summary (衔接摘要)
            - foreshadowing_updates (伏笔更新列表)
            - character_changes (角色状态变化列表)
            - _metrics: {"elapsed": float, "prompt_tokens": int, "completion_tokens": int}
        """
        start_time = time.perf_counter()
        world_ctx = self.get_world_context(world_setting)
        char_ctx = self.get_characters_context(characters)

        char_hint = ""
        if character_names:
            char_hint = f"\n已知角色列表：{'、'.join(character_names[:30])}"

        foreshadow_hint = ""
        if existing_foreshadowing:
            foreshadow_hint = (
                "\n\n以下是已存在的未解决伏笔，请判断本章是否推进了其中任何一条：\n"
                + "\n".join(f"- {f}" for f in existing_foreshadowing[:20])
            )

        # 卷弧线信息（有 plot 时为伏笔回收推荐提供上下文）
        volume_info = self._get_volume_info(plot) if plot else ""
        arc_info = self._get_arc_info(plot) if plot else ""
        has_plot_context = bool(volume_info and arc_info)

        # 使用 PromptManager 统一构建 Prompt
        system_prompt = self._pm.build_extraction_system_prompt(
            has_plot_context=has_plot_context,
        )

        # 构建上下文（可选）
        context_block = ""
        if world_ctx:
            context_block += f"【世界观背景】\n{world_ctx[:800]}\n\n"
        if char_ctx:
            context_block += f"【主要角色】\n{char_ctx[:1500]}\n"

        # 卷弧线上下文（可选）
        plot_block = ""
        if has_plot_context:
            plot_block = f"\n【卷结构信息】\n{volume_info}\n\n【弧线信息】\n{arc_info}\n"

        user_prompt = self._pm.build_extraction_user_prompt(
            context_block=context_block,
            char_hint=char_hint,
            foreshadow_hint=foreshadow_hint,
            plot_block=plot_block,
            chapter_number=chapter_number,
            chapter_content=chapter_content,
        )

        try:
            raw, usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"章节元数据提取失败: {exc}") from exc

        elapsed = time.perf_counter() - start_time
        data = self._parse_json(raw, "chapter_metadata")
        data["_metrics"] = {
            "elapsed": round(elapsed, 2),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
        }
        return data

    async def generate_timeline_update(
        self,
        chapter_content: str,
        chapter_number: int,
        world_setting: WorldSetting,
        characters: list[Character],
    ) -> TimelineEntry:
        """[DEPRECATED] 请使用 extract_chapter_metadata() 替代。

        本方法将在未来版本中删除。extract_chapter_metadata() 已包含所有 timeline 字段，
        且使用统一的 Prompt Schema。

        调用大模型阅读刚生成的章节正文，提取【本章剧情摘要】和【关键状态变更】。
        """
        world_ctx = self.get_world_context(world_setting)
        char_ctx = self.get_characters_context(characters)

        system_prompt = (
            "你是一位资深小说编辑与剧情分析师。"
            "你的任务是从给定的小说章节正文中，精准提取以下关键信息：\n\n"
            "1. 本章剧情摘要 — 用 300~800 字概括本章全部关键剧情，必须涵盖：\n"
            "   - 所有出场角色及其行为\n"
            "   - 所有情节转折点和冲突\n"
            "   - 所有获得/失去的物品、能力、信息\n"
            "   - 章节结局状态\n"
            "   摘要是后续章节的唯一记忆来源，遗漏任何关键信息都会导致剧情矛盾。\n"
            "   请写得详细具体，不要过度压缩，宁可写多也不要遗漏关键情节。\n\n"
            "2. 关键状态变更 — 列出本章中发生的不可逆变化，"
            "例如：角色死亡、获得宝物、突破境界、势力覆灭、重大真相揭露、关系变化等。\n"
            "   请用简洁的分号分隔多个变更，不要遗漏。\n\n"
            "3. 结尾场景地点 — 本章最后场景发生的具体地点（如「天玄宗·后山密林」）。\n\n"
            "4. 结尾情绪基调 — 本章结尾的整体情绪氛围（如「紧张压抑」「悲壮决绝」「悬念迭起」）。\n\n"
            "5. 结尾悬念/钩子 — 本章结尾留下的悬念、疑问或吸引读者继续阅读的钩子。\n"
            "   如果本章结尾是开放式或没有明显悬念，留空即可。\n\n"
            "6. 未完成动作 — 本章结束时正在进行但尚未完成的动作或待解决的事项。\n"
            "   例如：角色正要进入某个地方、对话正在进行中、战斗尚未结束等。\n"
            "   如果本章已经完整收束，留空即可。\n\n"
            "7. 本章张力等级 — 根据本章内容判断整体张力等级（1-5的整数）：\n"
            "   1=纯日常/氛围描写，2=轻度铺垫/闲聊/内心戏，3=正常推进/转折，\n"
            "   4=冲突/对峙/危机，5=高潮/生死决战/大反转\n\n"
            "请严格按 JSON 格式输出，不要包含 Markdown 代码块标记。"
        )
        # 统一截断策略：超长章节取开头+中段+结尾
        chapter_text = _truncate_chapter(chapter_content)

        user_prompt = (
            f"【世界观背景】\n{world_ctx[:800]}\n\n"
            f"【主要角色】\n{char_ctx[:1500]}\n\n"
            f"【第 {chapter_number} 章正文】\n{chapter_text}\n\n"
            f"请仔细阅读以上完整章节，输出以下 JSON：\n"
            f'{{"summary":"本章剧情摘要（300-800字，必须涵盖所有出场角色、关键转折、重要获得/失去、结局状态，写得详细具体不要过度压缩）",'
            f'"state_changes":"关键状态变更（所有不可逆变化，用；分隔）",'
            f'"scene_location":"结尾场景地点（具体地点，如「天玄宗·后山密林」）",'
            f'"emotional_state":"结尾情绪基调（如「紧张压抑」「悲壮决绝」「悬念迭起」）",'
            f'"cliffhanger":"结尾悬念/钩子（吸引读者继续阅读的悬念，无则留空）",'
            f'"pending_actions":"未完成动作/待解决事项（无则留空）",'
            f'"tension_level":数字1-5}}'
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=2048,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"时间线记忆提取失败: {exc}") from exc

        data = self._parse_json(raw, "timeline_update")
        tension_level = data.get("tension_level", 3)
        if not (1 <= tension_level <= 5):
            tension_level = 3
        return TimelineEntry(
            chapter_number=chapter_number,
            summary=data.get("summary", chapter_content[:500]),
            state_changes=data.get("state_changes", ""),
            scene_location=data.get("scene_location", ""),
            emotional_state=data.get("emotional_state", ""),
            cliffhanger=data.get("cliffhanger", ""),
            pending_actions=data.get("pending_actions", ""),
            tension_level=tension_level,
        )

    async def generate_structured_prev_summary(
        self,
        chapter_content: str,
        chapter_number: int,
    ) -> str:
        """从刚生成的章节正文中提取结构化前文摘要，供下一章生成使用。

        与 generate_timeline_update 不同，本方法专注于生成「下一章需要知道什么」的
        衔接信息，输出为结构化文本而非 JSON。

        降级策略：优先使用缓存的上一次成功摘要，而非简单截取末尾。
        """
        # 统一截断策略：超长章节取开头+中段+结尾
        chapter_text = _truncate_chapter(chapter_content)

        system_prompt = self._pm.build_structured_prev_summary_system_prompt()
        user_prompt = self._pm.build_structured_prev_summary_user_prompt(chapter_number, chapter_text)

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=2048,
            )
            result = raw.strip()
            # 成功时缓存结果
            self._last_valid_summary = result
            return result
        except LLMClientError as exc:
            logger.warning("结构化前文摘要生成失败: %s", exc)
            # 降级策略：优先使用缓存，否则截取末尾
            if self._last_valid_summary:
                logger.info("使用缓存的前文摘要作为降级")
                return f"[缓存，可能与最新章节有偏差]\n{self._last_valid_summary}"
            else:
                logger.info("无缓存，降级为末尾截取")
                return chapter_content[-500:] if len(chapter_content) > 500 else chapter_content

    # ------------------------------------------------------------------
    # 分层记忆系统 — 卷级摘要 & 全书摘要生成
    # ------------------------------------------------------------------

    async def generate_volume_summary(
        self,
        volume_number: int,
        start_chapter: int,
        end_chapter: int,
        chapter_summaries: list[dict],
        world_setting: WorldSetting | None = None,
    ) -> dict:
        """将 10-20 章的详细摘要合并为卷级摘要（400-800 字）。

        Args:
            volume_number: 卷序号
            start_chapter: 起始章节号
            end_chapter: 结束章节号
            chapter_summaries: 本卷各章的摘要列表 [{chapter_number, summary, state_changes}]
            world_setting: 可选的世界观设定（辅助 LLM 理解上下文）

        Returns:
            {title, summary, key_events}
        """
        chapters_text = "\n".join(
            f"第{c['chapter_number']}章：{c.get('summary', '')} | 状态：{c.get('state_changes', '')}"
            for c in chapter_summaries
        )

        system_prompt = self._pm.build_volume_summary_system_prompt()
        user_prompt = self._pm.build_volume_summary_user_prompt(start_chapter, end_chapter, chapters_text)

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt, max_tokens=2048)
        except LLMClientError as exc:
            raise GenerationServiceError(f"卷级摘要生成失败: {exc}") from exc

        data = self._parse_json(raw, "volume_summary")
        return {
            "volume_number": volume_number,
            "start_chapter": start_chapter,
            "end_chapter": end_chapter,
            "title": data.get("title", f"第{volume_number}卷"),
            "summary": data.get("summary", ""),
            "key_events": data.get("key_events", []),
        }

    async def generate_novel_summary(
        self,
        title: str,
        genre: str,
        total_chapters: int,
        volume_summaries: list[dict],
        world_description: str = "",
    ) -> dict:
        """基于卷级摘要生成全书级摘要（200-400 字）。

        Args:
            title: 书名
            genre: 类型
            total_chapters: 当前总章数
            volume_summaries: 卷级摘要列表 [{volume_number, title, summary}]
            world_description: 世界观描述（可选）

        Returns:
            {title, summary, genre, total_chapters}
        """
        volumes_text = "\n".join(
            f"第{v['volume_number']}卷《{v.get('title', '')}》：{v.get('summary', '')}"
            for v in volume_summaries
        )

        system_prompt = self._pm.build_novel_summary_system_prompt()
        user_prompt = self._pm.build_novel_summary_user_prompt(
            title, genre, total_chapters, volumes_text, world_description
        )

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt, max_tokens=2048)
        except LLMClientError as exc:
            raise GenerationServiceError(f"全书摘要生成失败: {exc}") from exc

        data = self._parse_json(raw, "novel_summary")
        return {
            "title": title,
            "summary": data.get("summary", ""),
            "genre": genre,
            "total_chapters": total_chapters,
        }

    # ------------------------------------------------------------------
    # 弧线续写引擎 (Arc Continuation Engine)
    # ------------------------------------------------------------------

    async def generate_arc_continuation(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        timeline: list[TimelineEntry],
        volume_summaries: list[dict],
        novel_summary: dict | None,
        current_arcs: list[dict],
        next_arc_order: int,
        next_start_chapter: int,
        user_direction: str = "",
    ) -> dict:
        """基于全书状态生成下一个故事弧线规划。

        Args:
            world_setting: 世界观设定
            characters: 角色列表
            plot_outline: 剧情大纲
            timeline: 全量 timeline
            volume_summaries: 卷级摘要列表
            novel_summary: 全书摘要
            current_arcs: 已规划的弧线列表
            next_arc_order: 新弧线序号
            next_start_chapter: 新弧线起始章节号

        Returns:
            新的 StoryArc 字典
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        pm = PromptManager

        # 构建上下文
        world_ctx = pm.build_world_context(world_setting, budget=budget)
        chars_ctx = pm.build_characters_context(characters, budget=budget)

        # 全书摘要
        novel_summary_text = ""
        if novel_summary and novel_summary.get("summary"):
            novel_summary_text = novel_summary["summary"]

        # 最近 3 卷摘要
        recent_volumes = volume_summaries[-3:] if volume_summaries else []
        recent_volumes_text = (
            "\n".join(
                f"第{v.get('volume_number', '')}卷《{v.get('title', '')}》：{v.get('summary', '')}"
                for v in recent_volumes
            )
            if recent_volumes
            else "暂无卷级摘要"
        )

        # 最近 10 章 timeline
        recent_tl = timeline[-10:] if timeline else []
        recent_timeline_text = (
            "\n".join(
                f"第{t.chapter_number}章：{t.summary}"
                + (f" | {t.state_changes}" if t.state_changes else "")
                for t in recent_tl
            )
            if recent_tl
            else "暂无章节记录"
        )

        # 已规划弧线
        current_arcs_text = (
            "\n".join(
                f"弧线{a.get('order', '')}「{a.get('title', '')}」：{a.get('summary', '')[:300]} [{a.get('status', '')}]"
                for a in current_arcs
            )
            if current_arcs
            else "尚无已规划弧线"
        )

        system_prompt = pm.build_arc_continuation_system_prompt()
        user_prompt = pm.build_arc_continuation_user_prompt(
            world_ctx,
            chars_ctx,
            novel_summary_text,
            recent_volumes_text,
            recent_timeline_text,
            current_arcs_text,
            next_arc_order,
            next_start_chapter,
            user_direction=user_direction,
        )

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt)
        except LLMClientError as exc:
            raise GenerationServiceError(f"弧线续写规划生成失败: {exc}") from exc

        data = self._parse_json(raw, "arc_continuation")
        return {
            "title": data.get("title", f"第{next_arc_order}弧线"),
            "summary": data.get("summary", ""),
            "order": next_arc_order,
            "planned_chapters": data.get("planned_chapters", 50),
            "start_chapter": next_start_chapter,
            "end_chapter": None,
            "status": "planned",
            "core_conflict": data.get("core_conflict", ""),
            "key_characters": data.get("key_characters", []),
            "resolution": data.get("resolution", ""),
        }

    async def generate_arc_summary(
        self,
        arc: dict,
        chapter_summaries: list[dict],
        planned_foreshadowing: list[str] | None = None,
    ) -> dict:
        """将一个完整弧线（50-100章）的剧情压缩为弧线级摘要（含伏笔记录）。

        Args:
            arc: 弧线信息 {title, start_chapter, end_chapter}
            chapter_summaries: 本弧线内各章的摘要列表
            planned_foreshadowing: 本弧线计划要埋下的伏笔

        Returns:
            ArcSummary 字典
        """
        chapters_text = "\n".join(
            f"第{c.get('chapter_number', '')}章：{c.get('summary', '')}"
            + (f" | {c.get('state_changes', '')}" if c.get("state_changes") else "")
            for c in chapter_summaries
        )

        system_prompt = PromptManager.build_arc_summary_with_foreshadowing_system_prompt()
        user_prompt = PromptManager.build_arc_summary_with_foreshadowing_user_prompt(
            arc.get("title", ""),
            arc.get("start_chapter", 1),
            arc.get("end_chapter", 1),
            chapters_text,
            planned_foreshadowing or [],
        )

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt, max_tokens=4096)
        except LLMClientError as exc:
            raise GenerationServiceError(f"弧线级摘要生成失败: {exc}") from exc

        data = self._parse_json(raw, "arc_summary")
        return {
            "arc_id": arc.get("id", ""),
            "arc_title": arc.get("title", ""),
            "start_chapter": arc.get("start_chapter", 1),
            "end_chapter": arc.get("end_chapter", 1),
            "summary": data.get("summary", ""),
            "key_events": data.get("key_events", []),
            "character_arcs": data.get("character_arcs", []),
            "foreshadowing_planted": data.get("foreshadowing_planted", []),
            "foreshadowing_resolved": data.get("foreshadowing_resolved", []),
        }

    # ------------------------------------------------------------------
    # 章内细纲生成（路线 B 第一步）
    # ------------------------------------------------------------------

    async def generate_chapter_outline(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        previous_summary: str = "",
        chapter_number: int = 1,
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
    ) -> ChapterOutline:
        """生成章内细纲：AI 根据当前进度生成 3~4 个细分情节小节。

        target_total_chapters: 预期完结章数，用于节奏控制指令注入。
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=chapter_number
        )
        plot_ctx = self._pm.build_plot_context(plot_outline, budget=budget)
        system_prompt = self._pm.build_chapter_outline_system_prompt(
            style_profile,
            timeline,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
            market_context=self._market_context,
        )
        user_prompt = self._pm.build_chapter_outline_user_prompt(
            world_ctx,
            chars_ctx,
            plot_ctx,
            previous_summary,
            chapter_number,
            target_total_chapters,
            words_per_chapter=words_per_chapter,
            current_arc=current_arc,
            budget=budget,
            timeline=timeline,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                response_format={"type": "json_object"},
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"章内细纲生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "chapter_outline")
        items_data = data.get("items", [])
        items = [
            ChapterOutlineItem(
                order=it.get("order", i + 1),
                title=it.get("title", f"小节 {i + 1}"),
                description=it.get("description", ""),
                tension_level=it.get("tension_level", 3),
                event_type=it.get("event_type", "SIDE_EVENT"),
                goal=it.get("goal", ""),
                conflict=it.get("conflict", ""),
            )
            for i, it in enumerate(items_data)
        ]

        chapter_tension = data.get("chapter_tension", 3)
        # 校验范围
        if not (1 <= chapter_tension <= 5):
            chapter_tension = 3

        if not items:
            # 降级：根据张力等级生成默认细纲
            if chapter_tension <= 2:
                items = [
                    ChapterOutlineItem(order=1, title="氛围铺展", description="环境描写与角色日常", tension_level=1, event_type="MAIN_EVENT", goal="营造氛围"),
                    ChapterOutlineItem(order=2, title="角色互动", description="轻松对话或内心独白", tension_level=2, event_type="SIDE_EVENT", goal="人物塑造"),
                ]
            else:
                items = [
                    ChapterOutlineItem(order=1, title="开篇引入", description="引入本章场景和冲突", tension_level=3, event_type="MAIN_EVENT", goal="推进剧情"),
                    ChapterOutlineItem(order=2, title="情节发展", description="推进本章核心情节", tension_level=3, event_type="SIDE_EVENT", goal="丰富细节"),
                    ChapterOutlineItem(order=3, title="高潮转折", description="本章高潮部分", tension_level=4, event_type="DETAIL", goal="情绪渲染"),
                    ChapterOutlineItem(order=4, title="收尾悬念", description="为下一章埋下伏笔", tension_level=3, event_type="DETAIL", goal="埋下伏笔"),
                ]

        # Soft Audit：自动修复轻度违规
        from services.chapter_capacity import soft_audit
        items_dicts = [it.model_dump() for it in items]
        audit_result = soft_audit(items_dicts, words_per_chapter, chapter_tension)
        if audit_result.status == "AUTO_FIXED":
            logger.info("Soft Audit 修复: %s", audit_result.fixes_applied)
            items = [
                ChapterOutlineItem(**it) for it in audit_result.items
            ]

        return ChapterOutline(
            chapter_number=chapter_number,
            title=data.get("title", f"第 {chapter_number} 章"),
            items=items,
            chapter_tension=chapter_tension,
        )

    # ------------------------------------------------------------------
    # 基于细纲扩写正文（路线 B 第二步）
    # ------------------------------------------------------------------

    async def generate_chapter_from_outline(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        previous_summary: str,
        chapter_number: int,
        chapter_outline: ChapterOutline,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        temp_injection: str | None = None,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
        character_states_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        story_context: str = "",
        relationship_context: str = "",
    ) -> Chapter:
        """基于用户确认/编辑后的章内细纲，生成章节正文。

        支持【导演模式】临时加戏：
        - temp_injection 传递到 System Prompt 注入临时加戏指令。

        AI 严格顺着每个小节深度扩写，强制卡死字数到 words_per_chapter 左右。
        """
        # Hard Audit：扩写前守门员
        from services.chapter_capacity import hard_audit
        items_dicts = [it.model_dump() for it in chapter_outline.items]
        audit_result = hard_audit(items_dicts, words_per_chapter, chapter_outline.chapter_tension)
        if audit_result.status == "FAIL":
            violations_str = "；".join(audit_result.violations)
            suggestions_str = "；".join(audit_result.fixes_applied)
            raise GenerationServiceError(
                f"细纲容量超载，无法扩写。问题：{violations_str}。建议：{suggestions_str}"
            )

        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=chapter_number
        )
        plot_ctx = self._pm.build_plot_context(
            plot_outline, budget=budget,
            chapter_number=chapter_number, total_chapters=target_total_chapters,
        )
        system_prompt = self._pm.build_chapter_system_prompt(
            style_profile,
            timeline,
            temp_injection=temp_injection,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
            character_states_context=character_states_context,
            foreshadowing_context=foreshadowing_context,
            smart_context=smart_context,
            story_context=story_context,
            relationship_context=relationship_context,
            market_context=self._market_context,
        )
        user_prompt = self._pm.build_chapter_from_outline_user_prompt(
            world_ctx,
            chars_ctx,
            plot_ctx,
            previous_summary,
            chapter_number,
            chapter_outline,
            target_total_chapters,
            words_per_chapter,
            current_arc=current_arc,
            budget=budget,
            timeline=timeline,
        )

        # 单章扩写所需的最大输出 tokens
        # 中文字符 ≈ 1.5~2 tokens/字，系数用 2.5 确保够用
        single_max_tokens = max(8192, int(words_per_chapter * 2.5))

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                response_format={"type": "json_object"},
                max_tokens=single_max_tokens,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"章节扩写失败: {exc}") from exc

        data = self._parse_json(raw_text, "chapter_from_outline")
        content = data.get("content", raw_text)

        # 字数校验：如果严重不足，在日志中警告
        actual_word_count = len(content)
        if actual_word_count < words_per_chapter * 0.5:
            logger.warning(
                "章节扩写字数严重不足: target=%d, actual=%d, ratio=%.1f%%",
                words_per_chapter,
                actual_word_count,
                actual_word_count / words_per_chapter * 100,
            )

        return Chapter(
            plot_id=plot_outline.id,
            chapter_number=chapter_number,
            title=data.get("title", f"第 {chapter_number} 章"),
            content=content,
            word_count=actual_word_count,
            summary=data.get("summary"),
            status="completed",
        )

    # ------------------------------------------------------------------
    # 基于细纲扩写 — 流式版
    # ------------------------------------------------------------------

    async def generate_chapter_from_outline_stream(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        previous_summary: str,
        chapter_number: int,
        chapter_outline: ChapterOutline,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        temp_injection: str | None = None,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
        character_states_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        story_context: str = "",
        relationship_context: str = "",
    ) -> AsyncGenerator[dict[str, object], None]:
        """基于章内细纲流式扩写正文，逐 chunk yield SSE 事件。

        与 generate_chapter_from_outline 相同逻辑，但使用纯文本流式输出。
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=chapter_number
        )
        plot_ctx = self._pm.build_plot_context(
            plot_outline, budget=budget,
            chapter_number=chapter_number, total_chapters=target_total_chapters,
        )
        system_prompt = self._pm.build_chapter_system_prompt(
            style_profile,
            timeline,
            temp_injection=temp_injection,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
            character_states_context=character_states_context,
            foreshadowing_context=foreshadowing_context,
            smart_context=smart_context,
            story_context=story_context,
            relationship_context=relationship_context,
            market_context=self._market_context,
        )
        user_prompt = self._pm.build_chapter_from_outline_stream_prompt(
            world_ctx,
            chars_ctx,
            plot_ctx,
            previous_summary,
            chapter_number,
            chapter_outline,
            target_total_chapters,
            words_per_chapter,
            current_arc=current_arc,
            budget=budget,
            timeline=timeline,
        )

        full_content = ""
        single_max_tokens = max(8192, int(words_per_chapter * 2.5))
        try:
            async for delta in self._llm.generate_stream(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=single_max_tokens,
            ):
                full_content += delta
                yield {"type": "chunk", "content": delta}
        except LLMClientError as exc:
            logger.exception("细纲扩写流式生成失败")
            yield {"type": "error", "message": str(exc)}
            return

        title = f"第 {chapter_number} 章"
        lines = full_content.strip().split("\n", 1)
        if lines and lines[0].startswith("第"):
            title = lines[0].strip()

        yield {
            "type": "done",
            "title": title,
            "word_count": len(full_content),
        }

    # ------------------------------------------------------------------
    # 章节生成（原有 — 非流式）
    # ------------------------------------------------------------------

    async def generate_chapter(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        previous_summary: str = "",
        chapter_number: int = 1,
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        temp_injection: str | None = None,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
        character_states_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        story_context: str = "",
        relationship_context: str = "",
        style_references: str = "",
    ) -> Chapter:
        """基于世界观、角色和剧情节点生成章节内容。

        支持【导演模式】临时加戏：
        - temp_injection 传递到 System Prompt 注入临时加戏指令。

        timeline: 历史时间线，注入 System Prompt 作为既定事实约束。
        target_total_chapters: 预期完结章数，注入节奏控制指令。

        超长篇质量保障：
        - character_states_context: 角色当前状态上下文
        - foreshadowing_context: 未解决伏笔清单
        - smart_context: 智能检索的相关历史上下文
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=chapter_number
        )
        plot_ctx = self._pm.build_plot_context(
            plot_outline, budget=budget,
            chapter_number=chapter_number, total_chapters=target_total_chapters,
        )
        system_prompt = self._pm.build_chapter_system_prompt(
            style_profile,
            timeline,
            temp_injection=temp_injection,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
            character_states_context=character_states_context,
            foreshadowing_context=foreshadowing_context,
            smart_context=smart_context,
            story_context=story_context,
            relationship_context=relationship_context,
            style_references=style_references,
            market_context=self._market_context,
            chapter_number=chapter_number,
        )
        user_prompt = self._pm.build_chapter_user_prompt(
            world_ctx,
            chars_ctx,
            plot_ctx,
            previous_summary,
            chapter_number,
            target_total_chapters,
            current_arc=current_arc,
            budget=budget,
            timeline=timeline,
        )

        # 单章生成所需的最大输出 tokens
        # 中文字符 ≈ 1.5~2 tokens/字，系数用 2.5 确保够用
        single_max_tokens = max(8192, int(words_per_chapter * 2.5))

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
                response_format={"type": "json_object"},
                max_tokens=single_max_tokens,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"章节生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "chapter")
        content = data.get("content", raw_text)

        return Chapter(
            plot_id=plot_outline.id,
            chapter_number=chapter_number,
            title=data.get("title", f"第 {chapter_number} 章"),
            content=content,
            word_count=len(content),
            summary=data.get("summary"),
            status="completed",
        )

    # ------------------------------------------------------------------
    # 本书简介生成 (Book Description) — 步 3：剧情大纲页面
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # 书名再生 (Regenerate Novel Title)
    # ------------------------------------------------------------------

    async def generate_novel_title(
        self,
        world_setting: WorldSetting,
        style_profile: StyleProfile | None,
        characters: list[Character],
        plot_outline: PlotOutline | None,
    ) -> str:
        """基于当前世界观、风格、角色和剧情大纲，AI 重新生成一个带感的网文书名。"""
        world_ctx = self.get_world_context(world_setting, max_len=600)
        style_text = self._pm._build_style_block(style_profile) or "（无特殊风格约束）"
        chars_ctx = self.get_characters_context(characters, max_len=1000)
        plot_ctx = self._pm.build_plot_context(plot_outline) if plot_outline else "（尚在构思中）"

        user_prompt = self._pm.build_regenerate_novel_title_prompt(
            world_setting_text=world_ctx,
            style_text=style_text,
            characters_text=chars_ctx,
            plot_text=plot_ctx,
        )

        try:
            raw_text, _usage = await self._llm.generate(prompt=user_prompt)
        except LLMClientError as exc:
            raise GenerationServiceError(f"书名重新生成失败: {exc}") from exc

        return raw_text.strip()

    async def generate_book_description(
        self,
        world_setting: WorldSetting,
        style_profile: StyleProfile | None,
        characters: list[Character],
        plot_outline: PlotOutline | None,
    ) -> str:
        """基于世界观、风格、角色和剧情大纲，AI 生成 150~300 字本书简介（封底文案风格）。"""
        world_ctx = self.get_world_context(world_setting, max_len=600)
        style_text = self._pm._build_style_block(style_profile) or "（无特殊风格约束）"
        chars_ctx = self.get_characters_context(characters, max_len=1000)
        plot_ctx = self._pm.build_plot_context(plot_outline) if plot_outline else "（尚在构思中）"

        system_prompt, user_prompt = self._pm.build_book_description_prompt(
            world_setting_text=world_ctx,
            style_text=style_text,
            characters_text=chars_ctx,
            plot_text=plot_ctx,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"本书简介生成失败: {exc}") from exc

        return raw_text.strip()

    # ------------------------------------------------------------------
    # 剧情脑洞推演 (Story Outline Idea) — 第四步：一键智能推演大纲
    # ------------------------------------------------------------------

    async def generate_story_outline_idea(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        target_chapters: str = "300",
    ) -> str:
        """基于世界观和角色卡，推演全书弧线级架构（Volume → Arc 二层结构）。

        target_chapters: 前端 UI 传入的目标总章数（字符串），注入 prompt 控制篇幅规模。
        """
        world_description = self.get_world_context(world_setting, max_len=1000)
        characters_context = self.get_characters_context(characters, max_len=2000)
        system_prompt = self._pm.build_story_outline_idea_system_prompt()
        user_prompt = self._pm.build_story_outline_idea_user_prompt(
            world_description,
            characters_context,
            target_chapters=target_chapters,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"剧情脑洞推演失败: {exc}") from exc

        return raw_text.strip()

    # ------------------------------------------------------------------
    # 随机脑洞生成 (Few-Shot)
    # ------------------------------------------------------------------

    async def generate_random_idea(
        self,
        examples: list[str],
    ) -> str:
        """基于 3 条本地示例执行 Few-Shot 学习，返回 AI 生成的全新脑洞。"""
        examples_text = "\n---\n".join(f"示例 {i + 1}：{ex}" for i, ex in enumerate(examples))
        system_prompt = self._pm.build_random_idea_system_prompt()
        user_prompt = self._pm.build_random_idea_user_prompt(examples_text)

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"随机脑洞生成失败: {exc}") from exc

        return raw.strip()

    # ------------------------------------------------------------------
    # 「爆款风格」AI 脑洞生成（完整结构化）— 用于随机脑洞按钮 AI 接管模式
    # ------------------------------------------------------------------

    async def generate_random_idea_full(
        self,
        preset_context: str,
        preferred_style: str | None = None,
    ) -> dict:
        """基于三大爆款预设，让 AI 随机选择一个风格生成完整的结构化脑洞（含 name/emoji/description/targetPresetId/world_description）。"""
        system_prompt = self._pm.build_random_idea_full_system_prompt(preferred_style)
        user_prompt = self._pm.build_random_idea_full_user_prompt(preset_context, preferred_style)

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"爆款风格脑洞生成失败: {exc}") from exc

        data = self._parse_json(raw, "random_idea_full")

        # 补充默认值
        import uuid

        # 若用户指定了风格，强制覆盖 targetPresetId（防止 LLM 忽略 prompt 指令）
        target_preset_id = data.get("targetPresetId", "tomato_爽文")
        if preferred_style and preferred_style in (
            "tomato_爽文",
            "qidian_硬核玄幻",
            "naodong_无限流",
        ):
            target_preset_id = preferred_style

        result = {
            "id": f"ai_idea_{uuid.uuid4().hex[:8]}",
            "name": data.get("name", "✨ AI 生成的爆款脑洞"),
            "emoji": data.get("emoji", "🤖"),
            "description": data.get("description", ""),
            "targetPresetId": target_preset_id,
            "world_description": data.get(
                "world_description",
                f"【AI 爆款脑洞】\n{data.get('description', '')}",
            ),
        }

        return result

    # ------------------------------------------------------------------
    # 流式章节生成
    # ------------------------------------------------------------------

    async def generate_chapter_stream(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        previous_summary: str = "",
        chapter_number: int = 1,
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        temp_injection: str | None = None,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
        character_states_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        story_context: str = "",
        relationship_context: str = "",
        style_references: str = "",
    ) -> AsyncGenerator[dict[str, object], None]:
        """流式生成章节正文，逐 chunk yield SSE 事件。

        支持【导演模式】临时加戏：
        - temp_injection 传递到 System Prompt 注入临时加戏指令。

        timeline: 历史时间线，注入 System Prompt 作为既定事实约束。
        target_total_chapters: 预期完结章数，注入节奏控制指令。
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=chapter_number
        )
        plot_ctx = self._pm.build_plot_context(
            plot_outline, budget=budget,
            chapter_number=chapter_number, total_chapters=target_total_chapters,
        )
        system_prompt = self._pm.build_chapter_system_prompt(
            style_profile,
            timeline,
            temp_injection=temp_injection,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
            character_states_context=character_states_context,
            foreshadowing_context=foreshadowing_context,
            smart_context=smart_context,
            story_context=story_context,
            relationship_context=relationship_context,
            style_references=style_references,
            market_context=self._market_context,
            chapter_number=chapter_number,
        )
        user_prompt = self._pm.build_chapter_stream_user_prompt(
            world_ctx,
            chars_ctx,
            plot_ctx,
            previous_summary,
            chapter_number,
            target_total_chapters,
            current_arc=current_arc,
            budget=budget,
            timeline=timeline,
        )

        full_content = ""
        # 流式生成也需要设置 max_tokens，否则 API 默认值可能太小导致截断
        # 中文字符 ≈ 1.5~2 tokens/字，系数用 2.5 确保够用
        single_max_tokens = max(8192, int(words_per_chapter * 2.5))
        try:
            async for delta in self._llm.generate_stream(
                prompt=user_prompt,
                system_prompt=system_prompt,
                max_tokens=single_max_tokens,
            ):
                full_content += delta
                yield {"type": "chunk", "content": delta}
        except LLMClientError as exc:
            logger.exception("章节流式生成失败")
            yield {"type": "error", "message": str(exc)}
            return

        # 流结束，解析标题
        title = f"第 {chapter_number} 章"
        lines = full_content.strip().split("\n", 1)
        if lines and lines[0].startswith("第"):
            title = lines[0].strip()

        yield {
            "type": "done",
            "title": title,
            "word_count": len(full_content),
        }

    # ------------------------------------------------------------------
    # 批量细纲生成（路线 B 第一步批量版）
    # ------------------------------------------------------------------

    async def generate_batch_outlines(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        start_chapter: int,
        batch_size: int = 8,
        previous_summary: str = "",
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
    ) -> list[ChapterOutline]:
        """批量生成 N 章的细纲。

        一次 API 调用生成 batch_size 章的细纲。
        用户确认/编辑后，调用 generate_batch_from_outlines() 扩写正文。
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )

        # Layer 2: 上下文（世界观+角色+剧情）
        # 批量生成使用本批次最后一章的章节号过滤角色，确保批次内所有应出场角色都被包含
        end_chapter = start_chapter + batch_size - 1
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=end_chapter
        )
        plot_ctx = self._pm.build_plot_context(plot_outline, budget=budget)
        stable_context = self._pm.build_stable_context_prompt(world_ctx, chars_ctx, plot_ctx)

        # Layer 1: 稳定 system prompt
        system_prompt = self._pm.build_stable_system_prompt(style_profile)

        # Layer 3: 批量细纲指令
        outline_prompt = self._pm.build_batch_outline_generation_prompt(
            start_chapter=start_chapter,
            batch_size=batch_size,
            previous_summary=previous_summary,
            target_total_chapters=target_total_chapters,
            current_arc=current_arc,
            timeline=timeline,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            budget=budget,
            words_per_chapter=words_per_chapter,
        )

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=f"{stable_context}\n\n{outline_prompt}",
                system_prompt=system_prompt,
                response_format={"type": "json_object"},
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"批量细纲生成失败: {exc}") from exc

        data = self._parse_json(raw_text, "batch_outlines")
        outlines_data = data.get("outlines", [])

        outlines: list[ChapterOutline] = []
        for i, ol_data in enumerate(outlines_data):
            ch_num = ol_data.get("chapter_number", start_chapter + i)
            items_data = ol_data.get("items", [])
            items = [
                ChapterOutlineItem(
                    order=it.get("order", j + 1),
                    title=it.get("title", f"小节 {j + 1}"),
                    description=it.get("description", ""),
                    tension_level=it.get("tension_level", 3),
                )
                for j, it in enumerate(items_data)
            ]
            chapter_tension = ol_data.get("chapter_tension", 3)
            if not (1 <= chapter_tension <= 5):
                chapter_tension = 3
            if not items:
                if chapter_tension <= 2:
                    items = [
                        ChapterOutlineItem(order=1, title="氛围铺展", description="环境描写与角色日常", tension_level=1),
                        ChapterOutlineItem(order=2, title="角色互动", description="轻松对话或内心独白", tension_level=2),
                    ]
                else:
                    items = [
                        ChapterOutlineItem(order=1, title="开篇引入", description="引入本章场景和冲突", tension_level=3),
                        ChapterOutlineItem(order=2, title="情节发展", description="推进本章核心情节", tension_level=3),
                        ChapterOutlineItem(order=3, title="高潮转折", description="本章高潮部分", tension_level=4),
                        ChapterOutlineItem(order=4, title="收尾悬念", description="为下一章埋下伏笔", tension_level=3),
                    ]
            outlines.append(
                ChapterOutline(
                    chapter_number=ch_num,
                    title=ol_data.get("title", f"第 {ch_num} 章"),
                    items=items,
                    chapter_tension=chapter_tension,
                )
            )

        return sorted(outlines, key=lambda o: o.chapter_number)

    # ------------------------------------------------------------------
    # 批量扩写（路线 B 第二步批量版）
    # ------------------------------------------------------------------

    async def generate_batch_from_outlines(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        start_chapter: int,
        chapter_outlines: list[ChapterOutline],
        previous_summary: str = "",
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
    ) -> list[Chapter]:
        """批量扩写：基于用户确认的 N 份细纲，一次性扩写 N 章正文。

        AI 严格遵循每份细纲的小节顺序。
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        batch_size = len(chapter_outlines)

        # Layer 2: 上下文
        # 批量生成使用本批次最后一章的章节号过滤角色，确保批次内所有应出场角色都被包含
        end_chapter = start_chapter + batch_size - 1
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=end_chapter
        )
        plot_ctx = self._pm.build_plot_context(plot_outline, budget=budget)
        stable_context = self._pm.build_stable_context_prompt(world_ctx, chars_ctx, plot_ctx)

        # Layer 1: 稳定 system prompt
        system_prompt = self._pm.build_stable_system_prompt(style_profile)

        # Layer 3: 批量扩写指令（含用户确认的细纲）
        expand_prompt = self._pm.build_batch_expand_from_outlines_prompt(
            start_chapter=start_chapter,
            batch_size=batch_size,
            chapter_outlines=chapter_outlines,
            previous_summary=previous_summary,
            target_total_chapters=target_total_chapters,
            current_arc=current_arc,
            timeline=timeline,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            budget=budget,
            words_per_chapter=words_per_chapter,
        )

        # 计算批量扩写所需的最大输出 tokens
        # 中文字符 ≈ 1.5~2 tokens/字，加上 JSON 结构开销，系数用 2.5
        batch_max_tokens = max(8192, int(words_per_chapter * batch_size * 2.5))
        # 批量生成需要更长超时：每章至少 30 秒
        batch_timeout = max(settings.LLM_TIMEOUT, batch_size * 30)

        try:
            raw_text, _usage = await self._llm.generate(
                prompt=f"{stable_context}\n\n{expand_prompt}",
                system_prompt=system_prompt,
                response_format={"type": "json_object"},
                max_tokens=batch_max_tokens,
                timeout=batch_timeout,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"批量扩写失败: {exc}") from exc

        data = self._parse_json(raw_text, "batch_expand")
        chapters_data = data.get("chapters", [])

        chapters: list[Chapter] = []
        for i, ch_data in enumerate(chapters_data):
            ch_num = ch_data.get("chapter_number", start_chapter + i)
            content = ch_data.get("content", "")
            chapters.append(
                Chapter(
                    plot_id=plot_outline.id,
                    chapter_number=ch_num,
                    title=ch_data.get("title", f"第 {ch_num} 章"),
                    content=content,
                    word_count=len(content),
                    summary=ch_data.get("summary"),
                    state_changes=ch_data.get("state_changes"),
                    status="completed",
                )
            )

        # 降级：章节数不足时逐章补全
        if len(chapters) < batch_size:
            logger.warning("批量扩写返回 %d 章，预期 %d 章，逐章补全", len(chapters), batch_size)
            existing_nums = {c.chapter_number for c in chapters}
            for outline in chapter_outlines:
                ch_num = outline.chapter_number
                if ch_num not in existing_nums:
                    single = await self.generate_chapter_from_outline(
                        world_setting=world_setting,
                        characters=characters,
                        plot_outline=plot_outline,
                        previous_summary=previous_summary,
                        chapter_number=ch_num,
                        chapter_outline=outline,
                        target_total_chapters=target_total_chapters,
                        words_per_chapter=words_per_chapter,
                        style_profile=style_profile,
                        timeline=timeline,
                        volume_summaries=volume_summaries,
                        novel_summary=novel_summary,
                        arc_summaries=arc_summaries,
                        current_arc=current_arc,
                    )
                    chapters.append(single)

        # 降级：字数严重不足的章节逐章重写
        short_threshold = words_per_chapter * 0.7
        short_chapters = [c for c in chapters if c.word_count < short_threshold]
        if short_chapters:
            logger.warning(
                "批量扩写有 %d 章字数不足（阈值 %d 字），逐章重写: %s",
                len(short_chapters),
                short_threshold,
                [f"第{c.chapter_number}章({c.word_count}字)" for c in short_chapters],
            )
            outline_map = {o.chapter_number: o for o in chapter_outlines}
            for sc in short_chapters:
                outline = outline_map.get(sc.chapter_number)
                if not outline:
                    continue
                try:
                    single = await self.generate_chapter_from_outline(
                        world_setting=world_setting,
                        characters=characters,
                        plot_outline=plot_outline,
                        previous_summary=previous_summary,
                        chapter_number=sc.chapter_number,
                        chapter_outline=outline,
                        target_total_chapters=target_total_chapters,
                        words_per_chapter=words_per_chapter,
                        style_profile=style_profile,
                        timeline=timeline,
                        volume_summaries=volume_summaries,
                        novel_summary=novel_summary,
                        arc_summaries=arc_summaries,
                        current_arc=current_arc,
                    )
                    # 替换原来字数不足的章节
                    chapters = [c for c in chapters if c.chapter_number != sc.chapter_number]
                    chapters.append(single)
                except Exception as exc:
                    logger.error("第 %d 章逐章重写失败: %s", sc.chapter_number, exc)

        return sorted(chapters, key=lambda c: c.chapter_number)

    # ------------------------------------------------------------------
    # 批量扩写（流式版 — 无超时问题）
    # ------------------------------------------------------------------

    async def generate_batch_from_outlines_stream(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        start_chapter: int,
        chapter_outlines: list[ChapterOutline],
        previous_summary: str = "",
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
    ) -> AsyncGenerator[dict[str, object], None]:
        """流式批量扩写：单次 API 调用，实时提取正文逐字输出。

        LLM 返回 JSON，本方法累积原始 JSON 后用正则提取 content 字段，
        每次 delta 到来时检查是否有新的正文文本，有则 yield 给前端。
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )
        batch_size = len(chapter_outlines)

        # Layer 2: 上下文
        end_chapter = start_chapter + batch_size - 1
        world_ctx = self.get_world_context(world_setting, budget=budget)
        chars_ctx = self.get_characters_context(
            characters, budget=budget, current_chapter=end_chapter
        )
        plot_ctx = self._pm.build_plot_context(plot_outline, budget=budget)
        stable_context = self._pm.build_stable_context_prompt(world_ctx, chars_ctx, plot_ctx)

        # Layer 1: 稳定 system prompt
        system_prompt = self._pm.build_stable_system_prompt(style_profile)

        # Layer 3: 批量扩写指令
        expand_prompt = self._pm.build_batch_expand_from_outlines_prompt(
            start_chapter=start_chapter,
            batch_size=batch_size,
            chapter_outlines=chapter_outlines,
            previous_summary=previous_summary,
            target_total_chapters=target_total_chapters,
            current_arc=current_arc,
            timeline=timeline,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            budget=budget,
            words_per_chapter=words_per_chapter,
        )

        # 计算批量扩写所需的最大输出 tokens
        batch_max_tokens = max(8192, int(words_per_chapter * batch_size * 2.5))

        # ── 实时内容提取：累积 JSON，用正则提取已关闭的 content 字段 ──
        full_json = ""
        yielded_len = [0] * batch_size  # 每章已 yield 的字符数
        chapter_started = [False] * batch_size  # 是否已发送 chapter_start

        def _extract_new_content():
            """从累积的 JSON 中提取所有已完成的 content 字段，返回新增部分。"""
            results = []
            pattern = r'"content"\s*:\s*"((?:[^"\\]|\\.)*)"'
            for m_idx, match in enumerate(re.finditer(pattern, full_json)):
                if m_idx >= batch_size:
                    break
                raw_val = match.group(1)
                decoded = (
                    raw_val.replace("\\n", "\n")
                    .replace("\\t", "\t")
                    .replace('\\"', '"')
                    .replace("\\\\", "\\")
                )
                prev_len = yielded_len[m_idx]
                if len(decoded) > prev_len:
                    new_text = decoded[prev_len:]
                    yielded_len[m_idx] = len(decoded)
                    is_first = not chapter_started[m_idx]
                    chapter_started[m_idx] = True
                    results.append((new_text, start_chapter + m_idx, is_first))
            return results

        # 单次 API 调用，流式接收 JSON
        try:
            async for delta in self._llm.generate_stream(
                prompt=f"{stable_context}\n\n{expand_prompt}",
                system_prompt=system_prompt,
                max_tokens=batch_max_tokens,
                response_format={"type": "json_object"},
            ):
                full_json += delta
                for new_text, ch_num, is_first in _extract_new_content():
                    if is_first:
                        yield {"type": "chapter_start", "chapter_number": ch_num}
                    yield {"type": "chunk", "content": new_text, "chapter_number": ch_num}
        except LLMClientError as exc:
            logger.exception("流式批量扩写失败")
            yield {"type": "error", "message": str(exc)}
            return

        if not full_json.strip():
            yield {"type": "error", "message": "LLM 未返回任何内容，请检查 API 配置和网络连接"}
            return

        # 流结束，解析完整 JSON 构建 Chapter 对象
        data = self._parse_json(full_json, "batch_expand_stream")
        chapters_data = data.get("chapters", [])[:batch_size]

        chapters: list[Chapter] = []
        for i, ch_data in enumerate(chapters_data):
            ch_num = ch_data.get("chapter_number", start_chapter + i)
            content = ch_data.get("content", "")
            chapter = Chapter(
                plot_id=plot_outline.id,
                chapter_number=ch_num,
                title=ch_data.get("title", f"第 {ch_num} 章"),
                content=content,
                word_count=len(content),
                summary=ch_data.get("summary"),
                state_changes=ch_data.get("state_changes"),
                status="completed",
            )
            chapters.append(chapter)
            yield {"type": "chapter_done", "chapter": chapter.model_dump()}

        # 降级：章节数不足时逐章补全
        if len(chapters) < batch_size:
            logger.warning(
                "流式批量扩写返回 %d 章，预期 %d 章，逐章补全", len(chapters), batch_size
            )
            existing_nums = {c.chapter_number for c in chapters}
            for outline in chapter_outlines:
                ch_num = outline.chapter_number
                if ch_num not in existing_nums:
                    try:
                        single = await self.generate_chapter_from_outline(
                            world_setting=world_setting,
                            characters=characters,
                            plot_outline=plot_outline,
                            previous_summary=previous_summary,
                            chapter_number=ch_num,
                            chapter_outline=outline,
                            target_total_chapters=target_total_chapters,
                            words_per_chapter=words_per_chapter,
                            style_profile=style_profile,
                            timeline=timeline,
                            volume_summaries=volume_summaries,
                            novel_summary=novel_summary,
                            arc_summaries=arc_summaries,
                            current_arc=current_arc,
                        )
                        chapters.append(single)
                        yield {"type": "chapter_done", "chapter": single.model_dump()}
                    except Exception as exc:
                        logger.error("第 %d 章逐章补全失败: %s", ch_num, exc)

        # 降级：字数严重不足的章节逐章重写
        short_threshold = words_per_chapter * 0.7
        short_chapters = [c for c in chapters if c.word_count < short_threshold]
        if short_chapters:
            logger.warning(
                "流式批量扩写有 %d 章字数不足（阈值 %d 字），逐章重写",
                len(short_chapters),
                short_threshold,
            )
            outline_map = {o.chapter_number: o for o in chapter_outlines}
            for sc in short_chapters:
                outline = outline_map.get(sc.chapter_number)
                if not outline:
                    continue
                try:
                    single = await self.generate_chapter_from_outline(
                        world_setting=world_setting,
                        characters=characters,
                        plot_outline=plot_outline,
                        previous_summary=previous_summary,
                        chapter_number=sc.chapter_number,
                        chapter_outline=outline,
                        target_total_chapters=target_total_chapters,
                        words_per_chapter=words_per_chapter,
                        style_profile=style_profile,
                        timeline=timeline,
                        volume_summaries=volume_summaries,
                        novel_summary=novel_summary,
                        arc_summaries=arc_summaries,
                        current_arc=current_arc,
                    )
                    chapters = [c for c in chapters if c.chapter_number != sc.chapter_number]
                    chapters.append(single)
                    yield {"type": "chapter_done", "chapter": single.model_dump()}
                except Exception as exc:
                    logger.error("第 %d 章逐章重写失败: %s", sc.chapter_number, exc)

        # 最终完成事件
        sorted_chapters = sorted(chapters, key=lambda c: c.chapter_number)
        total_words = sum(c.word_count for c in sorted_chapters)
        yield {
            "type": "progress",
            "content": f"\n🎉 全部完成！共 {len(sorted_chapters)} 章，总计 {total_words} 字\n",
        }
        yield {"type": "done", "chapters": [c.model_dump() for c in sorted_chapters]}

    # ------------------------------------------------------------------
    # 逐章顺序流式批量扩写（字级流式输出）
    # ------------------------------------------------------------------

    async def generate_batch_sequential_stream(
        self,
        world_setting: WorldSetting,
        characters: list[Character],
        plot_outline: PlotOutline,
        start_chapter: int,
        chapter_outlines: list[ChapterOutline],
        previous_summary: str = "",
        style_profile: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        volume_summaries: list | None = None,
        novel_summary: object | None = None,
        arc_summaries: list | None = None,
        current_arc: object | None = None,
    ) -> AsyncGenerator[dict[str, object], None]:
        """逐章顺序流式批量扩写：一章一章生成，每章字级流式输出。

        用户可以看到每个字实时出现，和单章流式体验完全一致。
        每章完成后自动保存，然后开始下一章。

        yield 事件类型：
        - {"type": "chunk", "content": "...", "chapter_number": N} — 字级文本增量
        - {"type": "chapter_start", "chapter_number": N, "title": "..."} — 开始生成新章节
        - {"type": "chapter_done", "chapter": {...}} — 一章完成
        - {"type": "done", "chapters": [...]} — 全部完成
        - {"type": "error", "message": "..."} — 出错
        """
        budget = TokenBudget(
            context_window=settings.LLM_CONTEXT_WINDOW,
            max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
        )

        all_chapters: list[Chapter] = []
        prev_summary = previous_summary

        for idx, outline in enumerate(chapter_outlines):
            ch_num = start_chapter + idx
            logger.info("开始流式生成第 %d 章（%d/%d）", ch_num, idx + 1, len(chapter_outlines))

            # 通知前端：开始新章节
            yield {"type": "chapter_start", "chapter_number": ch_num, "title": outline.title}

            # 构建 prompt
            world_ctx = self.get_world_context(world_setting, budget=budget)
            chars_ctx = self.get_characters_context(
                characters, budget=budget, current_chapter=ch_num
            )
            plot_ctx = self._pm.build_plot_context(
                plot_outline, budget=budget,
                chapter_number=ch_num, total_chapters=target_total_chapters,
            )
            system_prompt = self._pm.build_stable_system_prompt(style_profile)
            stable_context = self._pm.build_stable_context_prompt(world_ctx, chars_ctx, plot_ctx)

            user_prompt = self._pm.build_chapter_from_outline_stream_prompt(
                world_ctx,
                chars_ctx,
                plot_ctx,
                prev_summary,
                ch_num,
                outline,
                target_total_chapters=target_total_chapters,
                words_per_chapter=words_per_chapter,
                current_arc=current_arc,
                budget=budget,
                timeline=timeline,
            )

            full_prompt = f"{stable_context}\n\n{user_prompt}"

            # 流式生成
            single_max_tokens = max(8192, int(words_per_chapter * 2.5))
            full_content = ""
            try:
                async for delta in self._llm.generate_stream(
                    prompt=full_prompt,
                    system_prompt=system_prompt,
                    max_tokens=single_max_tokens,
                ):
                    full_content += delta
                    yield {"type": "chunk", "content": delta, "chapter_number": ch_num}
            except LLMClientError as exc:
                logger.exception("第 %d 章流式生成失败", ch_num)
                yield {"type": "error", "message": f"第 {ch_num} 章生成失败: {exc}"}
                return

            # 解析标题
            title = f"第 {ch_num} 章"
            lines = full_content.strip().split("\n", 1)
            if lines and lines[0].startswith("第"):
                title = lines[0].strip()

            # 构建 Chapter 对象
            chapter = Chapter(
                plot_id=plot_outline.id,
                chapter_number=ch_num,
                title=title,
                content=full_content,
                word_count=len(full_content),
                summary=None,
                status="completed",
            )
            all_chapters.append(chapter)
            # 生成结构化前文摘要，替代简单的末尾截取，提升章节衔接质量
            prev_summary = await self.generate_structured_prev_summary(full_content, ch_num)

            # 通知前端：章节完成
            yield {"type": "chapter_done", "chapter": chapter.model_dump()}

            logger.info("第 %d 章流式生成完成（%d 字）", ch_num, len(full_content))

        # 全部完成
        yield {"type": "done", "chapters": [c.model_dump() for c in all_chapters]}

    # ------------------------------------------------------------------
    # JSON 解析工具
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_json(raw_text: str, context: str = "") -> dict:
        """安全解析 LLM 返回的 JSON（委托给共享工具模块）。"""
        from utils.json_extractor import parse_llm_json
        try:
            result = parse_llm_json(raw_text, context)
            return result if isinstance(result, dict) else {}
        except ValueError:
            return {}

    # ------------------------------------------------------------------
    # 章节审核 (Chapter Review) — 手动触发
    # ------------------------------------------------------------------

    async def review_chapter(
        self,
        chapter: Chapter,
        recent_summaries: str = "",
        arc_context: str = "",
        character_states: str = "",
        world_rules: str = "",
    ) -> dict:
        """手动触发章节审核 — 五维度评分 + 伏笔检测。

        Args:
            chapter: 章节对象
            recent_summaries: 前几章摘要
            arc_context: 当前弧线上下文
            character_states: 角色状态
            world_rules: 世界观规则

        Returns:
            审核结果字典，包含:
            - review: ReviewResult 审核结果
            - detected_foreshadowing: 检测到的伏笔列表
        """
        system_prompt, user_prompt = PromptManager.build_chapter_review_prompt(
            chapter_content=chapter.content,
            chapter_number=chapter.chapter_number,
            recent_summaries=recent_summaries,
            arc_context=arc_context,
            character_states=character_states,
            world_rules=world_rules,
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            raise GenerationServiceError(f"章节审核失败: {exc}") from exc

        data = self._parse_json(raw, "chapter_review")

        # 构建审核结果
        from shared.schemas import ReviewDimension, ReviewResult

        dimensions = []
        for dim_data in data.get("dimensions", []):
            dimensions.append(ReviewDimension(
                name=dim_data.get("name", ""),
                score=dim_data.get("score", 0),
                issues=dim_data.get("issues", []),
            ))

        review = ReviewResult(
            passed=data.get("passed", False),
            total_score=data.get("total_score", 0),
            summary=data.get("summary", ""),
            dimensions=dimensions,
            chapter_number=chapter.chapter_number,
            checked_at=__import__("datetime").datetime.now().isoformat(),
        )

        # 同时检测伏笔
        detected_foreshadowing = await self.detect_foreshadowing(
            chapter_content=chapter.content,
            chapter_number=chapter.chapter_number,
        )

        return {
            "review": review,
            "detected_foreshadowing": detected_foreshadowing,
        }

    # ------------------------------------------------------------------
    # 伏笔系统 (Foreshadowing System)
    # ------------------------------------------------------------------

    async def detect_foreshadowing(
        self,
        chapter_content: str,
        chapter_number: int,
        existing_foreshadowing: list[dict] | None = None,
    ) -> list[dict]:
        """从章节内容中检测伏笔。

        Args:
            chapter_content: 章节正文
            chapter_number: 章节号
            existing_foreshadowing: 已有伏笔列表（避免重复）

        Returns:
            检测到的伏笔列表
        """
        system_prompt, user_prompt = PromptManager.build_foreshadowing_detection_prompt(
            chapter_content=chapter_content,
            chapter_number=chapter_number,
            existing_foreshadowing=existing_foreshadowing,
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.warning("伏笔检测失败: %s", exc)
            return []

        data = self._parse_json(raw, "foreshadowing_detection")
        foreshadowing_list = data.get("foreshadowing", [])

        # 添加章节号信息
        for fs in foreshadowing_list:
            fs["planted_chapter"] = chapter_number
            fs["source"] = "ai_detected"

        return foreshadowing_list

    async def recommend_foreshadowing_recovery(
        self,
        foreshadowing_content: str,
        foreshadowing_scale: str,
        current_chapter: int,
        plot: PlotOutline,
    ) -> dict:
        """为伏笔推荐回收点。

        Args:
            foreshadowing_content: 伏笔内容
            foreshadowing_scale: 伏笔规模
            current_chapter: 当前章节号
            plot: 剧情大纲

        Returns:
            推荐结果字典
        """
        # 构建卷和弧线信息
        volume_info = self._get_volume_info(plot)
        arc_info = self._get_arc_info(plot)

        system_prompt, user_prompt = PromptManager.build_foreshadowing_recommend_prompt(
            foreshadowing_content=foreshadowing_content,
            foreshadowing_scale=foreshadowing_scale,
            current_chapter=current_chapter,
            plot_context=PromptManager.build_plot_context(plot, max_len=2000),
            volume_info=volume_info,
            arc_info=arc_info,
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.warning("伏笔回收推荐失败: %s", exc)
            return {}

        data = self._parse_json(raw, "foreshadowing_recommend")
        return data

    def _get_volume_info(self, plot: PlotOutline) -> str:
        """获取卷结构信息文本。"""
        if not plot.volumes:
            return "暂无卷结构信息"

        lines: list[str] = []
        for vol in plot.volumes:
            lines.append(f"第{vol.order}卷：{vol.title}（{vol.estimated_chapters}章）")
            if vol.summary:
                lines.append(f"  概要：{vol.summary[:100]}")
        return "\n".join(lines)

    def _get_arc_info(self, plot: PlotOutline) -> str:
        """获取弧线信息文本。"""
        if not plot.arcs:
            return "暂无弧线信息"

        lines: list[str] = []
        for arc in plot.arcs:
            lines.append(
                f"弧线{arc.order}：{arc.title}（第{arc.start_chapter}-{arc.start_chapter + arc.planned_chapters - 1}章）"
            )
            if arc.core_conflict:
                lines.append(f"  核心冲突：{arc.core_conflict[:80]}")
            if arc.phases:
                for phase in arc.phases:
                    lines.append(f"  阶段{phase.phase_order}：{phase.title}")
        return "\n".join(lines)

    def build_foreshadowing_reminder(
        self,
        open_foreshadowing: list[dict],
        current_chapter: int,
        plot: PlotOutline,
    ) -> str:
        """构建伏笔回收提醒提示块。

        Args:
            open_foreshadowing: 状态为 open 的伏笔列表
            current_chapter: 当前章节号
            plot: 剧情大纲

        Returns:
            伏笔回收提醒文本
        """
        # 确定当前卷和弧线
        current_volume = None
        current_arc_title = None

        if plot.volumes:
            for vol in plot.volumes:
                # 简单估算：根据章节号判断所属卷
                if vol.order == 1:
                    current_volume = 1
                # 更精确的判断需要根据实际章节分布

        if plot.arcs:
            for arc in plot.arcs:
                if arc.start_chapter <= current_chapter < arc.start_chapter + arc.planned_chapters:
                    current_arc_title = arc.title
                    current_volume = arc.volume_order
                    break

        return PromptManager.build_foreshadowing_reminder_block(
            open_foreshadowing=open_foreshadowing,
            current_chapter=current_chapter,
            current_volume=current_volume,
            current_arc_title=current_arc_title,
        )
