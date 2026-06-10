from __future__ import annotations

"""提示词模板统一管理 — 所有 Prompt 必须在此定义，禁止硬编码散落各处。"""

import math
from types import SimpleNamespace
from typing import Any

from shared.schemas import (
    ArcSummary,
    ChapterOutline,
    Character,
    NovelSummary,
    PlotOutline,
    StoryArc,
    StyleProfile,
    TimelineEntry,
    VolumeSummary,
    WorldSetting,
)
from engine.token_budget import TokenBudget, estimate_tokens


def _to_obj(data: Any) -> Any:
    """将 dict 递归转为 SimpleNamespace，使属性访问（.status）与 dict 均可用。

    解决前端传入 dict 但后端代码用属性访问的问题。
    """
    if isinstance(data, dict):
        return SimpleNamespace(**{k: _to_obj(v) for k, v in data.items()})
    if isinstance(data, list):
        return [_to_obj(item) for item in data]
    return data


class PromptManager:
    """集中管理所有 LLM 提示词模板。"""

    # ------------------------------------------------------------------
    # 工具方法
    # ------------------------------------------------------------------

    @staticmethod
    def _inject_common_blocks(
        prompt: str,
        style: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        character_states_context: str = "",
        relationship_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        story_context: str = "",
        style_references: str = "",
        market_context: str = "",
        chapter_number: int = 0,
        inject_hooks: bool = True,
    ) -> str:
        """注入通用系统提示块（铁律+类型规则+风格+记忆+上下文）。

        build_chapter_system_prompt 和 build_chapter_outline_system_prompt 共用此方法，
        消除 ~35 行重复代码。

        chapter_number: 当前章节号，<=3 时注入黄金三章指令。
        """
        from engine.prompts.genre_rules import get_writing_iron_rules, get_genre_rules, get_chapter_hook_instructions
        from engine.prompts.writing_craft import get_core_craft, get_golden_chapters_craft

        # 注入风格参考（来自拆文分析库）
        if style_references:
            prompt += f"\n\n{style_references}"
        # 注入市场风向数据（番茄阅读榜）
        if market_context:
            prompt += f"\n\n{market_context}"
        # 注入通用写作铁律
        iron_rules = get_writing_iron_rules()
        if iron_rules:
            prompt += f"\n\n{iron_rules}"
        # 注入类型化规则
        if style:
            genre_rules = get_genre_rules(style.genre)
            if genre_rules:
                prompt += f"\n\n{genre_rules}"
        # 注入 L1+L2 核心写作技法（身体细节/一动一静/三维度织入/对话权力博弈）
        core_craft = get_core_craft()
        if core_craft:
            prompt += f"\n\n{core_craft}"
        # 注入 L5 黄金三章（仅前3章）
        if 1 <= chapter_number <= 3:
            golden = get_golden_chapters_craft()
            if golden:
                prompt += f"\n\n{golden}"
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"
        # 注入章尾钩子选择指令（仅章节生成时注入，大纲不需要）
        if inject_hooks:
            hook_instructions = get_chapter_hook_instructions()
            if hook_instructions:
                prompt += f"\n\n{hook_instructions}"
        # 注入层级记忆
        memory_block = PromptManager._build_hierarchical_memory_block(
            timeline,
            volume_summaries,
            novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
        )
        if memory_block:
            prompt += f"\n\n{memory_block}"

        # ── 超长篇质量保障注入 ─────────────────────────────────
        context_pairs = [
            (character_states_context, "角色状态"),
            (relationship_context, "人物关系"),
            (foreshadowing_context, "伏笔清单"),
            (smart_context, "相关历史"),
            (story_context, "故事状态"),
        ]
        for block, label in context_pairs:
            if block:
                if budget:
                    block = budget.consume_or_omit(block, label=label)
                if block:
                    prompt += f"\n\n{block}"

        return prompt

    @staticmethod
    def _append_bridging_block(
        lines: list[str],
        previous_summary: str,
        chapter_number: int,
        timeline: list[TimelineEntry] | None = None,
        budget: TokenBudget | None = None,
    ) -> None:
        """构建并追加章节衔接指令块（消除 4 处重复注入代码）。"""
        bridging_block = PromptManager._build_chapter_bridging_block(
            previous_summary, chapter_number, timeline=timeline
        )
        if bridging_block:
            if budget:
                bridging_block = budget.consume_or_omit(bridging_block, label="章节衔接")
            if bridging_block:
                lines.append(bridging_block)

    @staticmethod
    def _build_expansion_strategy(chapter_tension: int, words_per_chapter: int, n_items: int) -> tuple[str, str]:
        """构建扩写策略指引和字数分配说明（消除 2 处重复）。

        Returns:
            (expansion_strategy, word_count_note) 元组。
        """
        if chapter_tension <= 2:
            expansion_strategy = (
                f"6. 【本章为低张力呼吸章（张力{chapter_tension}级）】\n"
                f"   - 重点写环境氛围、角色日常互动、内心独白、世界观细节\n"
                f"   - 不需要紧张的情节推进，允许慢节奏叙事\n"
                f"   - 对话可以是闲聊、回忆、讨论，不必推动冲突\n"
                f"   - 可以用大量笔墨描写场景、食物、风景、生活细节\n"
                f"   - 但要保持角色性格一致性和叙事趣味性，不要写成流水账"
            )
        elif chapter_tension >= 4:
            expansion_strategy = (
                f"6. 【本章为高张力章（张力{chapter_tension}级）】\n"
                f"   - 节奏紧凑，快速推进\n"
                f"   - 冲突、对峙、转折密集\n"
                f"   - 减少环境描写，聚焦动作和对话\n"
                f"   - 每个小节都有明确的情节推进"
            )
        else:
            expansion_strategy = (
                f"6. 【本章为正常张力（{chapter_tension}级）】\n"
                f"   - 平衡推进与描写，张弛有度\n"
                f"   - 部分小节可侧重氛围/心理，部分侧重情节推进"
            )

        avg_words = words_per_chapter // n_items if n_items > 0 else words_per_chapter
        if chapter_tension <= 2:
            word_count_note = (
                f"本章 {n_items} 个小节，每个小节平均约 {avg_words} 字，"
                f"重点在细节和氛围，允许铺展描写。"
            )
        else:
            word_count_note = "合理分配篇幅到各个小节，确保每个小节都不敷衍。"

        return expansion_strategy, word_count_note

    @staticmethod
    def _format_outline_block(chapter_outline: ChapterOutline, chapter_number: int) -> tuple[str, int]:
        """格式化章内细纲为可读列表（消除 2 处重复）。

        Returns:
            (outline_block, chapter_tension) 元组。
        """
        chapter_tension = getattr(chapter_outline, "chapter_tension", 3)
        outline_lines = [
            f"【第 {chapter_number} 章细纲 — 本章张力等级：{chapter_tension}/5 — 必须严格遵循以下小节顺序扩写】"
        ]
        for item in chapter_outline.items:
            item_tension = getattr(item, "tension_level", 3)
            outline_lines.append(f"\n小节 {item.order}：{item.title}（张力{item_tension}级）")
            if item.description:
                outline_lines.append(f"  展开说明：{item.description}")
        return "\n".join(outline_lines), chapter_tension

    @staticmethod
    def _build_style_block(style: StyleProfile | None) -> str:
        """如果提供了 StyleProfile，构建【爆款风格指令】提示块。

        注入规则（按优先级）：
        1. 若流派为『通用』 → 将 custom_style_input 作为核心风格底座注入
        2. 若流派为常规流派且 custom_style_input 有值 →
           在默认风格指令末尾追加【作者自定义微调】块
        """
        if not style:
            return ""

        # ── 通用流派：custom_style_input 即为核心风格底座 ──
        if style.genre == "通用":
            if style.custom_style_input.strip():
                return f"【核心风格底座 — 通用流派】\n{style.custom_style_input.strip()}\n"
            # 通用但无自定义输入 → 降级使用 style_prompt（若有）
            if style.style_prompt:
                return f"【爆款风格指令】\n类型：{style.genre}\n{style.style_prompt}\n"
            return ""

        # ── 常规流派 ──
        if not style.style_prompt:
            return ""

        base = f"【爆款风格指令】\n类型：{style.genre}\n{style.style_prompt}\n"

        # 若用户填写了自定义风格微调 → 追加
        if style.custom_style_input.strip():
            base += (
                f"\n【作者自定义微调】\n"
                f"在以上流派风格基础上，作者额外补充了以下自定义风格要求：\n"
                f"{style.custom_style_input.strip()}\n"
            )

        return base

    @staticmethod
    def _build_timeline_block(timeline: list[TimelineEntry] | None) -> str:
        """如果前端传入了 timeline（非空），构建【前情提要与世界线现状】提示块。

        这是长篇连载的核心记忆机制：
        - 将之前所有章节的摘要与状态变更浓缩成一块"硬约束"
        - 警告大模型绝对不能与既定事实冲突，防止剧情前后矛盾。
        """
        if not timeline:
            return ""

        blocks: list[str] = []
        blocks.append(f"【最近动态与前情提要 (最近 {len(timeline)} 章)】")
        blocks.append("以下内容是最近章节中已经发生且不可更改的既定事实。")
        blocks.append("你在撰写新章节时，必须严格对齐以下所有条目，绝对不允许与它们产生任何矛盾：")
        blocks.append("")

        for entry in timeline:
            blocks.append(f"─── 第 {entry.chapter_number} 章 ───")
            if entry.summary:
                blocks.append(f"剧情摘要：{entry.summary}")
            if entry.state_changes:
                blocks.append(f"关键状态变更：{entry.state_changes}")
            blocks.append("")

        blocks.append("【约束指令】")
        blocks.append("1. 上述所有条目均为已发生的「既定事实」，新章节的内容必须完全兼容这些事实。")
        blocks.append("2. 角色境界、伤势、宝物持有、人际关系等状态必须与 timeline 中记录的一致。")
        blocks.append(
            "3. 如果新章节需要推进某个角色的变化（如突破、死亡），请在后续新章节中合理描写，"
            "但不得推翻 timeline 中已记录的状态。"
        )
        blocks.append("")

        return "\n".join(blocks)

    @staticmethod
    def _build_hierarchical_memory_block(
        timeline: list[TimelineEntry] | None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
    ) -> str:
        """构建分层记忆提示块 — 百万字长篇的核心上下文管理。

        注入策略（从宏观到微观）：
        1. 全书级摘要（200-400 字）— 帮助 LLM 理解全书主旨
        2. 当前弧线摘要（500-1000 字）— 弧线级中期记忆（超长篇用）
        3. 最近 2 卷摘要（每卷 400-800 字）— 卷级中期记忆
        4. 最近 10 章详细 timeline — 短期精确记忆

        若无卷级/全书摘要，降级为原有 timeline 模式。
        若传入 budget，按优先级消费 token 预算（全书 > 弧线 > 卷级 > 章级）。
        """
        if current_arc is not None and isinstance(current_arc, dict):
            current_arc = _to_obj(current_arc)
        if volume_summaries and volume_summaries and isinstance(volume_summaries[0], dict):
            volume_summaries = [_to_obj(v) for v in volume_summaries]
        if novel_summary is not None and isinstance(novel_summary, dict):
            novel_summary = _to_obj(novel_summary)
        if arc_summaries and arc_summaries and isinstance(arc_summaries[0], dict):
            arc_summaries = [_to_obj(a) for a in arc_summaries]
        blocks: list[str] = []

        # ── 全书级摘要（最高优先级） ──
        if novel_summary and novel_summary.summary:
            novel_block = f"【全书主线摘要】\n{novel_summary.summary}\n"
            if budget:
                novel_block = budget.consume_or_omit(novel_block, label="全书摘要")
            if novel_block:
                blocks.append(novel_block)

        # ── 当前弧线摘要（第二优先级 — 超长篇核心记忆） ──
        arc_id = getattr(current_arc, "id", None)
        arc_title = getattr(current_arc, "title", "未知弧线")
        arc_start_ch = getattr(current_arc, "start_chapter", 1)
        arc_end_ch = getattr(current_arc, "end_chapter", None)
        arc_planned = getattr(current_arc, "planned_chapters", 50)
        arc_conflict = getattr(current_arc, "core_conflict", "")
        arc_resolution = getattr(current_arc, "resolution", "")
        if current_arc and arc_summaries:
            # 查找当前弧线的摘要
            current_arc_summary = None
            for a in arc_summaries:
                if a.arc_id == arc_id:
                    current_arc_summary = a
                    break
            if current_arc_summary and current_arc_summary.summary:
                arc_lines: list[str] = []
                arc_lines.append(
                    f"【当前故事弧线】「{arc_title}」（第{arc_start_ch}-{arc_end_ch or '?'}章）"
                )
                arc_lines.append(f"核心冲突：{arc_conflict}")
                arc_lines.append(f"弧线摘要：{current_arc_summary.summary}")
                if current_arc_summary.key_events:
                    arc_lines.append(f"关键事件：{'；'.join(current_arc_summary.key_events[:5])}")
                arc_block = "\n".join(arc_lines) + "\n"
                if budget:
                    arc_block = budget.consume_or_omit(arc_block, label="弧线摘要")
                if arc_block:
                    blocks.append(arc_block)
        elif current_arc:
            # 没有弧线摘要但有活跃弧线时，注入弧线基本信息
            arc_info = (
                f"【当前故事弧线】「{arc_title}」"
                f"（第{arc_start_ch}-{arc_planned + arc_start_ch - 1}章计划）\n"
                f"核心冲突：{arc_conflict}\n"
                f"预期结局：{arc_resolution}\n"
            )
            if budget:
                arc_info = budget.consume_or_omit(arc_info, label="弧线信息")
            if arc_info:
                blocks.append(arc_info)

        # ── 卷级摘要（最近 2 卷，中优先级） ──
        if volume_summaries:
            recent_volumes = volume_summaries[-2:]
            if recent_volumes:
                vol_lines: list[str] = []
                vol_lines.append("【近期卷级剧情回顾】")
                for vol in recent_volumes:
                    vol_lines.append(
                        f"── 第 {vol.volume_number} 卷：{vol.title}（第{vol.start_chapter}-{vol.end_chapter}章）──"
                    )
                    vol_lines.append(vol.summary)
                    if vol.key_events:
                        vol_lines.append(f"关键事件：{'；'.join(vol.key_events[:5])}")
                    vol_lines.append("")
                vol_block = "\n".join(vol_lines)
                if budget:
                    vol_block = budget.consume_or_omit(vol_block, label="卷级摘要")
                if vol_block:
                    blocks.append(vol_block)

        # ── 最近 10 章详细 timeline（短期精确记忆，最低优先级） ──
        if timeline:
            recent = timeline[-10:]
            tl_lines: list[str] = []
            tl_lines.append(f"【最近动态与前情提要 (最近 {len(recent)} 章)】")
            tl_lines.append("以下内容是最近章节中已经发生且不可更改的既定事实。")
            tl_lines.append(
                "你在撰写新章节时，必须严格对齐以下所有条目，绝对不允许与它们产生任何矛盾："
            )
            tl_lines.append("")

            for entry in recent:
                tl_lines.append(f"─── 第 {entry.chapter_number} 章 ───")
                if entry.summary:
                    tl_lines.append(f"剧情摘要：{entry.summary}")
                if entry.state_changes:
                    tl_lines.append(f"关键状态变更：{entry.state_changes}")
                # 章节衔接增强信息
                if getattr(entry, "scene_location", ""):
                    tl_lines.append(f"结尾场景：{entry.scene_location}")
                if getattr(entry, "emotional_state", ""):
                    tl_lines.append(f"情绪基调：{entry.emotional_state}")
                if getattr(entry, "cliffhanger", ""):
                    tl_lines.append(f"结尾悬念：{entry.cliffhanger}")
                if getattr(entry, "pending_actions", ""):
                    tl_lines.append(f"未完成动作：{entry.pending_actions}")
                tl_lines.append("")

            tl_lines.append("【约束指令】")
            tl_lines.append(
                "1. 上述所有条目均为已发生的「既定事实」，新章节的内容必须完全兼容这些事实。"
            )
            tl_lines.append(
                "2. 角色境界、伤势、宝物持有、人际关系等状态必须与 timeline 中记录的一致。"
            )
            tl_lines.append(
                "3. 如果新章节需要推进某个角色的变化（如突破、死亡），请在后续新章节中合理描写，"
                "但不得推翻 timeline 中已记录的状态。"
            )
            tl_lines.append("")
            tl_block = "\n".join(tl_lines)
            if budget:
                tl_block = budget.consume_or_omit(tl_block, label="章节时间线")
            if tl_block:
                blocks.append(tl_block)

        return "\n".join(blocks)

    @staticmethod
    def _build_chapter_bridging_block(
        previous_summary: str,
        chapter_number: int,
        timeline: list[TimelineEntry] | None = None,
    ) -> str | None:
        """构建【章节衔接指令】— 确保新章节自然承接上一章的结尾。

        从结构化前文摘要和时间线末条中提取衔接信息，
        生成明确的「如何开头」指令，消除章节间的割裂感。
        """
        if not previous_summary:
            return None

        lines: list[str] = []
        lines.append("【章节衔接指令】")
        lines.append("以下是上一章的完整衔接信息，新章节的开头必须自然承接这些内容：")
        lines.append("")
        lines.append(previous_summary)
        lines.append("")

        # 从时间线末条提取精确的衔接线索
        if timeline:
            last = timeline[-1]
            bridging_hints: list[str] = []
            if getattr(last, "scene_location", ""):
                bridging_hints.append(f"上一章结尾场景：{last.scene_location}")
            if getattr(last, "emotional_state", ""):
                bridging_hints.append(f"上一章结尾情绪：{last.emotional_state}")
            if getattr(last, "cliffhanger", ""):
                bridging_hints.append(f"待回应的悬念：{last.cliffhanger}")
            if getattr(last, "pending_actions", ""):
                bridging_hints.append(f"未完成的动作：{last.pending_actions}")
            if bridging_hints:
                lines.append("【精确衔接线索】")
                lines.extend(bridging_hints)
                lines.append("")

        lines.append("【开头要求 — 必须严格执行】")
        lines.append(
            "1. 本章第一个场景必须直接承接上一章结尾，不可突兀跳转场景或跳过时间。"
        )
        lines.append(
            "2. 如果上一章有悬念/未完成动作，本章前500字必须回应（不一定要解决，但要推进）。"
        )
        lines.append(
            "3. 角色情绪必须与上一章结尾连续，不可莫名情绪跳跃（上章紧张→本章不可突然轻松搞笑）。"
        )
        lines.append(
            "4. 场景转换必须有明确的叙事过渡（如：一行空行+时间/地点标注），不可无声切换。"
        )
        lines.append(
            "5. 本章开头前100字必须有冲突或异常事件，禁止从天气/风景/日常闲聊开始。"
        )

        return "\n".join(lines)

    @staticmethod
    def _build_tension_rhythm_block(
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """构建【张力节奏分析】提示块 — 基于近几章张力等级动态推荐本章张力。

        分析最近 5 章的 tension_level，判断是否需要呼吸章或需要提升张力。
        返回空字符串当 timeline 不足时（冷启动无数据）。
        """
        if not timeline or len(timeline) < 2:
            return ""

        recent = timeline[-5:]
        tensions = [getattr(e, "tension_level", 3) for e in recent]
        avg = sum(tensions) / len(tensions)

        # 计算连续高张力章数（从最近往前数）
        consecutive_high = 0
        for t in reversed(tensions):
            if t >= 4:
                consecutive_high += 1
            else:
                break

        # 计算连续低张力章数
        consecutive_low = 0
        for t in reversed(tensions):
            if t <= 2:
                consecutive_low += 1
            else:
                break

        lines: list[str] = []
        lines.append("【张力节奏分析】")
        lines.append(f"近{len(tensions)}章张力等级：{tensions}（均值{avg:.1f}）")

        if consecutive_high >= 3:
            lines.append(
                f"⚠️ 已连续 {consecutive_high} 章高张力（≥4级）！本章必须安排为呼吸章（张力1-2级）。\n"
                "聚焦于：角色日常互动、环境氛围描写、内心独白、世界观细节展开、伏笔回收。\n"
                "本章小节数建议：1-2个，每节充分展开，不急于推进情节。"
            )
        elif consecutive_high >= 2:
            lines.append(
                "已连续2章高张力，本章建议安排中低张力（2-3级），给读者喘息空间。\n"
                "可以包含：角色关系深化、世界观展开、轻松对话，但可保留一条暗线推进。"
            )
        elif consecutive_low >= 3:
            lines.append(
                f"近 {consecutive_low} 章持续低张力（≤2级），本章应适当提升张力（3-4级），引入新的冲突或转折。\n"
                "避免读者感到沉闷，需要一个新的刺激点。"
            )
        elif consecutive_low >= 2:
            lines.append(
                "近2章偏平淡，本章建议回升到3级张力，推进主线或引入新悬念。"
            )
        else:
            lines.append(
                f"近期张力节奏正常（均值{avg:.1f}），本章可根据弧阶段任务自由安排张力等级。"
            )

        return "\n".join(lines)

    @staticmethod
    def _build_pacing_control_block(
        chapter_number: int,
        target_total_chapters: int | None,
        current_arc: StoryArc | None = None,
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """构建【节奏控制指令】提示块 — 智能完结与字数控场核心。

        根据剧情进度动态注入不同的完结/控场指令：
        - 有活跃弧线 → 弧线级节奏控制（最优先）
        - 未设总章数 → 自然推进，大纲已理顺则引入完结高潮
        - 进度 < 70% → 维持铺垫，展开世界观
        - 70% ≤ 进度 < 90% → 收拢支线，推向高潮
        - 进度 ≥ 90% → 强制完结终章指令

        新增 timeline 参数用于注入情绪曲线指导，基于上一章的情绪基调
        给出本章的情绪走向建议，避免情绪断裂。
        """
        if current_arc is not None and isinstance(current_arc, dict):
            current_arc = _to_obj(current_arc)
        blocks: list[str] = []
        blocks.append("【节奏控制指令】")

        # ── 弧线感知模式（最优先） ──
        arc_status = getattr(current_arc, "status", None)
        arc_start = getattr(current_arc, "start_chapter", 1)
        arc_planned = getattr(current_arc, "planned_chapters", 50)
        if current_arc and arc_status == "active":
            arc_chapter = chapter_number - arc_start + 1
            arc_total = arc_planned
            arc_progress = arc_chapter / arc_total if arc_total > 0 else 0

            blocks.append(
                f"当前处于第 {getattr(current_arc, 'order', '?')} 个弧线「{getattr(current_arc, 'title', '未知弧线')}」"
                f"（第 {arc_start}-{arc_start + arc_total - 1} 章，"
                f"共 {arc_total} 章计划）。"
            )
            blocks.append(
                f"弧线进度：第 {chapter_number} 章 / 弧线第 {arc_chapter} 章"
                f"（弧线进度 {arc_progress:.0%}）。"
            )
            blocks.append(f"本弧线核心冲突：{getattr(current_arc, 'core_conflict', '未知')}")

            # ── 阶段里程碑注入（核心防rush机制） ──
            current_phase = None
            phases = getattr(current_arc, "phases", None) or []
            if phases:
                # arc_chapter 是 1-based，phase offset 是 0-based
                offset_in_arc = arc_chapter - 1
                for phase in phases:
                    if (
                        getattr(phase, "start_offset", 0)
                        <= offset_in_arc
                        < getattr(phase, "end_offset", 0)
                    ):
                        current_phase = phase
                        break
                # 降级：如果没找到匹配的阶段，用最后一个
                if current_phase is None and phases:
                    last_phase = phases[-1]
                    if offset_in_arc >= getattr(last_phase, "start_offset", 0):
                        current_phase = last_phase

            if current_phase:
                phase_ch = arc_chapter - getattr(current_phase, "start_offset", 0)
                phase_total = getattr(current_phase, "end_offset", 0) - getattr(
                    current_phase, "start_offset", 0
                )
                blocks.append("")
                blocks.append(
                    f"📍【当前阶段】阶段{getattr(current_phase, 'phase_order', '?')}：{getattr(current_phase, 'title', '未知')}"
                    f"（弧线内第 {phase_ch}/{phase_total} 章）"
                )
                if getattr(current_phase, "narrative_task", ""):
                    blocks.append(f"✅ 本阶段任务：{current_phase.narrative_task}")
                if getattr(current_phase, "forbidden_rush", ""):
                    blocks.append(f"🚫 严禁提前推进：{current_phase.forbidden_rush}")
                blocks.append(
                    "【节奏参考】建议围绕本阶段任务展开叙事，"
                    "可适当铺垫后续内容但不要提前完成后续阶段的核心事件。"
                    "多写细节、多铺垫、多刻画角色内心，保持节奏张弛有度。"
                )
            else:
                # 无阶段里程碑时的降级逻辑
                if arc_progress < 0.30:
                    blocks.append(
                        "剧情处于【弧线铺垫阶段】—— 逐步展开本弧线的核心矛盾，"
                        "建立新的威胁/势力/谜题。不要急于解决冲突。"
                    )
                elif arc_progress < 0.70:
                    blocks.append(
                        "剧情处于【弧线发展阶段】—— 深化冲突，推高紧张度，"
                        "展开角色在本弧线中的成长和抉择。"
                    )
                elif arc_progress < 0.90:
                    blocks.append(
                        "剧情处于【弧线高潮阶段】—— 迅速收拢本弧线的支线，推向核心冲突的爆发点。"
                    )
                else:
                    is_last = getattr(current_arc, "is_last_arc", False)
                    blocks.append(
                        f"🚨【弧线终章 — 「{getattr(current_arc, 'title', '未知弧线')}」即将完结！】🚨\n"
                        f"收束条件：{getattr(current_arc, 'resolution', '未知')}\n"
                        "本弧线的核心冲突必须在接下来的 1-3 章内解决。"
                        "交代清楚本弧线所有关键角色的阶段性结局。"
                    )
                    if is_last:
                        blocks.append(
                            "⚠️ 这是全书最后一条弧线！所有伏笔必须回收，"
                            "所有角色弧线必须完结，给出完整的全书闭环。"
                            "严禁开启新剧情、新支线或新伏笔！"
                        )
                    else:
                        blocks.append("为下一个故事弧线留下引子/悬念。")

            # ── 情绪曲线指导（基于上一章情绪基调） ──
            if timeline:
                last_entry = timeline[-1]
                last_emotion = getattr(last_entry, "emotional_state", "")
                if last_emotion:
                    blocks.append("")
                    blocks.append("【情绪曲线指导】")
                    blocks.append(f"上一章结尾情绪基调：{last_emotion}")
                    blocks.append(
                        "请根据上一章的情绪基调，合理设计本章的情绪走向：\n"
                        "- 如果上一章是高压/紧张状态，本章可适当给读者喘息空间，但不要骤然松弛\n"
                        "- 如果上一章是舒缓/日常状态，本章应逐步引入新的张力\n"
                        "- 如果上一章留下了悬念，本章开头应维持相应的紧张感\n"
                        "- 情绪过渡必须自然流畅，不要出现突兀的情绪跳跃"
                    )

            # ── 张力节奏分析（基于近几章张力等级） ──
            tension_block = PromptManager._build_tension_rhythm_block(timeline)
            if tension_block:
                blocks.append("")
                blocks.append(tension_block)

            blocks.append("")
            return "\n".join(blocks)

        if target_total_chapters is None or target_total_chapters <= 0:
            # 未设定总章数 — 自然推进模式，但设最低章数保护
            blocks.append(f"未设定预期总章数。当前已写到第 {chapter_number} 章。")
            if chapter_number < 80:
                blocks.append(
                    "⚠️ 当前章数不足 80 章，严禁仓促完结！这是一部长篇小说，"
                    "必须有足够的世界观展开、支线剧情、角色成长和势力博弈。"
                )
                blocks.append(
                    "请继续深化剧情：展开新支线、引入新势力/角色、设计阶段性小高潮，"
                    "让故事层次更加丰富。不要急于收拢主线。"
                )
            else:
                blocks.append("请根据当前剧情高潮自然推进故事发展。")
                blocks.append(
                    "若大纲剧情已充分展开、所有支线已收拢、核心冲突已爆发，"
                    "可适时引入完结高潮。但必须确认：所有伏笔已回收、所有角色弧线已完成。"
                )
            blocks.append("不要刻意拖长剧情，也不要仓促完结——保持一个自然的故事弧线。")
        else:
            progress = chapter_number / target_total_chapters
            if progress < 0.70:
                # 前期：铺垫展开
                blocks.append(
                    f"当前进度：第 {chapter_number} 章 / 共 {target_total_chapters} 章 "
                    f"（{progress:.0%}）。"
                )
                blocks.append("剧情处于【前期铺垫阶段】。")
                blocks.append("维持剧情铺垫，稳步展开世界观和支线冲突。")
                blocks.append("适当埋设伏笔，丰富角色关系网，但不要过早引爆核心矛盾。")
            elif progress < 0.90:
                # 中期：收拢高潮
                blocks.append(
                    f"当前进度：第 {chapter_number} 章 / 共 {target_total_chapters} 章 "
                    f"（{progress:.0%}）。"
                )
                blocks.append("剧情处于【高潮冲刺阶段】！")
                blocks.append("迅速将所有支线收拢，将矛盾推向全书最高潮。")
                blocks.append("尽量减少新设定引入，聚焦在已存在的冲突和谜题上。")
            else:
                # 终章：强制完结
                blocks.append(
                    f"当前进度：第 {chapter_number} 章 / 共 {target_total_chapters} 章 "
                    f"（{progress:.0%}）。"
                )
                blocks.append("🚨【完结终章指令 — 本书即将完结！】🚨")
                blocks.append("本章必须是终极决战或大团圆收尾！")
                blocks.append("彻底交代所有核心角色的结局。")
                blocks.append("给出完美的「全书完」闭环，严禁开启新剧情或新伏笔！")
                blocks.append("所有未解之谜必须在本章内给出明确交代。")

        # ── 情绪曲线指导（基于上一章情绪基调） ──
        if timeline:
            last_entry = timeline[-1]
            last_emotion = getattr(last_entry, "emotional_state", "")
            if last_emotion:
                blocks.append("")
                blocks.append("【情绪曲线指导】")
                blocks.append(f"上一章结尾情绪基调：{last_emotion}")
                blocks.append(
                    "请根据上一章的情绪基调，合理设计本章的情绪走向：\n"
                    "- 如果上一章是高压/紧张状态，本章可适当给读者喘息空间，但不要骤然松弛\n"
                    "- 如果上一章是舒缓/日常状态，本章应逐步引入新的张力\n"
                    "- 如果上一章留下了悬念，本章开头应维持相应的紧张感\n"
                    "- 情绪过渡必须自然流畅，不要出现突兀的情绪跳跃"
                )

        # ── 张力节奏分析（基于近几章张力等级） ──
        tension_block = PromptManager._build_tension_rhythm_block(timeline)
        if tension_block:
            blocks.append("")
            blocks.append(tension_block)

        blocks.append("")
        return "\n".join(blocks)

    @staticmethod
    def build_world_context(
        world: WorldSetting,
        max_len: int = 800,
        budget: TokenBudget | None = None,
    ) -> str:
        """将 WorldSetting 压缩为紧凑的上下文文本（跳过 id/version/时间戳）。

        若传入 budget，使用 TokenBudget 感知的消费逻辑替代简单截断。
        """
        parts: list[str] = []
        parts.append(f"世界名称：{world.name}")
        if world.power_system:
            parts.append(f"力量体系：{'、'.join(world.power_system)}")
        if world.core_rules:
            parts.append(f"核心规则：{world.core_rules[:200]}")
        if world.historical_background:
            parts.append(f"历史背景：{world.historical_background[:200]}")
        if world.geography:
            parts.append(f"地理环境：{'、'.join(world.geography)}")
        if world.technological_level:
            parts.append(f"科技水平：{world.technological_level}")
        if world.cultural_features:
            parts.append(f"文化特征：{'、'.join(world.cultural_features)}")
        if world.world_tone:
            parts.append(f"世界基调：{world.world_tone}")

        result = "\n".join(parts)
        if budget:
            return budget.consume_or_omit(result[:max_len], label="世界观")
        return result[:max_len]

    @staticmethod
    def build_characters_context(
        characters: list[Character],
        max_len: int = 5000,
        budget: TokenBudget | None = None,
        current_chapter: int | None = None,
    ) -> str:
        """将多个角色压缩为结构清晰的文本（分隔线区隔，防止 AI 混淆）。

        截断策略：
        - 计算所有角色的「背景+外貌+动机」总字数
        - 总字数 ≤ max_len 时不截断，发送完整文本
        - 总字数 > max_len 时启动截断：背景 300、外貌 100、动机 200

        若传入 budget，使用 TokenBudget 感知的消费逻辑替代简单截断。
        若传入 current_chapter，过滤掉尚未到出场章节的角色。
        """
        # 按出场章节过滤：只注入已出场的角色
        visible = characters
        if current_chapter is not None:
            visible = [
                ch
                for ch in characters
                if ch.first_appearance_chapter is None
                or ch.first_appearance_chapter <= current_chapter
            ]

        # 计算总字数（背景+外貌+动机）
        total_chars = sum(
            len(ch.background_story or '') + len(ch.appearance or '') + len(ch.motivation or '')
            for ch in visible
        )
        need_truncate = total_chars > max_len

        blocks: list[str] = []
        for i, ch in enumerate(visible, start=1):
            lines: list[str] = []
            lines.append(f"========== 角色 #{i} ==========")
            lines.append(f"姓名：{ch.name}")
            # 标注首次出场章节（仅在非默认值时显示，帮助 LLM 控制角色登场时机）
            if ch.first_appearance_chapter is not None and ch.first_appearance_chapter > 1:
                lines.append(
                    f"【首次出场章节：第 {ch.first_appearance_chapter} 章（在此之前不得登场）】"
                )
            if ch.personality:
                lines.append(f"性格：{'、'.join(ch.personality)}")
            if ch.occupation:
                lines.append(f"职业：{ch.occupation}")
            if ch.abilities:
                lines.append(f"能力：{'、'.join(ch.abilities)}")
            if ch.background_story:
                lines.append(f"背景故事：{ch.background_story[:300] if need_truncate else ch.background_story}")
            if ch.appearance:
                lines.append(f"外貌：{ch.appearance[:100] if need_truncate else ch.appearance}")
            if ch.motivation:
                lines.append(f"核心动机：{ch.motivation[:200] if need_truncate else ch.motivation}")
            if ch.faction:
                lines.append(f"所属势力：{ch.faction}")
            lines.append("=" * 28)
            blocks.append("\n".join(lines))

        result = "\n\n".join(blocks)
        if budget:
            return budget.consume_or_omit(result[:max_len], label="角色表")
        return result[:max_len]

    @staticmethod
    def build_plot_context(
        plot: PlotOutline,
        max_len: int = 3000,
        budget: TokenBudget | None = None,
        chapter_number: int | None = None,
        total_chapters: int | None = None,
    ) -> str:
        """将 PlotOutline 压缩为剧情上下文（跳过 id/main_characters/version/时间戳）。

        若传入 budget，使用 TokenBudget 感知的消费逻辑替代简单截断。
        新增 chapter_number/total_chapters 用于追加当前进度快照，帮助 LLM 理解
        「当前写到哪了、与大纲计划是否一致」，避免脱离整体规划。
        """
        parts: list[str] = []
        if plot.core_conflict:
            parts.append(f"核心冲突：{plot.core_conflict[:200]}")

        # 优先使用卷+弧结构，否则回退到 acts 向后兼容
        if plot.volumes:
            for vol in plot.volumes:
                vol_line = f"【第{vol.order}卷·{vol.title}】{vol.summary[:300]}"
                # 列出该卷下的弧线
                vol_arcs = [a for a in plot.arcs if a.volume_order == vol.order]
                if vol_arcs:
                    arc_parts = []
                    for a in vol_arcs:
                        arc_parts.append(
                            f"  弧{a.order}「{a.title}」{a.summary[:200]}（{a.planned_chapters}章，冲突：{a.core_conflict[:150]}）"
                        )
                    vol_line += "\n" + "\n".join(arc_parts)
                parts.append(vol_line)
        else:
            for act in plot.acts:
                parts.append(f"【第{act.order}卷】{act.title}：{act.summary[:300]}")

        if plot.theme:
            parts.append(f"主题：{plot.theme}")
        if plot.narrative_perspective:
            parts.append(f"叙事视角：{plot.narrative_perspective}")

        # ── 当前进度快照（帮助 LLM 理解当前位置） ──
        if chapter_number is not None and chapter_number > 1:
            snapshot_lines: list[str] = []
            snapshot_lines.append("")
            snapshot_lines.append("【当前进度快照】")
            snapshot_lines.append(f"正在撰写第 {chapter_number} 章")
            if total_chapters and total_chapters > 0:
                progress = chapter_number / total_chapters
                snapshot_lines.append(f"全书计划 {total_chapters} 章，当前进度 {progress:.0%}")

            # 定位当前章节属于哪个卷/弧
            if plot.volumes:
                for vol in plot.volumes:
                    vol_arcs = [a for a in plot.arcs if a.volume_order == vol.order]
                    for a in vol_arcs:
                        arc_start = getattr(a, "start_chapter", None)
                        arc_planned = getattr(a, "planned_chapters", 50)
                        if arc_start and arc_start <= chapter_number < arc_start + arc_planned:
                            arc_ch = chapter_number - arc_start + 1
                            snapshot_lines.append(
                                f"当前处于第 {vol.order} 卷「{vol.title}」→ 弧线「{a.title}」"
                                f"（弧线内第 {arc_ch}/{arc_planned} 章）"
                            )
                            snapshot_lines.append(f"弧线核心冲突：{a.core_conflict[:100]}")
                            break

            parts.append("\n".join(snapshot_lines))

        result = "\n".join(parts)
        if budget:
            return budget.consume_or_omit(result[:max_len], label="剧情大纲")
        return result[:max_len]

    # ------------------------------------------------------------------
    # 世界观生成 (World Generation)
    # ------------------------------------------------------------------

    @staticmethod
    def build_world_system_prompt(style_hint: str = "", style: StyleProfile | None = None) -> str:
        """世界观生成的 System Prompt。"""
        prompt = "你是一个资深小说设定师，擅长为奇幻、科幻、仙侠等各类题材构建严谨且富有想象力的世界观设定。"
        if style_hint:
            prompt += f"\n风格要求：{style_hint}"
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"
        return prompt

    @staticmethod
    def build_world_user_prompt(user_input: str) -> str:
        """世界观生成的 User Prompt。"""
        return (
            f"请根据以下提示，生成一个完整的世界观设定，"
            f"包括世界名称、力量体系、核心规则、历史背景、地理环境等：\n\n{user_input}\n\n"
            f"【重要】请根据当前选择的流派和世界观描述，额外为本书拟定一个极其符合网文爆款逻辑、吸引人的『书名』"
            f"（例如：如果是末世吐槽流，起名如《末世：我靠弹幕吐槽成神》）。"
            f"请将书名作为 JSON 的 novel_title 字段连同世界观一起返回。\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"novel_title":"书名","name":"世界名称","power_system":["力量体系1","力量体系2"],"core_rules":"核心规则描述","historical_background":"历史背景","geography":["地理1","地理2"],"technological_level":"科技水平或null","cultural_features":["文化1","文化2"],"world_tone":"世界基调或null"}}'
        )

    # ------------------------------------------------------------------
    # 角色生成 (Character Generation)
    # ------------------------------------------------------------------

    @staticmethod
    def build_character_system_prompt(
        style: StyleProfile | None = None,
        male_lead_name: str | None = None,
        female_lead_name: str | None = None,
    ) -> str:
        """角色生成的 System Prompt。

        支持【导演模式】主角定制：
        若传入了 male_lead_name 或 female_lead_name，在 prompt 末尾
        注入【强制核心设定】指令，约束大模型不得更改主角名字，
        所有设定和剧情必须以指定主角为绝对核心。
        """
        prompt = (
            "你是一个资深角色设定师。你擅长在世界观约束下设计有血有肉的角色，"
            "确保角色的能力、背景与世界观高度一致，且性格鲜明。\n\n"
            "【角色多样性要求】每次生成的角色身份、职业、背景必须与常见模板不同。"
            "禁止连续使用同一类身份设定。"
            "优先选择与世界观深度绑定的独特身份。"
        )
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"

        # ── 导演模式：主角定制 ─────────────────────────────────────
        if male_lead_name or female_lead_name:
            male_part = male_lead_name or "（未指定）"
            female_part = female_lead_name or "（未指定）"
            prompt += (
                "\n\n【强制核心设定】\n"
                f"用户已指定男主名为【{male_part}】，女主名为【{female_part}】，"
                "你生成的所有人物设定和剧情线必须以此二人为绝对核心，严禁更改名字！"
            )

        return prompt

    @staticmethod
    def build_batch_characters_system_prompt(
        style: StyleProfile | None = None,
        names: list[str] | None = None,
    ) -> str:
        """批量角色生成的 System Prompt。

        核心逻辑：
        - 若 names 非空 → AI 必须严格使用这些姓名，为每个名字生成完整人物卡，禁止增删改名。
        - 若 names 为空或 None → AI 根据世界观自然衍生一男一女核心主角（名字由 AI 自行构思）。
        """
        prompt = (
            "你是一个资深角色设定师。你擅长在世界观约束下设计有血有肉的角色，"
            "确保角色的能力、背景与世界观高度一致，且性格鲜明。"
        )
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"

        if names and len(names) > 0:
            # ── 有名：强制使用传入名单 ──
            prompt += "\n\n【用户已指定角色名 — 强制核心设定】\n"
            prompt += "你必须严格按照以下名单中的姓名为每个角色生成完整人物卡，严禁更改、遗漏或增补多余主角！\n"
            for i, n in enumerate(names, start=1):
                prompt += f"  {i}. {n}\n"
            prompt += (
                "\n请为以上每个角色生成完整的角色设定（性格、职业、能力、背景故事、外貌、核心动机等），"
                "每个角色必须与世界观高度契合。"
            )
        else:
            # ── 无名：自然衍生一男一女核心主角 ──
            prompt += (
                "\n\n【用户未指定角色名 — 自动衍生】\n"
                "请根据当前世界观的特点，自然衍生出两位核心主角（一男一女），"
                "包括他们的姓名、性格、职业、能力、背景故事、外貌、核心动机等设定。\n"
                "姓名由你根据世界观的文化背景自行构思，要求贴切且易于记忆。"
            )

        return prompt

    @staticmethod
    def build_batch_characters_user_prompt(
        world_context: str,
        plot: PlotOutline | None = None,
        existing_characters: list[Character] | None = None,
    ) -> str:
        """批量角色生成的 User Prompt — 基于世界观自动推导所有必要角色。"""
        appearance_context = PromptManager._build_appearance_chapter_context(plot, existing_characters)
        appearance_instruction = PromptManager._build_appearance_chapter_instruction() if plot else ""

        fields = (
            f"  - name：姓名\n"
            f"  - gender：性别\n"
            f"  - occupation：职业/身份\n"
            f"  - personality：性格标签数组\n"
            f"  - background_story：背景故事\n"
            f"  - abilities：核心能力/金手指数组\n"
            f"  - appearance：外貌描述\n"
            f"  - motivation：核心动机\n"
            f"  - faction：所属势力或null\n"
            f"  - age：年龄数字或null"
        )
        if plot:
            fields += (
                f"\n  - first_appearance_chapter：首次出场章节号（整数）\n"
                f"  - first_appearance_reason：出场理由（50字以内）"
            )

        json_example = (
            f'[{{"name":"姓名","gender":"男/女","occupation":"职业/身份",'
            f'"personality":["性格1","性格2"],"background_story":"背景故事",'
            f'"abilities":["能力1","能力2"],"appearance":"外貌描述",'
            f'"motivation":"核心动机","faction":"所属势力或null","age":年龄数字或null'
        )
        if plot:
            json_example += ',"first_appearance_chapter":3,"first_appearance_reason":"理由"'
        json_example += '}]'

        return (
            f"【当前世界观】\n{world_context}\n\n"
            f"请基于上述世界观，生成所有要求的角色设定。\n"
            f"每个角色都需要包含以下标准人物卡字段：\n"
            f"{fields}\n\n"
            f"{appearance_context}"
            f"{appearance_instruction}"
            f"请严格按 JSON 数组格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{json_example}'
        )

    @staticmethod
    def build_extra_character_system_prompt(
        style: StyleProfile | None = None,
    ) -> str:
        """配角生成的 System Prompt — 生成单个配角，不涉及主角核心设定。"""
        prompt = (
            "你是一个资深角色设定师。你擅长在世界观约束下设计有血有肉的角色，"
            "确保角色的能力、背景与世界观高度一致，且性格鲜明。"
        )
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"
        return prompt

    @staticmethod
    def build_extra_character_user_prompt(
        world_context: str,
        character_hint: str,
        plot: PlotOutline | None = None,
        existing_characters: list[Character] | None = None,
    ) -> str:
        """配角生成的 User Prompt — 用户自由描述配角，不设主角约束。"""
        appearance_context = PromptManager._build_appearance_chapter_context(plot, existing_characters)
        appearance_instruction = PromptManager._build_appearance_chapter_instruction() if plot else ""

        fields = (
            f"  - name：姓名\n"
            f"  - personality：性格标签数组\n"
            f"  - occupation：职业\n"
            f"  - abilities：核心能力/金手指数组\n"
            f"  - background_story：背景故事\n"
            f"  - appearance：外貌描述\n"
            f"  - motivation：核心动机\n"
            f"  - faction：所属势力或null\n"
            f"  - gender：性别或null\n"
            f"  - age：年龄数字或null"
        )
        if plot:
            fields += (
                f"\n  - first_appearance_chapter：首次出场章节号（整数）\n"
                f"  - first_appearance_reason：出场理由（50字以内）"
            )

        json_example = (
            f'{{"name":"姓名","personality":["性格1","性格2"],"occupation":"职业",'
            f'"abilities":["能力1","能力2"],"background_story":"背景故事",'
            f'"appearance":"外貌描述","motivation":"核心动机",'
            f'"faction":"所属势力或null","gender":"性别或null","age":年龄数字或null'
        )
        if plot:
            json_example += ',"first_appearance_chapter":3,"first_appearance_reason":"理由"'
        json_example += '}'

        return (
            f"【当前世界观】\n{world_context}\n\n"
            f"【角色要求】\n请基于上述世界观，设计一个配角。\n"
            f"用户对角色的描述：{character_hint}\n\n"
            f"请输出角色的姓名、性格、职业、能力、背景故事、外貌、核心动机等设定。\n"
            f"{fields}\n\n"
            f"{appearance_context}"
            f"{appearance_instruction}"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{json_example}'
        )

    @staticmethod
    def build_character_user_prompt(
        world_context: str,
        character_hint: str,
        plot: PlotOutline | None = None,
        existing_characters: list[Character] | None = None,
    ) -> str:
        """角色生成的 User Prompt — 融合世界观上下文与用户对角色的要求。"""
        appearance_context = PromptManager._build_appearance_chapter_context(plot, existing_characters)
        appearance_instruction = PromptManager._build_appearance_chapter_instruction() if plot else ""

        fields = (
            f"  - name：姓名\n"
            f"  - personality：性格标签数组\n"
            f"  - occupation：职业\n"
            f"  - abilities：核心能力/金手指数组\n"
            f"  - background_story：背景故事\n"
            f"  - appearance：外貌描述\n"
            f"  - motivation：核心动机\n"
            f"  - faction：所属势力或null\n"
            f"  - gender：性别或null\n"
            f"  - age：年龄数字或null"
        )
        if plot:
            fields += (
                f"\n  - first_appearance_chapter：首次出场章节号（整数）\n"
                f"  - first_appearance_reason：出场理由（50字以内）"
            )

        json_example = (
            f'{{"name":"姓名","personality":["性格1","性格2"],"occupation":"职业",'
            f'"abilities":["能力1","能力2"],"background_story":"背景故事",'
            f'"appearance":"外貌描述","motivation":"核心动机",'
            f'"faction":"所属势力或null","gender":"性别或null","age":年龄数字或null'
        )
        if plot:
            json_example += ',"first_appearance_chapter":3,"first_appearance_reason":"理由"'
        json_example += '}'

        return (
            f"【当前世界观】\n{world_context}\n\n"
            f"【角色要求】\n请基于上述世界观，设计一个符合该世界规则的角色。\n"
            f"用户对角色的描述：{character_hint}\n\n"
            f"请输出角色的姓名、性格、职业、能力、背景故事、外貌、核心动机等设定。\n"
            f"{fields}\n\n"
            f"{appearance_context}"
            f"{appearance_instruction}"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{json_example}'
        )

    # ------------------------------------------------------------------
    # 出场章节辅助
    # ------------------------------------------------------------------

    @staticmethod
    def _build_appearance_chapter_context(
        plot: PlotOutline | None,
        existing_characters: list[Character] | None = None,
    ) -> str:
        """构建出场章节上下文 — 当情节大纲存在时，为角色生成提供出场章节推断依据。"""
        if not plot:
            return ""

        lines = ["\n\n【情节大纲信息 — 用于推断角色出场章节】"]

        # 弧线信息
        if plot.arcs:
            lines.append("\n故事弧线：")
            for arc in plot.arcs:
                lines.append(
                    f"  - 弧线{arc.order}「{arc.title}」：第{arc.start_chapter}章起，"
                    f"共{arc.planned_chapters}章，核心冲突：{arc.core_conflict[:100]}"
                )

        # 卷信息
        if plot.volumes:
            lines.append("\n卷结构：")
            for vol in plot.volumes:
                lines.append(f"  - 第{vol.order}卷「{vol.title}」：{vol.summary[:100]}")

        # 已有角色出场分布
        if existing_characters:
            appeared = [c for c in existing_characters if c.first_appearance_chapter is not None]
            if appeared:
                lines.append("\n已有角色出场章节：")
                for c in sorted(appeared, key=lambda x: x.first_appearance_chapter or 0):
                    lines.append(f"  - {c.name}：第{c.first_appearance_chapter}章出场")

        return "\n".join(lines)

    @staticmethod
    def _build_appearance_chapter_instruction() -> str:
        """构建出场章节生成指令 — 要求 AI 为角色推断合适的出场章节。"""
        return (
            "\n\n【出场章节推断要求】\n"
            "请为每个角色推断最合适的首次出场章节，并给出简短理由（50字以内）。\n"
            "规则：\n"
            "1. 根据角色的背景故事、动机、在剧情中的作用来判断\n"
            "2. 参考情节大纲中各章节的事件，找到角色登场的最佳锚点\n"
            "3. 角色首次出场应与其背景故事中的关键事件呼应\n"
            "4. 避免同一章节堆叠太多新角色（建议每章最多 1-2 个新角色）\n"
            "5. 核心角色通常在前几章出场，配角/反派可在后续章节\n\n"
            "输出要求：在每个角色的 JSON 中额外包含：\n"
            "  - first_appearance_chapter：整数，首次出场章节号\n"
            "  - first_appearance_reason：字符串，50字以内的出场理由\n"
        )

    # ------------------------------------------------------------------
    # 剧情生成 (Plot Generation)
    # ------------------------------------------------------------------

    @staticmethod
    def build_plot_system_prompt(style: StyleProfile | None = None) -> str:
        """剧情大纲生成的 System Prompt。"""
        prompt = (
            "你是一个资深剧情架构师，擅长编织扣人心弦的故事情节。"
            "你会基于世界观和角色设定，设计出结构严谨、冲突鲜明、节奏合理的剧情大纲。"
        )
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"
        # 注入 L4 全书级技法（核心公式/情绪折线/装逼打脸节奏）
        from engine.prompts.writing_craft import get_arc_craft
        arc_craft = get_arc_craft()
        if arc_craft:
            prompt += f"\n\n{arc_craft}"
        return prompt

    @staticmethod
    def build_plot_user_prompt(
        world_context: str,
        characters_context: str,
        plot_hint: str,
        target_total_chapters: int | None = None,
    ) -> str:
        """剧情大纲生成的 User Prompt — 融合世界观、角色表和剧情诉求。

        当 target_total_chapters 不为 None 时，会生成弧线级大纲（arcs）。
        """
        base = (
            f"【世界观设定】\n{world_context}\n\n"
            f"【主要角色】\n{characters_context}\n\n"
            f"【剧情要求】\n{plot_hint}\n\n"
        )

        if target_total_chapters and target_total_chapters > 0:
            expected_vols = max(3, round(target_total_chapters / 150))
            base += (
                f"请为一部 {target_total_chapters} 章的长篇小说规划卷结构。\n\n"
                f"【要求】\n"
                f"- 输出合法 JSON，不要输出其他文字\n"
                f"- 恰好 {expected_vols} 个卷\n"
                f"- 严格遵守每个角色标注的「首次出场章节」，在该章节所属卷之前的角色不得在 summary 中提及出场\n"
                f"- 每卷字段：title（卷名，不加「第X卷」前缀）、summary（100-200字概要）、"
                f"estimated_chapters（本卷章数）、division_criteria（划分理由）\n"
                f"- estimated_chapters：你认为该卷故事需要多少章，按情节完整性填写\n"
                f"- 同时输出 core_conflict、theme、narrative_perspective\n\n"
                f"JSON 格式：\n"
                f'{{"core_conflict":"...","theme":"...","narrative_perspective":"...","volumes":['
                f'{{"title":"卷名","summary":"概要","estimated_chapters":100,"division_criteria":"理由"}},'
                f'{{"title":"卷名","summary":"概要","estimated_chapters":100,"division_criteria":"理由"}}'
                f"]}}"
            )
        else:
            base += (
                f"请基于以上世界观和角色，设计完整的剧情大纲。\n\n"
                f"【要求】\n"
                f"- 必须输出合法 JSON，不要输出任何其他文字\n"
                f"- 严格遵守每个角色标注的「首次出场章节」，在该章节所属卷之前的角色不得在 summary 中提及出场\n"
                f"- 输出 volumes 数组\n"
                f"- 每卷必须有 title、summary、estimated_chapters、division_criteria 四个字段\n"
                f"- title 只写卷名（如：凡人入道、宗门崛起），不要写「第X卷：」前缀\n"
                f"- estimated_chapters 必须为整数，建议每卷 100~200 章\n"
                f"- summary 约 100-200 字，概括本卷核心剧情\n"
                f"- 同时输出 core_conflict（核心冲突）、theme（主题）、narrative_perspective（叙事视角）\n\n"
                f"JSON 格式：\n"
                f'{{"core_conflict":"核心冲突描述","theme":"主题主旨或null","narrative_perspective":"叙事视角或null","volumes":['
                f'{{"title":"卷名","summary":"本卷概要","estimated_chapters":180,"division_criteria":"划分理由"}},'
                f'{{"title":"卷名","summary":"本卷概要","estimated_chapters":180,"division_criteria":"划分理由"}}]}}'
            )
        return base

    # ------------------------------------------------------------------
    # 章内细纲生成 (Chapter Outline Generation) — 路线 B 第一步
    # ------------------------------------------------------------------

    @staticmethod
    def build_volume_split_system_prompt() -> str:
        """卷拆分的 System Prompt — 将一个大卷拆为 2~3 个子卷。"""
        return (
            "你是一位资深长篇网文架构师。你的任务是将一个过大的卷拆分为 2~3 个更小的子卷。\n"
            "每个子卷必须有独立的标题和概要，且保持剧情的连贯性。\n"
            "禁止输出任何 JSON 以外的文字。"
        )

    @staticmethod
    def build_volume_split_user_prompt(
        volume_title: str,
        volume_summary: str,
        volume_chapters: int,
        max_chapters_per_vol: int,
    ) -> str:
        """卷拆分的 User Prompt。"""
        split_count = max(2, -(-volume_chapters // max_chapters_per_vol))  # 向上取整
        return (
            f"请将以下卷拆分为 {split_count} 个子卷，每卷不超过 {max_chapters_per_vol} 章。\n\n"
            f"【原卷信息】\n"
            f"标题：{volume_title}\n"
            f"章数：{volume_chapters} 章\n"
            f"概要：{volume_summary}\n\n"
            f"【要求】\n"
            f"- 子卷标题简短（不超过10字），不要写「第X卷：」前缀\n"
            f"- 子卷概要 50~150 字，描述本子卷的核心剧情\n"
            f"- 子卷章数之和必须约等于 {volume_chapters}\n"
            f"- 保持剧情连贯性，按叙事节点自然划分\n\n"
            f"JSON 格式：\n"
            f'{{"sub_volumes":['
            f'{{"title":"子卷标题","summary":"子卷概要","estimated_chapters":100,"division_criteria":"划分理由"}},'
            f'{{"title":"子卷标题","summary":"子卷概要","estimated_chapters":100,"division_criteria":"划分理由"}}]}}'
        )

    # ------------------------------------------------------------------
    # 章内细纲生成 (Chapter Outline Generation) — 路线 B 第一步
    # ------------------------------------------------------------------

    @staticmethod
    def build_chapter_outline_system_prompt(
        style: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        character_states_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        relationship_context: str = "",
        story_context: str = "",
        style_references: str = "",
        market_context: str = "",
        chapter_number: int = 0,
    ) -> str:
        """章内细纲生成的 System Prompt。

        chapter_number: 当前章节号，<=3 时注入黄金三章指令。

        生成 3~4 个细分情节小节，供用户干预编辑。
        """
        prompt = (
            "你是一个顶级网文写手，擅长为每一章设计结构清晰、节奏合理的情节小节。\n"
            "你会将一整章内容拆分为 3~4 个有起承转合的情节片段。\n"
            "每个小节必须有明确的目标和冲突，禁止无功能的水节。"
        )
        prompt = PromptManager._inject_common_blocks(
            prompt, style=style,
            timeline=timeline, volume_summaries=volume_summaries,
            novel_summary=novel_summary, arc_summaries=arc_summaries,
            current_arc=current_arc, budget=budget,
            character_states_context=character_states_context,
            relationship_context=relationship_context,
            foreshadowing_context=foreshadowing_context,
            smart_context=smart_context, story_context=story_context,
            style_references=style_references,
            market_context=market_context,
            chapter_number=chapter_number,
            inject_hooks=False,  # 大纲不需要钩子选择指令
        )
        # 注入 L3 结构技法（大纲设计专用：开头事件密度/震惊分层/信息差/期待接力）
        from engine.prompts.writing_craft import get_outline_craft
        outline_craft = get_outline_craft()
        if outline_craft:
            prompt += f"\n\n{outline_craft}"
        return prompt

    @staticmethod
    def build_chapter_outline_user_prompt(
        world_context: str,
        characters_context: str,
        plot_context: str,
        previous_summary: str,
        chapter_number: int,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """章内细纲生成的 User Prompt。

        注入节奏控制指令和张力节奏分析，让 AI 根据张力等级
        动态决定小节数量和每个小节的张力类型。
        """
        pacing_block = PromptManager._build_pacing_control_block(
            chapter_number, target_total_chapters, current_arc=current_arc, timeline=timeline
        )

        lines = [
            f"【世界观设定】\n{world_context}",
            f"【本章出场角色】\n{characters_context}",
            f"【当前剧情节点】\n{plot_context}",
        ]
        if previous_summary:
            prev_block = f"【前文概要】\n{previous_summary}"
            if budget:
                prev_block = budget.consume_or_omit(prev_block, label="前文概要")
            if prev_block:
                lines.append(prev_block)
        lines.append(pacing_block)
        lines.append(
            f"请根据以上上下文，为第 {chapter_number} 章设计情节小节。\n\n"
            f"【章节容量控制】\n"
            f"本章只允许推进一个核心剧情事件（MAIN_EVENT）。\n"
            f"核心剧情事件必须满足以下条件之一：\n"
            f"- 角色命运发生变化\n"
            f"- 关系发生重大变化\n"
            f"- 冲突进入新阶段\n"
            f"- 获得关键能力\n"
            f"- 获得关键情报\n\n"
            f"除此之外的内容，应作为：\n"
            f"- SIDE_EVENT：人物塑造、世界观展示、关系推进、伏笔埋设\n"
            f"- DETAIL：情绪变化、心理活动、环境描写、氛围塑造\n\n"
            f"请优先保证：一个主事件写深，而不是多个主事件同时推进。\n"
            f"禁止在同一章连续完成多个重大剧情节点。\n\n"
            f"【张力与小节数规则】\n"
            f"- 如果节奏控制指令要求本章为「呼吸章」（张力1-2级）：安排 1-2 个小节，"
            f"聚焦氛围营造、角色闲聊、内心独白、世界观展开，不需要强情节推进。\n"
            f"- 如果张力3级（正常推进）：安排 2-3 个小节，有起承转合但不必每节都有冲突。\n"
            f"- 如果张力4-5级（高张力/高潮章）：安排 3-4 个小节，节奏紧凑，冲突密集。\n\n"
            f"【设计要求】\n"
            f"1. 每个小节标注：\n"
            f"   - tension_level: 张力等级 1-5\n"
            f"   - event_type: 事件类型 MAIN_EVENT / SIDE_EVENT / DETAIL\n"
            f"   - goal: 本节最终达成什么目标\n"
            f"   - conflict: 本节核心阻碍/冲突（DETAIL 可留空）\n"
            f"2. 小节之间要有逻辑连贯性。\n"
            f"3. 将节奏控制指令中的要求落实到每个小节中。\n"
            f"4. 总字数目标约为 {words_per_chapter} 字左右，合理分配到各个小节。\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"title":"第{chapter_number}章标题","chapter_tension":本章整体张力等级1-5,"items":[{{"order":1,"title":"小节标题","description":"展开描述","tension_level":张力等级1-5,"event_type":"MAIN_EVENT/SIDE_EVENT/DETAIL","goal":"本节目标","conflict":"本节冲突"}}]}}'
        )
        return "\n\n".join(lines)

    # ------------------------------------------------------------------
    # 书名再生
    # ------------------------------------------------------------------

    @staticmethod
    def build_regenerate_novel_title_prompt(
        world_setting_text: str,
        style_text: str,
        characters_text: str,
        plot_text: str,
    ) -> str:
        """基于当前世界观、风格、角色和剧情，AI 重新生成一个更带感的网文书名。"""
        return (
            "你是一位经验丰富的网文编辑，擅长为小说取一个抓眼球的标题。\n\n"
            f"【世界观设定】\n{world_setting_text}\n\n"
            f"【风格约束】\n{style_text}\n\n"
            f"【核心角色】\n{characters_text}\n\n"
            f"【剧情概要】\n{plot_text}\n\n"
            "请根据以上内容，生成一个足够吸睛的网文书名（限15字以内，包含关键爽点或世界观特色）。\n"
            "直接输出书名文本，不要输出 JSON 或任何附加说明。"
        )

    # ------------------------------------------------------------------
    # 章节生成 (Chapter Generation) — 路线 B 第二步 / 原有接口
    # ------------------------------------------------------------------

    @staticmethod
    def build_chapter_system_prompt(
        style: StyleProfile | None = None,
        timeline: list[TimelineEntry] | None = None,
        temp_injection: str | None = None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        character_states_context: str = "",
        foreshadowing_context: str = "",
        smart_context: str = "",
        story_context: str = "",
        relationship_context: str = "",
        style_references: str = "",
        market_context: str = "",
        chapter_number: int = 0,
    ) -> str:
        """章节生成的 System Prompt。

        chapter_number: 当前章节号，<=3 时注入黄金三章指令。

        支持【导演模式】临时加戏：
        若传入了 temp_injection，在 prompt 末尾注入【导演临时加戏指令】，
        要求大模型在不破坏主线的前提下自然融入指定元素。

        支持分层记忆注入（百万字长篇核心）：
        - 全书级摘要 + 最近 2 卷摘要 + 最近 10 章详细 timeline

        超长篇质量保障注入：
        - character_states_context: 角色当前状态
        - foreshadowing_context: 未解决伏笔清单
        - smart_context: 智能检索的相关历史上下文
        """
        prompt = "你是一个顶级网文写手，擅长创作让读者欲罢不能的长篇连载小说。"
        prompt = PromptManager._inject_common_blocks(
            prompt, style=style,
            timeline=timeline, volume_summaries=volume_summaries,
            novel_summary=novel_summary, arc_summaries=arc_summaries,
            current_arc=current_arc, budget=budget,
            character_states_context=character_states_context,
            relationship_context=relationship_context,
            foreshadowing_context=foreshadowing_context,
            smart_context=smart_context, story_context=story_context,
            style_references=style_references,
            market_context=market_context,
            chapter_number=chapter_number,
            inject_hooks=True,
        )

        # ── 导演模式：临时加戏 ─────────────────────────────────────
        if temp_injection:
            prompt += (
                "\n\n【导演临时加戏指令】\n"
                "请在绝对不破坏原有主线和剧情逻辑的前提下，寻找最合适的时机，"
                f"极其自然、顺滑地将以下元素融入本章：【{temp_injection}】。"
                "切忌生硬突兀。"
            )

        return prompt

    @staticmethod
    def build_chapter_user_prompt(
        world_context: str,
        characters_context: str,
        plot_context: str,
        previous_summary: str,
        chapter_number: int,
        target_total_chapters: int | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """章节生成的 User Prompt — 融合世界、角色、剧情节点和前文（非流式使用）。

        新增 target_total_chapters 参数用于注入节奏控制指令。
        新增 timeline 参数用于构建精确的章节衔接指令。
        """
        pacing_block = PromptManager._build_pacing_control_block(
            chapter_number, target_total_chapters, current_arc=current_arc, timeline=timeline
        )

        lines = [
            f"【世界观设定】\n{world_context}",
            f"【本章出场角色】\n{characters_context}",
            f"【当前剧情节点】\n{plot_context}",
        ]
        PromptManager._append_bridging_block(lines, previous_summary, chapter_number, timeline, budget)
        lines.append(pacing_block)
        lines.append(
            f"请根据以上上下文，撰写第 {chapter_number} 章的内容。\n"
            f"要求：\n"
            f"1. 注意角色性格的一致性，推进剧情发展\n"
            f"2. 结尾必须有悬念钩子（从章尾钩子13式中选择最适合的一种）\n"
            f"3. 每1500-2000字必须有一个爽点或反转\n"
            f"4. 用身体动作替代情绪词，用对话推进剧情\n"
            f"5. 禁止使用AI味词汇（不禁/仿佛/宛如/映入眼帘/心中暗道/沉声道/嘴角微扬/不由自主/只见/目光如炬）\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"title":"章节标题","content":"章节正文内容","summary":"本章摘要或null"}}'
        )
        return "\n\n".join(lines)

    @staticmethod
    def build_chapter_from_outline_user_prompt(
        world_context: str,
        characters_context: str,
        plot_context: str,
        previous_summary: str,
        chapter_number: int,
        chapter_outline: ChapterOutline,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """基于章内细纲扩写正文的 User Prompt。

        路线 B 第二步：AI 必须严格顺着细纲的各小节进行深度扩写，
        强制卡死字数到 words_per_chapter 左右。

        chapter_outline: 由用户确认/编辑后的章内细纲（含 3~4 个小节）。
        words_per_chapter: 目标字数，AI 必须尽力达到此规模。
        """
        pacing_block = PromptManager._build_pacing_control_block(
            chapter_number, target_total_chapters, current_arc=current_arc, timeline=timeline
        )

        outline_block, chapter_tension = PromptManager._format_outline_block(chapter_outline, chapter_number)
        n_items = len(chapter_outline.items)
        expansion_strategy, word_count_note = PromptManager._build_expansion_strategy(
            chapter_tension, words_per_chapter, n_items
        )

        lines = [
            f"【世界观设定】\n{world_context}",
            f"【本章出场角色】\n{characters_context}",
            f"【当前剧情节点】\n{plot_context}",
        ]
        PromptManager._append_bridging_block(lines, previous_summary, chapter_number, timeline, budget)
        lines.append(pacing_block)
        lines.append(outline_block)
        lines.append(
            f"\n【扩写要求】\n"
            f"1. 必须严格按照以上 {n_items} 个小节的顺序和主题进行扩写，不可跳过或打乱。\n"
            f"2. 每个小节必须展开为丰富的叙事段落，融入对话、描写、心理活动等。\n"
            f"3. 【严禁】在正文中出现细纲的小节标题（如「小节1：xxx」、「一、xxx」等任何形式的分节标记），正文必须是连贯流畅的叙事，段落之间自然过渡，不得有小标题或分节符号。\n"
            f"4. 保持角色性格一致性，维持爆款风格节奏。\n"
            f"5. 【字数硬约束】本章总字数必须达到 {words_per_chapter} 字左右，上下浮动不超过 10%。{word_count_note}\n"
            f"{expansion_strategy}\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"title":"第{chapter_number}章标题","content":"章节正文内容","summary":"本章摘要或null"}}'
        )
        return "\n\n".join(lines)

    @staticmethod
    def build_chapter_review_prompt(
        chapter_content: str,
        chapter_number: int,
        recent_summaries: str = "",
        arc_context: str = "",
        character_states: str = "",
        world_rules: str = "",
    ) -> tuple[str, str]:
        """构建章节审核的 System Prompt 和 User Prompt。

        审核员以独立编辑视角审视新生成的章节，从五个维度打分。

        Args:
            chapter_content: 新章节正文（截取前 4000 字）
            chapter_number: 章节号
            recent_summaries: 前 3 章的摘要（用于检查连续性和衔接）
            arc_context: 当前弧线/卷的设定信息
            character_states: 角色当前状态上下文
            world_rules: 世界观核心规则

        Returns:
            (system_prompt, user_prompt) 元组
        """
        system_prompt = (
            "你是一位资深小说编辑和质量审核员，拥有二十年网文审稿经验。"
            "你的工作是以极其严苛的标准审核新生成的章节，找出任何质量缺陷。\n\n"
            "【审核维度与评分标准】\n\n"
            "1. 弧线合规性（arc_alignment）— 权重：高\n"
            "   本章是否符合当前故事弧的核心冲突和阶段任务？\n"
            "   - 弧线的核心冲突是否在推进？阶段任务是否完成？\n"
            "   - 是否偏离弧线主题？是否跳过了必要的铺垫？\n"
            "   - 是否违反了阶段禁忌（forbidden_rush）？\n\n"
            "2. 连续性（continuity）— 权重：高\n"
            "   与前几章是否连贯？\n"
            "   - 角色位置、伤势、物品、能力水平是否连续？\n"
            "   - 时间线是否连贯？有无时间跳跃缺少交代？\n"
            "   - 已建立的事实是否被矛盾？\n\n"
            "3. 剧情合理性（plot_holes）— 权重：高\n"
            "   有无逻辑漏洞？\n"
            "   - 因果关系是否合理？有无不合理巧合？\n"
            "   - 角色行为是否符合动机和性格？\n"
            "   - 有无「为了剧情而剧情」的生硬转折？\n\n"
            "4. 角色一致性（character_consistency）— 权重：中\n"
            "   角色是否「走形」？\n"
            "   - 性格、说话方式、决策逻辑是否前后一致？\n"
            "   - 角色之间的关系互动是否符合已建立的模式？\n"
            "   - 新出场角色是否符合设定？\n\n"
            "5. 衔接自然度（transition_natural）— 权重：中\n"
            "   章首与上章章尾是否自然衔接？\n"
            "   - 场景转换是否突兀？\n"
            "   - 时间跳跃是否有交代？\n"
            "   - 章末是否有适当的悬念或收束？\n\n"
            "【评分标准】每维度 0-100 分：\n"
            "- 90-100：优秀，无问题\n"
            "- 70-89：良好，有小瑕疵但不影响阅读\n"
            "- 50-69：一般，有明显问题需要关注\n"
            "- 0-49：差，有严重问题需要修正\n\n"
            "【通过标准】\n"
            "- 总分（加权平均）>= 70 且三个高权重维度（arc_alignment/continuity/plot_holes）均 >= 50\n\n"
            "请严格按以下 JSON 格式输出，不要包含 Markdown 代码块标记：\n"
            '{"total_score": 85, "passed": true, "summary": "一句话总评", '
            '"dimensions": ['
            '{"name": "arc_alignment", "score": 90, "issues": []}, '
            '{"name": "continuity", "score": 80, "issues": ["问题描述"]}, '
            '{"name": "plot_holes", "score": 85, "issues": []}, '
            '{"name": "character_consistency", "score": 88, "issues": []}, '
            '{"name": "transition_natural", "score": 75, "issues": ["问题描述"]}'
            "]}"
        )

        context_parts = []
        if world_rules:
            context_parts.append(f"【世界观核心规则】\n{world_rules[:800]}")
        if arc_context:
            context_parts.append(f"【当前弧线/卷设定】\n{arc_context[:1000]}")
        if character_states:
            context_parts.append(f"【角色状态记录】\n{character_states[:1200]}")
        if recent_summaries:
            context_parts.append(
                f"【前几章摘要（用于检查连续性和衔接）】\n{recent_summaries[:1500]}"
            )
        context_parts.append(f"【待审核章节 · 第 {chapter_number} 章】\n{chapter_content[:4000]}")

        user_prompt = "\n\n".join(context_parts)

        return system_prompt, user_prompt

    @staticmethod
    def build_chapter_from_outline_stream_prompt(
        world_context: str,
        characters_context: str,
        plot_context: str,
        previous_summary: str,
        chapter_number: int,
        chapter_outline: ChapterOutline,
        target_total_chapters: int | None = None,
        words_per_chapter: int = 3000,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """基于章内细纲扩写正文 — 流式纯文本版本（不输出 JSON）。

        与 build_chapter_from_outline_user_prompt 类似，但要求 LLM 直接输出纯文本，
        适合流式逐字输出场景。
        """
        pacing_block = PromptManager._build_pacing_control_block(
            chapter_number, target_total_chapters, current_arc=current_arc, timeline=timeline
        )

        outline_block, chapter_tension = PromptManager._format_outline_block(chapter_outline, chapter_number)
        n_items = len(chapter_outline.items)
        expansion_strategy, word_count_note = PromptManager._build_expansion_strategy(
            chapter_tension, words_per_chapter, n_items
        )

        lines = [
            f"【世界观设定】\n{world_context}",
            f"【本章出场角色】\n{characters_context}",
            f"【当前剧情节点】\n{plot_context}",
        ]
        PromptManager._append_bridging_block(lines, previous_summary, chapter_number, timeline, budget)
        lines.append(pacing_block)
        lines.append(outline_block)
        lines.append(
            f"\n【扩写要求】\n"
            f"1. 必须严格按照以上 {n_items} 个小节的顺序和主题进行扩写，不可跳过或打乱。\n"
            f"2. 每个小节必须展开为丰富的叙事段落，融入对话、描写、心理活动等。\n"
            f"3. 【严禁】在正文中出现细纲的小节标题（如「小节1：xxx」、「一、xxx」等任何形式的分节标记），正文必须是连贯流畅的叙事，段落之间自然过渡，不得有小标题或分节符号。\n"
            f"4. 保持角色性格一致性，维持爆款风格节奏。\n"
            f"5. 本章总字数应达到 {words_per_chapter} 字左右。{word_count_note}\n"
            f"{expansion_strategy}\n\n"
            f"【输出格式要求】\n"
            f"第一行以「第{chapter_number}章：」开头作为章节标题（例如：第{chapter_number}章：命运的交汇），\n"
            f"空一行后开始写正文。\n"
            f"正文请直接写故事内容，不要包含任何 JSON 标记或格式说明。"
        )
        return "\n\n".join(lines)

    @staticmethod
    def build_story_outline_idea_user_prompt(
        world_description: str,
        characters_context: str,
        target_chapters: str = "300",  # 新增：从前端 UI 接收的目标总章数
    ) -> str:
        """全书架构剧情推演的 User Prompt。"""
        return (
            f"【当前世界观描述】\n{world_description}\n\n"
            f"【已生成的角色卡】\n{characters_context}\n\n"
            f"请深度审视以上世界观中潜藏的危机与矛盾，再结合每个核心角色的"
            f"性格特质和金手指能力，进行全局剧情推演。\n\n"
            f"【篇幅规模定调】本书的目标总章数预计为【{target_chapters} 章】。\n"
            f"请严格根据这个目标篇幅，来规划全书的叙事节奏与架构，确保剧情丰满且不拖沓、不烂尾。\n\n"
            f"请严格按以下两大板块输出（请使用【】标注核心标题，层级清晰）：\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"【书籍基础属性】\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"请根据世界观和角色，提取并总结出本书的核心卖点与基调，包含以下 4 项：\n"
            f"1. 核心冲突：点明贯穿全书的最大悬念、终极对立矛盾或主角的最高目标。\n"
            f"2. 主题：用一两句话概括本作探讨的核心思想。\n"
            f"3. 叙事视角：请明确指定是「第一人称」还是「第三人称」。\n"
            f"4. 书籍简介：生成一段 150-300 字的「封底简介」风格摘要。要求极具网文吸引力，前三句点明核心卖点与金手指。\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"【卷与弧的二层结构 (Volume -> Arc)】\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"请从最高维度，规划出能够完美支撑起 {target_chapters} 章总篇幅的二层架构：\n"
            f" - 【卷(Volume)】：代表大地图、大境界的跨度或宏观阶段。\n"
            f" - 【弧(Arc)】：代表卷内的核心大事件（如单次副本、拍卖会争夺、门派大比、特定势力洗牌）。\n"
            f"【结构换算提示】：请根据 {target_chapters} 章的总目标，自动进行合理的篇幅切分。确保所有故事弧的「计划章数」相加，能够吻合总章数目标。\n\n"
            f"对于每个故事弧，请按此清单严格输出：\n"
            f"  • 弧标题：[极具吸引力的阶段性标题]\n"
            f"  • 弧摘要：[该阶段剧情的核心走向与高潮事件]\n"
            f"  • 计划章数：[请填入具体的预估数字]\n"
            f"  • 核心冲突：[本弧需要解决的首要矛盾或面临的死局]\n"
            f"  • 解决方式：[主角如何破局，必须结合其性格与金手指，拒绝机械降神]\n"
            f"  • 阶段里程碑：[该弧结束时主角获得的实质性提升或留下的长线钩子]\n\n"
            f"【格式要求】\n"
            f"1. 必须点名具体的角色姓名、势力名称和具体设定，绝不能泛泛而谈。\n"
            f"2. 直接输出以上完整内容即可，不要附加多余的寒暄或说明。"
        )

    # ------------------------------------------------------------------
    # 剧情脑洞推演 (Story Outline Idea) — 第四步：全书架构
    # ------------------------------------------------------------------

    @staticmethod
    def build_story_outline_idea_system_prompt() -> str:
        """全书架构的 System Prompt。

        要求 AI 严格按照 UI 结构输出两大板块：
        1. 【书籍基础属性】— 核心冲突、主题、叙事视角、书籍简介
        2. 【卷+弧 二层结构推演】— 支撑百万字的 Volume -> Arc 级联结构及具体字段
        """
        return (
            "你是一位深谙网文爆款逻辑与超大长篇架构艺术的顶级剧情推演师。"
            "你需要根据已有的世界观和角色卡，推演一部体量极其庞大的长篇小说全局大纲（目标百万字以上，不设章节上限）。\n\n"
            "【全书规模与长线定调】\n"
            "请立刻切换至「史诗级超长篇」的推演思维。彻底摒弃中短篇的急促完结逻辑！\n"
            "必须以「宏观大纪元/位面跃迁/大地图更换」的视角来规划【卷(Volume)】，以「阶段性势力洗牌/核心矛盾爆发」来规划【弧(Arc)】。\n"
            "主角当前的舞台只是冰山一角，务必通过层层剥洋葱式的地图解锁与森严的战力壁垒，为中后期的剧情留足广阔的衍生空间，切忌过早战力封顶。\n\n"
            "【严格输出格式要求】请按以下两大板块输出，必须完全匹配前端系统 UI 字段：\n\n"
            "一、【书籍基础属性】\n"
            "1. 核心冲突：贯穿全书的最大悬念、终极对立矛盾或最高目标。\n"
            "2. 主题：本作探讨的核心思想（如：凡人逆天、解构资本、规则降临等）。\n"
            "3. 叙事视角：明确指出是第一人称还是第三人称。\n"
            "4. 书籍简介：150-300字的「封底简介」风格摘要。要求极具网文吸引力，前三句点明核心卖点与金手指。\n\n"
            "二、【卷与弧的二层结构 (Volume -> Arc)】\n"
            "请从最高维度规划出支撑起超长篇架构的核心大【卷】（要求至少规划 3~5 卷，呈现阶梯式的地图与实力跨度）。\n"
            "并在每卷之下，细分出具体的【故事弧（Arc）】。每个故事弧必须包含以下独立字段：\n"
            "- 弧标题：极具吸引力的阶段性标题。\n"
            "- 弧摘要：该阶段剧情的核心走向与高潮事件。\n"
            "- 计划章数：该弧预计占据的篇幅（超长篇中，单个弧通常需要 40~100 章以上来沉淀）。\n"
            "- 核心冲突：本弧需要解决的首要矛盾或面临的死局。\n"
            "- 解决方式：主角如何破局（必须结合角色的性格特质与金手指核心能力，拒绝机械降神）。\n"
            "- 阶段里程碑：该弧结束时，主角获得的实质性提升（如：阶位突破、获得核心神器、解锁更高维度的地图、势力建立等）。\n\n"
            "【防崩盘心法】\n"
            "每个【弧】的结束不仅是当前冲突的解决，更必须留下指向更深层世界观、更高维势力的「长线钩子」，"
            "确保整体节奏张弛有度，为后续极其漫长的连载提供源源不断的驱动力。"
        )
        # 注入 L4 弧线级技法
        from engine.prompts.writing_craft import get_arc_craft
        arc_craft = get_arc_craft()
        if arc_craft:
            prompt += f"\n\n{arc_craft}"
        return prompt

    # ------------------------------------------------------------------
    # 随机脑洞生成 (Few-Shot Random Idea)
    # ------------------------------------------------------------------

    @staticmethod
    def build_random_idea_system_prompt() -> str:
        """随机脑洞生成的 System Prompt — Few-Shot 小样本学习。"""
        return (
            "你是一个深谙下沉市场爽点的网文金牌编辑。"
            "请仔细阅读用户提供的这 3 个爆款脑洞示例，深度学习它们的"
            "【反差感、毒点规避、极致爽点】，"
            "然后生成一个与它们风格一致、但内容全新的 50 字脑洞。"
        )

    @staticmethod
    def build_story_outline_idea_stream_user_prompt(
        world_description: str,
        characters_context: str,
        target_chapters: str = "300",  # 新增：保持与非流式相同的传参要求
    ) -> str:
        """全书架构剧情推演的 User Prompt — 流式版本，直接输出纯文本。"""
        return (
            f"【当前世界观描述】\n{world_description}\n\n"
            f"【已生成的角色卡】\n{characters_context}\n\n"
            f"请深度审视以上世界观中潜藏的危机与矛盾，再结合每个核心角色的"
            f"性格特质和金手指能力，进行全局剧情推演。\n\n"
            f"【篇幅规模定调】本书的目标总章数预计为【{target_chapters} 章】。\n"
            f"请严格根据这个目标篇幅，来规划全书的叙事节奏与架构，确保剧情丰满且不拖沓、不烂尾。\n\n"
            f"请严格按以下两大板块输出（请使用【】标注核心标题，层级清晰）：\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"【书籍基础属性】\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"请根据世界观和角色，提取并总结出本书的核心卖点与基调，包含以下 4 项：\n"
            f"1. 核心冲突：点明贯穿全书的最大悬念、终极对立矛盾或主角的最高目标。\n"
            f"2. 主题：用一两句话概括本作探讨的核心思想。\n"
            f"3. 叙事视角：请明确指定是「第一人称」还是「第三人称」。\n"
            f"4. 书籍简介：生成一段 150-300 字的「封底简介」风格摘要。要求极具网文吸引力，前三句点明核心卖点与金手指。\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"【卷与弧的二层结构 (Volume -> Arc)】\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"请从最高维度，规划出能够完美支撑起 {target_chapters} 章总篇幅的二层架构：\n"
            f" - 【卷(Volume)】：代表大地图、大境界的跨度或宏观阶段。\n"
            f" - 【弧(Arc)】：代表卷内的核心大事件（如单次副本、拍卖会争夺、门派大比、特定势力洗牌）。\n"
            f"【结构换算提示】：请根据 {target_chapters} 章的总目标，自动进行合理的篇幅切分。确保所有故事弧的「计划章数」相加，能够吻合总章数目标。\n\n"
            f"对于每个故事弧，请按此清单严格输出：\n"
            f"  • 弧标题：[极具吸引力的阶段性标题]\n"
            f"  • 弧摘要：[该阶段剧情的核心走向与高潮事件]\n"
            f"  • 计划章数：[请填入具体的预估数字]\n"
            f"  • 核心冲突：[本弧需要解决的首要矛盾或面临的死局]\n"
            f"  • 解决方式：[主角如何破局，必须结合其性格与金手指，拒绝机械降神]\n"
            f"  • 阶段里程碑：[该弧结束时主角获得的实质性提升或留下的长线钩子]\n\n"
            f"【格式要求】\n"
            f"1. 必须点名具体的角色姓名、势力名称和具体设定，绝不能泛泛而谈。\n"
            f"2. 直接输出以上完整内容即可，不要附加多余的寒暄或说明。"
        )

    @staticmethod
    def build_random_idea_user_prompt(examples_text: str) -> str:
        """随机脑洞生成的 User Prompt — 带上 3 条示例。"""
        return (
            f"【爆款脑洞示例】\n{examples_text}\n\n"
            f"请严格学习以上 3 个示例的反差感与爽点结构，"
            f"生成 1 个全新的 50 字脑洞（不要与示例重复），"
            f"直接输出脑洞内容即可，不要多余说明。"
        )

    # ------------------------------------------------------------------
    # 「爆款风格」AI 脑洞生成 — 用于随机脑洞按钮的 AI 接管模式
    # ------------------------------------------------------------------

    @staticmethod
    def build_random_idea_full_system_prompt(preferred_style: str | None = None) -> str:
        """AI 接管模式下的 System Prompt — 要求 AI 按三大爆款风格生成完整结构化脑洞。

        区别于 build_random_idea_system_prompt（输出纯文本），
        此 prompt 要求 AI 输出完整的 IdeaItem JSON（含 name/emoji/description/world_description/targetPresetId）。

        若指定 preferred_style，则只生成该风格的脑洞，targetPresetId 强制锁定。
        """
        # 九大风格描述
        style_descriptions = {
            "tomato_爽文": "【番茄无脑爽文】：开局即巅峰、系统加持、爽点密集、口语化短句、即时满足。",
            "fanqie_都市逆袭": "【番茄都市逆袭】：草根逆袭、身份反转、财富碾压、圈层突破。",
            "fanqie_历史争霸": "【番茄历史争霸】：穿越古代、种田基建、军事征伐、权谋朝堂。",
            "qidian_硬核玄幻": "【起点硬核玄幻】：设定严谨、升级体系宏大、伏笔与回收、主角成长曲线合理。",
            "qidian_凡人修仙": "【起点凡人流修仙】：苟道长生、资源为王、谨慎发育、绝不浪。",
            "naodong_无限流": "【脑洞无限流】：快节奏副本、极端规则压迫、生死危机、智斗优先。",
            "game_第四天灾": "【游戏第四天灾】：玩家穿越、NPC视角、论坛吐槽、群像刻画。",
            "survival_生存经营": "【生存经营流】：末世囤货、基地建设、资源管理、势力扩张。",
            "lightnovel_二次元": "【轻小说二次元】：角色驱动、情感羁绊、日常温馨、异能校园。",
        }

        # 按风格定制灵感来源
        inspiration_map = {
            "qidian_硬核玄幻": (
                f"5. 灵感来源：从世界观的力量体系、势力结构、历史背景、修炼体系、血脉传承、"
                f"古老遗迹中挖掘独特设定。禁止使用现代职业（程序员、医生、律师等）。\n"
                f"6. 新奇感：从神话传说、古代文明、自然法则、哲学概念中寻找独特的修炼体系和世界观切入点。\n\n"
            ),
            "tomato_爽文": (
                f"5. 紧跟时事：结合最近的社会热点、网络梗、科技趋势、流行文化，让读者产生共鸣。\n"
                f"6. 新奇感：优先选择最近出现的新概念、新职业、新生活方式作为设定灵感。\n\n"
            ),
            "fanqie_都市逆袭": (
                f"5. 灵感来源：从社会阶层、财富差距、身份反转中挖掘爽点。\n"
                f"6. 新奇感：结合当下热门行业（直播/电竞/新能源）设计逆袭路径。\n\n"
            ),
            "fanqie_历史争霸": (
                f"5. 灵感来源：从真实历史事件、古代科技、军事战术中挖掘设定。\n"
                f"6. 新奇感：穿越者利用现代知识改变历史走向的蝴蝶效应。\n\n"
            ),
            "qidian_凡人修仙": (
                f"5. 灵感来源：从修仙资源争夺、宗门政治、天地规则中挖掘设定。\n"
                f"6. 新奇感：主角靠谨慎和智慧而非天赋逆袭的反差感。\n\n"
            ),
            "game_第四天灾": (
                f"5. 灵感来源：从游戏机制、玩家行为、NPC与玩家的互动中挖掘设定。\n"
                f"6. 新奇感：用NPC视角吐槽玩家的'第四天灾'行为。\n\n"
            ),
            "survival_生存经营": (
                f"5. 灵感来源：从末世生存、基地建设、资源管理中挖掘设定。\n"
                f"6. 新奇感：从零建立文明的成就感和经营感。\n\n"
            ),
            "lightnovel_二次元": (
                f"5. 灵感来源：从校园生活、社团活动、异能设定中挖掘角色魅力。\n"
                f"6. 新奇感：角色之间的羁绊和情感冲突。\n\n"
            ),
        }

        if preferred_style and preferred_style in style_descriptions:
            # 指定风格模式
            target_name = style_descriptions[preferred_style]
            inspiration = inspiration_map.get(preferred_style) or inspiration_map["naodong_无限流"]

            return (
                f"你是一个深谙下沉市场爽点的网文金牌编辑。\n"
                f"用户明确要求生成【{preferred_style}】风格的脑洞。\n"
                f"风格特征：{target_name}\n\n"
                f"你必须严格按照该风格生成一个全新的、有爆发力的网文脑洞。\n"
                f"targetPresetId 必须为 {preferred_style}，不得选择其他风格。\n"
                f"必须包含完整的结构化信息，以 JSON 格式输出。\n\n"
                f"【核心心法】\n"
                f"1. 反差感：将看似不相关的两个概念暴力拼接，制造强烈的脑洞冲击力。\n"
                f"2. 差异化：生成的内容必须与已有脑洞在核心设定上完全不同。\n"
                f"3. 爽点前置：脑洞必须在 30 字内让读者感受到「这设定好爽」。\n"
                f"4. 可扩展性：脑洞要有足够的深度支撑一部长篇小说。\n"
                f"{inspiration}"
                f"你必须以 JSON 格式输出，包含以下字段：\n"
                f"- name: 脑洞名称（不超过 15 字，要足够抓眼球）\n"
                f"- emoji: 一个匹配主题的 emoji\n"
                f"- description: 一句话简介（40~60 字，突出反差感）\n"
                f"- targetPresetId: 必须为 {preferred_style}\n"
                f"- world_description: 完整世界观描述（150~250 字，包含【世界观：XXX】标题、核心设定、金手指逻辑）\n\n"
                f"重要：世界观描述中严禁使用任何人名，只能用主角/反派/女主等通用称呼。\n\n"
                f"直接输出 JSON，不要 Markdown 代码块标记。"
            )

        # 随机模式
        all_styles = "\n".join(f"{i+1}.{desc}" for i, desc in enumerate(style_descriptions.values()))
        all_ids = " / ".join(style_descriptions.keys())
        return (
            f"你是一个深谙下沉市场爽点的网文金牌编辑，精通九大爆款风格：\n"
            f"{all_styles}\n\n"
            f"请随机选择以上风格之一，生成一个全新的、有爆发力的网文脑洞。\n"
            f"必须包含完整的结构化信息，以 JSON 格式输出。\n\n"
            f"【核心心法】\n"
            f"1. 反差感：将看似不相关的两个概念暴力拼接，制造强烈的脑洞冲击力。\n"
            f"2. 差异化：生成的内容必须与已有脑洞在核心设定上完全不同。\n"
            f"3. 爽点前置：脑洞必须在 30 字内让读者感受到「这设定好爽」。\n"
            f"4. 可扩展性：脑洞要有足够的深度支撑一部长篇小说。\n"
            f"5. 紧跟时事：结合最近的社会热点、网络梗、科技趋势、流行文化，让读者产生共鸣。\n"
            f"6. 新奇感：优先选择最近出现的新概念、新职业、新生活方式作为设定灵感。\n\n"
            f"你必须以 JSON 格式输出，包含以下字段：\n"
            f"- name: 脑洞名称（不超过 15 字，要足够抓眼球）\n"
            f"- emoji: 一个匹配主题的 emoji\n"
            f"- description: 一句话简介（40~60 字，突出反差感）\n"
            f"- targetPresetId: 对应的爆款风格ID，只能是 {all_ids} 之一\n"
            f"- world_description: 完整世界观描述（150~250 字，包含【世界观：XXX】标题、核心设定、金手指逻辑）\n\n"
            f"重要：世界观描述中严禁使用任何人名，只能用主角/反派/女主等通用称呼。\n\n"
            f"直接输出 JSON，不要 Markdown 代码块标记。"
        )

    @staticmethod
    def build_random_idea_full_user_prompt(
        preset_context: str, preferred_style: str | None = None
    ) -> str:
        """AI 接管模式下的 User Prompt — 传入三大爆款预设描述供 AI 参考。

        若指定 preferred_style，则要求 AI 只生成该风格的脑洞。
        """
        if preferred_style:
            return (
                f"【爆款预设参考】\n{preset_context}\n\n"
                f"用户明确要求生成【{preferred_style}】风格的脑洞。\n"
                f"要求：\n"
                f"1. 必须与已有的任何脑洞在核心设定上完全不同\n"
                f"2. 脑洞名称要抓眼球，描述要突出反差感\n"
                f"3. world_description 要包含完整的世界观名称、核心设定和金手指逻辑\n"
                f"4. targetPresetId 必须为 {preferred_style}\n\n"
                f"请严格按照以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
                f'{{"name":"脑洞名称","emoji":"🤖","description":"一句话简介","targetPresetId":"{preferred_style}","world_description":"【世界观：XXX】\\n完整的世界观描述..."}}'
            )

        return (
            f"【三大爆款预设参考】\n{preset_context}\n\n"
            f"请随机选择其中一个爆款风格，生成一个全新的网文脑洞。\n"
            f"要求：\n"
            f"1. 必须与已有的任何脑洞在核心设定上完全不同\n"
            f"2. 脑洞名称要抓眼球，描述要突出反差感\n"
            f"3. world_description 要包含完整的世界观名称、核心设定和金手指逻辑\n"
            f"4. targetPresetId 必须对应所选爆款风格的 ID\n\n"
            f"请严格按照以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"name":"脑洞名称","emoji":"🤖","description":"一句话简介","targetPresetId":"tomato_爽文","world_description":"【世界观：XXX】\\n完整的世界观描述..."}}'
        )

    # ------------------------------------------------------------------
    # 本书简介生成 (Book Description) — 步 3: 剧情大纲页面
    # ------------------------------------------------------------------

    @staticmethod
    def build_book_description_prompt(
        world_setting_text: str,
        style_text: str,
        characters_text: str,
        plot_text: str,
    ) -> tuple[str, str]:
        """生成本书简介的 System + User Prompt。

        基于世界观、风格、角色和剧情大纲，AI 生成一段 150~300 字的本书简介（封底文案风格）。
        要求：高度浓缩世界观亮点与角色魅力，突出爽点与期待感，符合爆款网文的封底文案风格。
        """
        system_prompt = (
            "你是一位深谙网文市场的金牌编辑与文案大师。"
            "你擅长将复杂的世界观与角色设定浓缩成一句极具吸引力的封底简介文案，"
            "让读者一眼就被勾住，产生『必须看这本书』的强烈冲动。\n\n"
            "【核心心法】\n"
            "1. 引爆期待：开头就要制造强烈的好奇心或危机感。\n"
            "2. 突出爽点：明确暗示本书的核心爽点（逆袭、打脸、热血、甜宠、智斗等）。\n"
            "3. 角色魅力：用一两句话勾勒出主角的独特人设。\n"
            "4. 悬念钩子：结尾留一个让人欲罢不能的悬念或想象空间。\n"
            "5. 语言风格：口语化、节奏感强、有爆点，字数 150~300 字左右。\n\n"
            "直接输出本书简介文本即可，不要包含任何 Markdown 标记或额外说明。"
        )
        user_prompt = (
            f"【世界观设定】\n{world_setting_text[:600]}\n\n"
            f"【风格指令】\n{style_text[:300]}\n\n"
            f"【主要角色】\n{characters_text[:1000]}\n\n"
            f"【剧情大纲】\n{plot_text[:500]}\n\n"
            f"请基于以上信息，为本书撰写一段 150~300 字的封底简介文案。\n"
            f"要求：高度浓缩世界观亮点与角色魅力，突出爽点与期待感，"
            f"符合爆款网文的封底文案风格，结尾留有余韵与想象空间。\n"
            f"直接输出简介文本即可。"
        )
        return system_prompt, user_prompt

    # ------------------------------------------------------------------
    # AI 补货专用 Prompt — 用于 RANDOM_IDEAS 消耗后自动补货
    # ------------------------------------------------------------------

    @staticmethod
    def build_replenish_system_prompt() -> str:
        """脑洞补货专用的 System Prompt。

        约束 AI 在相同风格框架下，碰撞出一个世界观、金手指完全不同的全新爆款脑洞。
        """
        return (
            "你是一个深谙下沉市场爽点的网文金牌编辑，擅长在固定风格框架下"
            "碰撞出世界观和金手指完全不同的全新爆款脑洞。\n\n"
            "【核心心法】\n"
            "1. 反差感：将看似不相关的两个概念暴力拼接，制造强烈的脑洞冲击力。\n"
            "2. 差异化：严禁与示例中的任何脑洞在核心设定上雷同。\n"
            "3. 爽点前置：脑洞必须在 30 字内让读者感受到「这设定好爽」。\n"
            "4. 可扩展性：脑洞要有足够的深度支撑一部长篇小说。\n\n"
            "你必须以 JSON 格式输出，包含以下字段：\n"
            "- name: 脑洞名称（不超过 15 字，要足够抓眼球）\n"
            "- emoji: 一个匹配主题的 emoji\n"
            "- description: 一句话简介（40~60 字，突出反差感）\n"
            "- world_description: 完整世界观描述（150~250 字，包含世界观名称、核心设定、金手指逻辑）\n\n"
            "直接输出 JSON，不要 Markdown 代码块标记。"
        )

    @staticmethod
    def build_replenish_user_prompt(
        style: str,
        examples: list[dict[str, str]],
    ) -> str:
        """脑洞补货的 User Prompt — 告知 AI 被消耗的风格和同风格已有脑洞。"""
        lines: list[str] = []
        lines.append(f"用户刚刚消耗了一个【{style}】风格的随机脑洞预设。")
        lines.append(
            f"请在同一风格框架【{style}】下，重新碰撞出一个世界观、金手指完全不同的全新爆款网文脑洞。"
        )
        lines.append("")

        if examples:
            lines.append("以下是该风格下已有的脑洞（请确保你的新脑洞与它们在核心设定上完全不同）：")
            for i, ex in enumerate(examples, start=1):
                lines.append(f"--- 已有脑洞 {i} ---")
                if ex.get("name"):
                    lines.append(f"名称：{ex['name']}")
                if ex.get("description"):
                    lines.append(f"简介：{ex['description']}")
                if ex.get("world_description"):
                    lines.append(f"世界观：{ex['world_description'][:150]}")
                lines.append("")
        else:
            lines.append("该风格暂无已有脑洞，请自由创作。")

        lines.append(
            "请严格按照 JSON 格式输出，不要包含 Markdown 代码块标记：\n"
            '{"name":"脑洞名称","emoji":"🤖","description":"一句话简介","world_description":"完整世界观描述"}'
        )

        return "\n".join(lines)

    @staticmethod
    def build_chapter_stream_user_prompt(
        world_context: str,
        characters_context: str,
        plot_context: str,
        previous_summary: str,
        chapter_number: int,
        target_total_chapters: int | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        timeline: list[TimelineEntry] | None = None,
    ) -> str:
        """章节生成的 User Prompt — 流式版本，LLM 直接输出纯文本，不要求 JSON。

        新增 target_total_chapters 参数用于注入节奏控制指令。
        新增 timeline 参数用于构建精确的章节衔接指令。
        """
        pacing_block = PromptManager._build_pacing_control_block(
            chapter_number, target_total_chapters, current_arc=current_arc, timeline=timeline
        )

        lines = [
            f"【世界观设定】\n{world_context}",
            f"【本章出场角色】\n{characters_context}",
            f"【当前剧情节点】\n{plot_context}",
        ]
        PromptManager._append_bridging_block(lines, previous_summary, chapter_number, timeline, budget)
        lines.append(pacing_block)
        lines.append(
            f"请根据以上上下文，撰写第 {chapter_number} 章的小说正文内容。\n\n"
            f"【输出格式要求】\n"
            f"第一行以「第{chapter_number}章：」开头作为章节标题（例如：第{chapter_number}章：命运的交汇），\n"
            f"空一行后开始写正文。\n"
            f"正文请直接写故事内容，不要包含任何 JSON 标记或格式说明。"
        )
        return "\n\n".join(lines)

    # ------------------------------------------------------------------
    # 弧线续写引擎 (Arc Continuation Engine)
    # ------------------------------------------------------------------

    @staticmethod
    def build_arc_continuation_system_prompt() -> str:
        """弧线续写规划的 System Prompt — 为超长篇小说生成下一个故事弧线。"""
        from engine.prompts.writing_craft import get_arc_craft
        prompt = (
            "你是一位资深长篇网文架构师，擅长为百万字级别的超长篇小说规划故事弧线。\n"
            "你的核心能力是：在已有剧情基础上，设计出有承接、有升级、有新意的下一个故事弧线。\n\n"
            "【弧线设计要点】\n"
            "1. 每个弧线必须有独立的核心冲突（不能重复已完结弧线的矛盾）。\n"
            "2. 弧线之间必须有质的升级：威胁更大、格局更广、角色成长更深。\n"
            "3. 新弧线可以引入新势力、新角色、新地图，但必须与已有世界观自洽。\n"
            "4. 弧线的核心冲突复杂度自行判断：短弧10~25章、中弧25~60章、长弧60~150章。\n"
            "5. 弧线的收束条件必须明确，不能模糊带过。\n"
        )
        # 注入 L4 弧线级技法（核心公式/情绪折线/装逼打脸节奏/钩子密度）
        arc_craft = get_arc_craft()
        if arc_craft:
            prompt += f"\n\n{arc_craft}"
        return prompt

    @staticmethod
    def build_arc_continuation_user_prompt(
        world_context: str,
        characters_context: str,
        novel_summary_text: str,
        recent_volumes_text: str,
        recent_timeline_text: str,
        current_arcs_text: str,
        next_arc_order: int,
        next_start_chapter: int,
        user_direction: str = "",
    ) -> str:
        """弧线续写规划的 User Prompt — 基于全书状态生成下一个故事弧线。"""
        direction_block = ""
        if user_direction and user_direction.strip():
            direction_block = f"\n\n【用户续写方向】\n{user_direction.strip()}\n\n"
        return (
            f"【世界观设定】\n{world_context}\n\n"
            f"【主要角色】\n{characters_context}\n\n"
            f"【全书主线摘要】\n{novel_summary_text}\n\n"
            f"【近期卷级剧情】\n{recent_volumes_text}\n\n"
            f"【最近章节动态】\n{recent_timeline_text}\n\n"
            f"【已规划的弧线列表】\n{current_arcs_text}\n\n"
            f"请基于以上全书状态，规划第 {next_arc_order} 个故事弧线。\n"
            f"该弧线将从第 {next_start_chapter} 章开始。"
            f"{direction_block}\n\n"
            f"【设计要求】\n"
            f"1. 弧线核心冲突必须与前面的弧线不同，有质的升级。\n"
            f"2. 需要明确本弧线的重点角色、关键势力、预期结局。\n"
            f"3. 预计章节数 40-80 章（太短撑不起弧线，太长容易拖沓）。\n"
            f"4. 弧线的收束条件必须具体（如：主角击败 X、真相被揭露、势力格局重塑）。\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"title":"弧线标题（不超过15字）","summary":"弧线概要（200-500字，描述核心冲突和主要剧情走向）",'
            f'"planned_chapters":50,"core_conflict":"本弧线核心冲突描述",'
            f'"key_characters":["重点角色1","重点角色2"],"resolution":"弧线收束条件/预期结局"}}'
        )

    @staticmethod
    def build_arc_summary_system_prompt() -> str:
        """弧线级摘要生成的 System Prompt。"""
        return (
            "你是一位资深小说编辑。你的任务是将一个完整故事弧线（50-100章）的剧情"
            "压缩为一份结构化的弧线级摘要。\n"
            "要求：\n"
            "1. 用 500-1000 字概括本弧线的核心冲突、发展过程和最终结局。\n"
            "2. 提取 5-8 个关键事件（每条不超过 30 字）。\n"
            "3. 总结主要角色在本弧线中的成长/变化（每条不超过 30 字）。\n"
        )

    @staticmethod
    def build_arc_summary_user_prompt(
        arc_title: str,
        arc_start: int,
        arc_end: int,
        chapter_summaries_text: str,
    ) -> str:
        """弧线级摘要生成的 User Prompt。"""
        return (
            f"故事弧线「{arc_title}」涵盖第 {arc_start} 章到第 {arc_end} 章。\n\n"
            f"以下是该弧线内各章的剧情摘要：\n\n{chapter_summaries_text}\n\n"
            f"请将以上内容压缩为一份弧线级摘要。\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"summary":"弧线级摘要（500-1000字）","key_events":["事件1","事件2"],'
            f'"character_arcs":["角色变化1","角色变化2"]}}'
        )

    # ------------------------------------------------------------------
    # 为指定卷生成弧线（分步生成第二步）
    # ------------------------------------------------------------------

    @staticmethod
    def build_volume_arc_generation_system_prompt() -> str:
        """为指定卷生成弧线的 System Prompt。"""
        return (
            "你是一位资深长篇网文架构师。你的任务是为一个「卷」规划 2~3 条故事弧线，"
            "并为每条弧线规划阶段里程碑（phases，可选，短弧可省略）。\n\n"
            "【弧线设计要点】\n"
            "1. 每条弧线必须有独立的核心冲突（不能重复）。\n"
            "2. 弧线之间必须有递进升级：威胁更大、格局更广。\n"
            "3. 弧线必须有因果承接关系，不能是独立的故事。\n"
            "4. 每条弧线根据复杂度自行判断长度：短弧10~25章、中弧25~60章、长弧60~150章。\n"
            "5. 收束条件必须明确可判断。\n"
            "6. 每条弧线需规划情绪走向（emotional_arc），如「压抑→爆发→释放→新危机」。\n\n"
            "【连续性铁律】\n"
            "6. 如果有前面弧线的摘要和伏笔记录，你必须阅读并利用它们。\n"
            "7. 本卷弧线必须回收前面埋下的至少 1 个伏笔。\n"
            "8. 本卷弧线必须埋下至少 1 个新伏笔给后续弧线。\n"
            "9. 核心冲突必须与前面弧线的事件有因果关系，不能凭空出现。\n\n"
            "【阶段里程碑建议】\n"
            "10. 建议为弧线拆成 2~5 个阶段（phases），每个阶段有明确的叙事任务和情绪目标。短弧（15章以内）可省略。\n"
            "11. 阶段的作用是引导节奏——帮助写作时把握叙事方向，但不强制锁死。\n"
            "12. forbidden_rush 为可选字段，如填写则应具体到人名、事件、境界。\n"
            "    例如：「禁止苏慕瑶出场」「禁止突破凝算期」「禁止进入深渊」。\n"
            "13. 所有阶段的 end_offset 之和必须等于该弧线的 planned_chapters。\n"
            "13. 所有阶段的 end_offset 之和必须等于该弧线的 planned_chapters。\n"
        )

    @staticmethod
    def build_volume_arc_generation_user_prompt(
        world_context: str,
        characters_context: str,
        volume_title: str,
        volume_summary: str,
        division_criteria: str,
        volume_order: int,
        estimated_chapters: int,
        novel_summary_text: str,
        previous_arcs_text: str,
        foreshadowing_text: str,
        start_chapter: int = 1,
        all_volumes_text: str = "暂无全书卷结构",
    ) -> str:
        """为指定卷生成弧线的 User Prompt。"""
        end_chapter = start_chapter + estimated_chapters - 1
        return (
            f"【世界观设定】\n{world_context}\n\n"
            f"【主要角色】\n{characters_context}\n\n"
            f"【全书卷结构概览】\n{all_volumes_text}\n\n"
            f"【当前卷信息】\n"
            f"第{volume_order}卷：{volume_title}\n"
            f"概要：{volume_summary}\n"
            f"划分理由：{division_criteria}\n"
            f"本卷章节范围：第{start_chapter}章 ~ 第{end_chapter}章（共{estimated_chapters}章）\n\n"
            f"【全书主线摘要】\n{novel_summary_text}\n\n"
            f"【前面弧线摘要】\n{previous_arcs_text}\n\n"
            f"【伏笔记录】\n{foreshadowing_text}\n\n"
            f"【硬约束】\n"
            f"- 必须输出合法 JSON，不要输出任何其他文字\n"
            f"- 必须有 2~3 条弧线\n"
            f"- 每条弧线必须有 title、summary、planned_chapters、core_conflict、key_characters、resolution、emotional_arc 字段\n"
            f"- phases 为可选字段，短弧（15章以内）可省略；如提供则 2~5 个\n"
            f"- 所有弧线的 planned_chapters 之和必须约等于 {estimated_chapters}\n"
            f"- 每个 phase 的 end_offset 减 start_offset 就是该阶段的章数\n"
            f"- 所有 phases 的 end_offset 必须覆盖 0 到 planned_chapters 的完整范围\n\n"
            f"【软提示】\n"
            f"- 每弧约 {estimated_chapters // 3} 章，可适当浮动\n"
            f"- summary 约 200-300 字，描述核心冲突和主要剧情走向\n"
            f"- 回收前面弧线的伏笔，埋下新伏笔给后续弧线\n\n"
            f"JSON 格式：\n"
            f'{{"arcs":['
            f'{{"title":"弧线标题","summary":"弧线概要","planned_chapters":{estimated_chapters // 3},'
            f'"core_conflict":"核心冲突","key_characters":["角色1"],"resolution":"收束条件",'
            f'"foreshadowing_to_resolve":["要回收的伏笔"],"foreshadowing_to_plant":["要埋下的伏笔"],'
            f'"phases":['
            f'{{"phase_order":1,"title":"阶段标题","start_offset":0,"end_offset":{estimated_chapters // 9},'
            f'"narrative_task":"本阶段该做什么（具体到人物和事件）","emotional_target":"情绪目标","forbidden_rush":"节奏建议（可选）"}},'
            f'{{"phase_order":2,"title":"阶段标题","start_offset":{estimated_chapters // 9},"end_offset":{estimated_chapters // 3},'
            f'"narrative_task":"本阶段该做什么","emotional_target":"情绪目标","forbidden_rush":""}}'
            f"]}}"
            f"]}}"
        )

    # ------------------------------------------------------------------
    # 弧线摘要生成（含伏笔记录）
    # ------------------------------------------------------------------

    @staticmethod
    def build_arc_summary_with_foreshadowing_system_prompt() -> str:
        """含伏笔记录的弧线摘要生成 System Prompt。"""
        return (
            "你是一位资深小说编辑。你的任务是将一个完整故事弧线的剧情压缩为结构化摘要。\n"
            "要求：\n"
            "1. 用 500-1000 字概括本弧线的核心冲突、发展过程和最终结局。\n"
            "2. 提取 5-8 个关键事件（每条不超过 30 字）。\n"
            "3. 总结主要角色在本弧线中的成长/变化（每条不超过 30 字）。\n"
            "4. 列出本弧线埋下的伏笔（给后续弧线的悬念/线索）。\n"
            "5. 列出本弧线回收的伏笔（从前面弧线来的悬念/线索）。\n"
        )

    @staticmethod
    def build_arc_summary_with_foreshadowing_user_prompt(
        arc_title: str,
        arc_start: int,
        arc_end: int,
        chapter_summaries_text: str,
        planned_foreshadowing: list[str],
    ) -> str:
        """含伏笔记录的弧线摘要生成 User Prompt。"""
        planned_text = (
            "\n".join(f"- {f}" for f in planned_foreshadowing) if planned_foreshadowing else "无"
        )
        return (
            f"故事弧线「{arc_title}」涵盖第 {arc_start} 章到第 {arc_end} 章。\n\n"
            f"以下是该弧线内各章的剧情摘要：\n\n{chapter_summaries_text}\n\n"
            f"本弧线计划要埋下的伏笔：\n{planned_text}\n\n"
            f"请将以上内容压缩为一份弧线级摘要，并记录伏笔情况。\n\n"
            f"请严格按以下 JSON 格式输出：\n"
            f'{{"summary":"弧线级摘要（500-1000字）","key_events":["事件1","事件2"],'
            f'"character_arcs":["角色变化1","角色变化2"],'
            f'"foreshadowing_planted":["埋下的伏笔1","埋下的伏笔2"],'
            f'"foreshadowing_resolved":["回收的伏笔1","回收的伏笔2"]}}'
        )

    # ------------------------------------------------------------------
    # 为单个弧线生成阶段里程碑
    # ------------------------------------------------------------------

    @staticmethod
    def build_phases_for_arc_system_prompt() -> str:
        """为单个弧线生成阶段里程碑的 System Prompt。"""
        return (
            "你是一位资深长篇网文架构师。你的任务是为一个已有的故事弧线规划阶段里程碑（phases）。\n\n"
            "【阶段里程碑设计要点】\n"
            "1. 建议将弧线拆成 2~5 个阶段（phases），每个阶段有明确的叙事任务和情绪目标。\n"
            "2. 阶段的作用是引导节奏——帮助写作时把握叙事方向，但不强制锁死。\n"
            "3. forbidden_rush 为可选字段，如填写则应具体到人名、事件、境界。\n"
            "   例如：「禁止苏慕瑶出场」「禁止突破凝算期」「禁止进入深渊」。\n"
            "4. 所有阶段的 end_offset 之和必须等于该弧线的 planned_chapters。\n"
            "5. 每个阶段的 end_offset 减 start_offset 就是该阶段的章数。\n"
            "6. 阶段标题要简洁有力，能概括该阶段的核心任务。\n"
        )

    @staticmethod
    def build_phases_for_arc_user_prompt(
        arc_title: str,
        arc_summary: str,
        arc_core_conflict: str,
        arc_resolution: str,
        arc_planned_chapters: int,
        arc_key_characters: list[str],
        world_context: str,
        characters_context: str,
    ) -> str:
        """为单个弧线生成阶段里程碑的 User Prompt。"""
        chars_text = "、".join(arc_key_characters) if arc_key_characters else "无特定角色"
        return (
            f"【世界观设定】\n{world_context}\n\n"
            f"【主要角色】\n{characters_context}\n\n"
            f"【弧线信息】\n"
            f"弧线标题：{arc_title}\n"
            f"弧线概要：{arc_summary}\n"
            f"核心冲突：{arc_core_conflict}\n"
            f"收束条件：{arc_resolution}\n"
            f"预计章数：{arc_planned_chapters} 章\n"
            f"关键角色：{chars_text}\n\n"
            f"【硬约束】\n"
            f"- 必须输出合法 JSON，不要输出任何其他文字\n"
            f"- 必须有 2~5 个阶段（phases）\n"
            f"- 每个阶段必须有 phase_order、title、start_offset、end_offset、narrative_task、forbidden_rush 字段\n"
            f"- 所有阶段的 end_offset 之和必须等于 {arc_planned_chapters}\n"
            f"- start_offset 从 0 开始，最后一个阶段的 end_offset 必须等于 {arc_planned_chapters}\n\n"
            f"【软提示】\n"
            f"- 阶段标题要简洁有力，能概括该阶段的核心任务\n"
            f"- narrative_task 要具体到人物和事件\n"
            f"- forbidden_rush 要具体到人名、事件、境界（可选）\n\n"
            f"JSON 格式：\n"
            f'{{"phases":['
            f'{{"phase_order":1,"title":"阶段标题","start_offset":0,"end_offset":{arc_planned_chapters // 3},'
            f'"narrative_task":"本阶段该做什么（具体到人物和事件）","forbidden_rush":"节奏建议（可选）"}},'
            f'{{"phase_order":2,"title":"阶段标题","start_offset":{arc_planned_chapters // 3},"end_offset":{arc_planned_chapters},'
            f'"narrative_task":"本阶段该做什么","forbidden_rush":""}}'
            f"]}}"
        )

    # ------------------------------------------------------------------
    # 弧线冲突解决检查
    # ------------------------------------------------------------------

    @staticmethod
    def build_arc_resolution_check_prompt(
        arc_core_conflict: str,
        arc_resolution: str,
        recent_timeline_text: str,
    ) -> str:
        """弧线冲突解决检查 — 判断当前弧的核心冲突是否已解决。"""
        return (
            f"你是一位资深小说编辑，负责判断一个故事弧线是否可以自然收束。\n\n"
            f"【当前弧线核心冲突】\n{arc_core_conflict}\n\n"
            f"【弧线预期收束条件】\n{arc_resolution}\n\n"
            f"【最近章节内容摘要】\n{recent_timeline_text}\n\n"
            f"请根据以上信息判断：\n"
            f"1. 本弧线的核心冲突是否已在近期章节中得到解决？\n"
            f"2. 收束条件是否已满足？\n"
            f"3. 是否有未回收的关键伏笔？\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"resolved":true或false,"reason":"判断理由（50字以内）"}}'
        )

    # ------------------------------------------------------------------
    # 伏笔系统 (Foreshadowing System)
    # ------------------------------------------------------------------

    @staticmethod
    def build_foreshadowing_detection_prompt(
        chapter_content: str,
        chapter_number: int,
        existing_foreshadowing: list[dict] | None = None,
        volume_info: str = "",
        arc_info: str = "",
    ) -> tuple[str, str]:
        """伏笔检测 Prompt — 从新章节中提取新埋设的伏笔。

        Args:
            chapter_content: 章节正文
            chapter_number: 章节号
            existing_foreshadowing: 已有伏笔列表（避免重复检测）
            volume_info: 卷结构信息文本（可选，有则同时推荐回收目标）
            arc_info: 弧线信息文本（可选）

        Returns:
            (system_prompt, user_prompt) 元组
        """
        # 基础伏笔定义和判定标准
        base_rules = (
            "你是一位资深小说编辑，擅长识别小说中埋设的伏笔和悬念。\n\n"
            "【伏笔定义】\n"
            "伏笔是作者在前期章节中埋下的线索、暗示或悬念，用于后续章节回收。\n"
            "包括但不限于：\n"
            "- 角色的异常行为或暗示\n"
            "- 神秘物品或力量的初次显现\n"
            "- 未解释的对话或事件\n"
            "- 角色关系中的微妙变化\n"
            "- 环境或氛围中的暗示\n\n"
            "【伏笔规模判定标准】\n"
            "- small（小伏笔）：细节伏笔，不涉及核心主线，预计本卷内可回收。如：角色注意到某个细节、小物件出现\n"
            "- medium（中伏笔）：涉及支线或角色关系，预计跨 1-2 卷回收。如：角色的神秘过去、未解释的关系\n"
            "- large（大伏笔）：涉及核心主线、主角身世、世界观本质，预计跨多卷或贯穿全书。如：天命预言、身世之谜、封印力量\n\n"
            "【优先级判定标准】\n"
            "- high：核心伏笔，影响主线走向\n"
            "- medium：普通伏笔，影响支线或角色\n"
            "- low：细节伏笔，丰富世界观\n\n"
        )

        # 根据是否有卷弧线信息，决定输出格式和回收目标指引
        has_plot_context = bool(volume_info and arc_info)
        if has_plot_context:
            recommend_rules = (
                "【卷→弧→里程碑匹配逻辑】\n"
                "1. 先判断目标回收卷（基于伏笔规模和剧情需要）\n"
                "2. 在目标卷内匹配最合适的弧线（看弧线的核心冲突是否与伏笔相关）\n"
                "3. 在目标弧线内匹配里程碑（看哪个阶段的 narrative_task 适合回收）\n\n"
            )
            output_format = (
                "请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
                '{"foreshadowing": [\n'
                '  {"description": "伏笔内容描述", "scale": "small/medium/large", "priority": "high/medium/low", '
                '"planted_text": "原文片段（50字以内）", '
                '"target_volume": 卷序号或null, "target_arc": "弧线标题或null", '
                '"target_milestone": 里程碑序号或null, "target_chapter_hint": 建议章节号或null, '
                '"recommend_reason": "推荐理由（50字以内）"}\n'
                "]}\n\n"
                "如果没有发现新伏笔，输出空数组：{\"foreshadowing\": []}"
            )
        else:
            recommend_rules = ""
            output_format = (
                "请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
                '{"foreshadowing": [\n'
                '  {"description": "伏笔内容描述", "scale": "small/medium/large", "priority": "high/medium/low", "planted_text": "原文片段（50字以内）"}\n'
                "]}\n\n"
                "如果没有发现新伏笔，输出空数组：{\"foreshadowing\": []}"
            )

        system_prompt = base_rules + recommend_rules + output_format

        existing_text = ""
        if existing_foreshadowing:
            existing_text = "\n\n【已有伏笔（避免重复检测）】\n"
            for fs in existing_foreshadowing[:10]:  # 只显示前10个
                existing_text += f"- {fs.get('description', fs.get('content', ''))}\n"

        plot_text = ""
        if has_plot_context:
            plot_text = (
                f"\n\n【卷结构信息】\n{volume_info}\n"
                f"\n【弧线信息】\n{arc_info}\n"
            )

        user_prompt = (
            f"请分析第 {chapter_number} 章的内容，找出其中新埋设的伏笔。\n\n"
            f"【章节内容】\n{chapter_content[:6000]}\n"
            f"{existing_text}{plot_text}\n\n"
            f"请识别本章中新埋设的伏笔，并判断每个伏笔的规模和优先级。"
            + ("同时为每个伏笔推荐最合适的回收点（卷→弧→里程碑）。" if has_plot_context else "")
        )

        return system_prompt, user_prompt

    @staticmethod
    def build_foreshadowing_recommend_prompt(
        foreshadowing_content: str,
        foreshadowing_scale: str,
        current_chapter: int,
        plot_context: str,
        volume_info: str,
        arc_info: str,
    ) -> tuple[str, str]:
        """伏笔回收推荐 Prompt — 为新添加的伏笔推荐回收点。

        Args:
            foreshadowing_content: 伏笔内容
            foreshadowing_scale: 伏笔规模（small/medium/large）
            current_chapter: 当前章节号
            plot_context: 剧情大纲上下文
            volume_info: 卷结构信息
            arc_info: 弧线信息

        Returns:
            (system_prompt, user_prompt) 元组
        """
        system_prompt = (
            "你是一位资深小说编辑，擅长规划伏笔的埋设与回收节奏。\n\n"
            "【伏笔回收规划原则】\n"
            "1. 小伏笔（small）：在当前卷内回收，不要跨卷\n"
            "2. 中伏笔（medium）：在 1-2 卷内回收，可在同弧线后段或下一弧线\n"
            "3. 大伏笔（large）：跨多卷回收，在关键弧线的高潮阶段回收\n\n"
            "【卷→弧→里程碑匹配逻辑】\n"
            "1. 先判断目标回收卷（基于伏笔规模和剧情需要）\n"
            "2. 在目标卷内匹配最合适的弧线（看弧线的核心冲突是否与伏笔相关）\n"
            "3. 在目标弧线内匹配里程碑（看哪个阶段的 narrative_task 适合回收）\n\n"
            "请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            '{"target_volume": 卷序号, "target_arc": "弧线标题", "target_milestone": 里程碑序号, "target_chapter_hint": 建议章节号或null, "recommend_reason": "推荐理由（50字以内）"}'
        )

        user_prompt = (
            f"请为以下伏笔推荐回收点：\n\n"
            f"【伏笔内容】\n{foreshadowing_content}\n\n"
            f"【伏笔规模】{foreshadowing_scale}\n"
            f"【当前章节】第 {current_chapter} 章\n\n"
            f"【卷结构信息】\n{volume_info}\n\n"
            f"【弧线信息】\n{arc_info}\n\n"
            f"【剧情大纲】\n{plot_context[:2000]}\n\n"
            f"请根据伏笔内容和剧情结构，推荐最合适的回收点。"
        )

        return system_prompt, user_prompt

    @staticmethod
    def build_foreshadowing_reminder_block(
        open_foreshadowing: list[dict],
        current_chapter: int,
        current_volume: int | None = None,
        current_arc_title: str | None = None,
    ) -> str:
        """构建伏笔回收提醒提示块 — 在章节生成时注入。

        智能判定逻辑：
        - small：已跨卷未回收 → 提醒
        - medium：当前弧线进入最后 20% → 提醒
        - large：当前卷是 target_volume 或全书最后 10% → 提醒

        Args:
            open_foreshadowing: 状态为 open 的伏笔列表
            current_chapter: 当前章节号
            current_volume: 当前卷序号
            current_arc_title: 当前弧线标题

        Returns:
            伏笔回收提醒文本，无提醒时返回空字符串
        """
        if not open_foreshadowing:
            return ""

        reminders: list[str] = []

        for fs in open_foreshadowing:
            scale = fs.get("scale", "medium")
            target_volume = fs.get("target_volume")
            target_arc = fs.get("target_arc")
            planted_chapter = fs.get("planted_chapter", 1)
            content = fs.get("content", "")
            priority = fs.get("priority", "medium")

            should_remind = False
            reason = ""

            if scale == "small":
                # 小伏笔：已跨卷未回收
                if current_volume and target_volume and current_volume > target_volume:
                    should_remind = True
                    reason = "已跨卷，建议尽快回收"
                elif current_chapter - planted_chapter > 30:
                    should_remind = True
                    reason = f"已埋设 {current_chapter - planted_chapter} 章，建议回收"

            elif scale == "medium":
                # 中伏笔：当前弧线进入最后 20%
                if target_arc and current_arc_title and target_arc == current_arc_title:
                    should_remind = True
                    reason = "当前弧线即将结束，建议回收"
                elif current_chapter - planted_chapter > 50:
                    should_remind = True
                    reason = f"已埋设 {current_chapter - planted_chapter} 章，建议推进"

            elif scale == "large":
                # 大伏笔：当前卷是目标卷或全书后期
                if target_volume and current_volume and current_volume >= target_volume:
                    should_remind = True
                    reason = "已到达目标回收卷"
                elif current_chapter - planted_chapter > 100:
                    should_remind = True
                    reason = f"已埋设 {current_chapter - planted_chapter} 章，需要关注"

            if should_remind:
                priority_label = {"high": "高", "medium": "中", "low": "低"}.get(priority, "中")
                reminders.append(
                    f"- [{priority_label}优先级] 「{content}」（第{planted_chapter}章埋设，{reason}）"
                )

        if not reminders:
            return ""

        lines: list[str] = []
        lines.append("【伏笔回收提醒】")
        lines.append("以下伏笔需要在当前阶段关注回收：")
        lines.extend(reminders)
        lines.append("")
        lines.append("请根据剧情自然推进，可选择本章回收或后续章节安排。")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # 三层缓存架构 — Layer 1 & Layer 2
    # ------------------------------------------------------------------

    @staticmethod
    def build_stable_system_prompt(style: StyleProfile | None = None) -> str:
        """构建稳定的 system prompt（Layer 1，不含记忆注入）。

        这个 prompt 在所有章节生成调用中保持不变，最大化缓存命中率。
        """
        prompt = (
            "你是一个资深小说作者，擅长在既定的世界观和剧情框架下，"
            "创作连贯流畅、细节丰富、人物个性鲜明的章节内容。"
        )
        style_block = PromptManager._build_style_block(style)
        if style_block:
            prompt += f"\n\n{style_block}"
        return prompt

    @staticmethod
    def build_stable_context_prompt(
        world_context: str,
        characters_context: str,
        plot_context: str,
    ) -> str:
        """构建上下文 prompt（Layer 2，世界观+角色+剧情）。

        作为第一条 user message。内容每次可能不同（随剧情发展），
        但结构稳定，便于 DeepSeek 缓存公共前缀。
        """
        return (
            f"【世界观设定】\n{world_context}\n\n"
            f"【主要角色】\n{characters_context}\n\n"
            f"【剧情大纲】\n{plot_context}"
        )

    # ------------------------------------------------------------------
    # 动态记忆注入
    # ------------------------------------------------------------------

    @staticmethod
    def _build_dynamic_memory_block(
        timeline: list[TimelineEntry] | None = None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        current_arc: StoryArc | None = None,
        budget: TokenBudget | None = None,
        memory_budget_tokens: int = 4000,
    ) -> str:
        """动态记忆注入 — 按 token 预算从高优先级到低优先级填充。

        填充顺序：
        1. 小说级摘要（~150 tokens）— 最高优先级
        2. 当前弧线摘要（~300 tokens）
        3. 最近 N 章时间线 — 从新到旧填充直到预算耗尽
        4. 最近 M 卷摘要 — 从新到旧填充直到预算耗尽

        替代固定的"10 章 + 2 卷"窗口，自适应不同体量的小说。
        """
        if current_arc is not None and isinstance(current_arc, dict):
            current_arc = _to_obj(current_arc)
        if volume_summaries and volume_summaries and isinstance(volume_summaries[0], dict):
            volume_summaries = [_to_obj(v) for v in volume_summaries]
        if novel_summary is not None and isinstance(novel_summary, dict):
            novel_summary = _to_obj(novel_summary)
        if arc_summaries and arc_summaries and isinstance(arc_summaries[0], dict):
            arc_summaries = [_to_obj(a) for a in arc_summaries]
        blocks: list[str] = []
        remaining = memory_budget_tokens

        # ① 小说级摘要（最高优先级）
        if novel_summary and novel_summary.summary:
            novel_block = f"【全书主线摘要】\n{novel_summary.summary}\n"
            cost = estimate_tokens(novel_block)
            if cost <= remaining:
                blocks.append(novel_block)
                remaining -= cost

        # ② 当前弧线摘要
        arc_id = getattr(current_arc, "id", None)
        if current_arc and arc_summaries:
            current_arc_summary = None
            for a in arc_summaries:
                if a.arc_id == arc_id:
                    current_arc_summary = a
                    break
            if current_arc_summary and current_arc_summary.summary:
                arc_lines: list[str] = []
                arc_lines.append(
                    f"【当前故事弧线】「{getattr(current_arc, 'title', '未知弧线')}」"
                    f"（第{getattr(current_arc, 'start_chapter', 1)}-{getattr(current_arc, 'end_chapter', None) or '?'}章）"
                )
                arc_lines.append(f"核心冲突：{getattr(current_arc, 'core_conflict', '')}")
                arc_lines.append(f"弧线摘要：{current_arc_summary.summary}")
                if current_arc_summary.key_events:
                    arc_lines.append(f"关键事件：{'；'.join(current_arc_summary.key_events[:5])}")
                arc_block = "\n".join(arc_lines) + "\n"
                cost = estimate_tokens(arc_block)
                if cost <= remaining:
                    blocks.append(arc_block)
                    remaining -= cost

        # ③ 最近 N 章时间线（从新到旧，按预算填充）
        if timeline:
            tl_entries: list[str] = []
            for entry in reversed(timeline):
                line = f"第{entry.chapter_number}章：{entry.summary}"
                if entry.state_changes:
                    line += f" | {entry.state_changes}"
                cost = estimate_tokens(line)
                if remaining >= cost:
                    tl_entries.insert(0, line)
                    remaining -= cost
                else:
                    break

            if tl_entries:
                tl_block = (
                    f"【最近 {len(tl_entries)} 章时间线】\n"
                    "以下为已发生的既定事实，新章节必须与之兼容：\n" + "\n".join(tl_entries) + "\n"
                )
                blocks.append(tl_block)

        # ④ 最近 M 卷摘要（从新到旧，按预算填充）
        if volume_summaries:
            vol_entries: list[str] = []
            for vol in reversed(volume_summaries):
                vol_line = (
                    f"第{vol.volume_number}卷《{vol.title}》"
                    f"（第{vol.start_chapter}-{vol.end_chapter}章）：{vol.summary}"
                )
                if vol.key_events:
                    vol_line += f" 关键事件：{'；'.join(vol.key_events[:3])}"
                cost = estimate_tokens(vol_line)
                if remaining >= cost:
                    vol_entries.insert(0, vol_line)
                    remaining -= cost
                else:
                    break

            if vol_entries:
                vol_block = "【近期卷级剧情回顾】\n" + "\n".join(vol_entries) + "\n"
                blocks.append(vol_block)

        return "\n".join(blocks)

    # ------------------------------------------------------------------
    # 批量细纲生成 prompt
    # ------------------------------------------------------------------

    @staticmethod
    def build_batch_outline_generation_prompt(
        start_chapter: int,
        batch_size: int,
        previous_summary: str,
        target_total_chapters: int | None = None,
        current_arc: StoryArc | None = None,
        timeline: list[TimelineEntry] | None = None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        budget: TokenBudget | None = None,
        words_per_chapter: int = 3000,
    ) -> str:
        """构建批量细纲生成的 Layer 3 prompt。

        一次为 batch_size 章生成细纲，返回 JSON 数组。
        用户确认/编辑后，再批量扩写正文。
        """
        blocks: list[str] = []

        # 动态记忆注入
        memory_block = PromptManager._build_dynamic_memory_block(
            timeline=timeline,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
        )
        if memory_block:
            blocks.append(memory_block)

        # 前文概要
        if previous_summary:
            prev_block = f"【前文概要 — 上一章内容摘要】\n{previous_summary}"
            if budget:
                prev_block = budget.consume_or_omit(prev_block, label="前文概要")
            if prev_block:
                blocks.append(prev_block)

        # 节奏控制（含张力分析）
        pacing_block = PromptManager._build_pacing_control_block(
            start_chapter,
            target_total_chapters,
            current_arc=current_arc,
            timeline=timeline,
        )
        blocks.append(pacing_block)

        # 批量细纲指令
        end_chapter = start_chapter + batch_size - 1
        blocks.append(
            f"【批量细纲生成指令】\n"
            f"请为第 {start_chapter} 章到第 {end_chapter} 章（共 {batch_size} 章）"
            f"分别设计情节小节。\n\n"
            f"【张力与小节数规则】\n"
            f"- 呼吸章（张力1-2级）：1-2 个小节，聚焦氛围、角色日常、内心独白、世界观展开\n"
            f"- 正常章（张力3级）：2-3 个小节，有起承转合但不必每节都有冲突\n"
            f"- 高张力章（张力4-5级）：3-4 个小节，节奏紧凑，冲突密集\n"
            f"- 批量生成时，注意张力起伏：不要所有章节都是同一张力等级，\n"
            f"  连续高张力章后应安排呼吸章，形成自然的阅读节奏。\n\n"
            f"【设计要求】\n"
            f"1. 每章标注 chapter_tension（1-5），每个小节标注 tension_level（1-5）。\n"
            f"2. 小节之间要有逻辑连贯性。\n"
            f"3. 章节之间要有自然衔接，后一章的细纲要承接前一章的结尾。\n"
            f"4. 每章总字数目标约为 {words_per_chapter} 字左右，合理分配到各个小节。\n"
            f"5. 将节奏控制指令中的要求落实到每个小节中。\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"outlines":['
            f'{{"chapter_number":{start_chapter},"title":"第{start_chapter}章标题","chapter_tension":3,'
            f'"items":[{{"order":1,"title":"小节标题","description":"展开描述","tension_level":3}},'
            f'{{"order":2,"title":"小节标题","description":"展开描述","tension_level":4}},'
            f'{{"order":3,"title":"小节标题","description":"展开描述","tension_level":3}}]}},'
            f'{{"chapter_number":{start_chapter + 1},"title":"第{start_chapter + 1}章标题","chapter_tension":2,'
            f'"items":[{{"order":1,"title":"小节标题","description":"展开描述","tension_level":2}},'
            f'{{"order":2,"title":"小节标题","description":"展开描述","tension_level":1}}]}}'
            f"]}}"
        )

        return "\n\n".join(blocks)

    # ------------------------------------------------------------------
    # 钩子技法 Prompt
    # ------------------------------------------------------------------

    @staticmethod
    def build_hook_instruction(chapter_tension: int, position: str = "end") -> str:
        """根据张力等级和章节位置生成钩子技法指令。

        Args:
            chapter_tension: 本章张力等级 1-5。
            position: 钩子位置 — "end"(章尾) / "start"(章首)。

        Returns:
            钩子技法提示文本。
        """
        if position == "start":
            hooks = {
                1: "【章首钩子 — 环境钩】用环境描写或氛围烘托制造期待感，让读者好奇接下来会发生什么。",
                2: "【章首钩子 — 悬念延续】延续上章结尾的悬念，或抛出新的小疑问。",
                3: "【章首钩子 — 冲突钩】开篇即展现冲突或紧张感，让读者立刻投入。",
                4: "【章首钩子 — 对比钩】用前后反差或意外开场制造冲击力。",
                5: "【章首钩子 — 危机钩】直接切入危机现场，让读者心跳加速。",
            }
            return hooks.get(chapter_tension, hooks[3])

        # 章尾钩子
        if chapter_tension <= 1:
            return (
                "【章尾钩子 — 情感钩】以角色内心感悟或温情时刻收尾，为下一章的情感铺垫埋下伏笔。"
            )
        if chapter_tension == 2:
            return (
                "【章尾钩子 — 信息钩】在章末揭露一条关键信息或线索，让读者产生「原来如此」或「等等，还有下文？」的感觉。"
            )
        if chapter_tension == 3:
            return (
                "【章尾钩子 — 悬念钩】在章末留下未解的悬念或新的疑问，让读者迫不及待翻到下一章。"
            )
        if chapter_tension == 4:
            return (
                "【章尾钩子 — 危机钩】在最紧张的时刻戛然而止，让读者心跳加速地等待下一章。"
            )
        # tension 5
        return (
            "【章尾钩子 — 反转钩】在高潮结尾处给出一个反转或意外，彻底打破读者预期，"
            "让他们发誓「再看一章就睡」。"
        )

    # ------------------------------------------------------------------
    # 题材公式模板
    # ------------------------------------------------------------------

    @staticmethod
    def get_genre_formula(genre: str) -> dict:
        """返回题材专属配置。

        Args:
            genre: 题材名称（中文）。

        Returns:
            包含 opening_template、pacing、emotional_arc、toxic_warnings、recommended_hooks 的 dict。
        """
        formulas = {
            "玄幻修仙": {
                "opening_template": "开篇主角身处底层（废柴/外门弟子），遭遇不公或危机，金手指觉醒。",
                "pacing": "3章一小爽（打脸/升级），10章一大爽（突破/夺宝），30章一卷高潮（宗门大比/秘境争锋）。",
                "emotional_arc": "压抑（开局不利）→ 逆袭（小胜）→ 更大危机 → 爆发（大胜）→ 新的威胁。",
                "toxic_warnings": "避免主角一直被动挨打超过3章；避免升级过快失去代入感；避免配角智商下线。",
                "recommended_hooks": "章尾用「突破契机」「神秘传承」「强敌来袭」作钩子。",
            },
            "都市重生": {
                "opening_template": "主角重生回到关键时间节点，带着前世记忆和遗憾。",
                "pacing": "快节奏推进，每2-3章完成一个小目标，每10章一个大逆转。",
                "emotional_arc": "遗憾（前世）→ 决心（重生）→ 领先（预知优势）→ 意外（蝴蝶效应）→ 逆袭。",
                "toxic_warnings": "避免金手指过大导致无悬念；避免过多前世记忆闪回打断节奏。",
                "recommended_hooks": "章尾用「前世未发生之事」「故人重逢」「商机出现」作钩子。",
            },
            "无限流": {
                "opening_template": "主角被拉入副本/游戏世界，必须完成任务才能存活。",
                "pacing": "每个副本5-15章，副本间穿插休息/升级，整体节奏「紧张-舒缓-更紧张」。",
                "emotional_arc": "恐惧（进入副本）→ 探索（发现规则）→ 危机（遭遇危险）→ 智胜（破解谜题）→ 收获。",
                "toxic_warnings": "避免副本设计雷同；避免主角靠运气而非智慧/实力通关。",
                "recommended_hooks": "章尾用「规则隐藏条款」「队友可疑行为」「BOSS真面目」作钩子。",
            },
            "系统流": {
                "opening_template": "主角获得系统/面板，从此走上逆袭之路。",
                "pacing": "系统提示推动节奏，每章有明确的任务/奖励反馈。",
                "emotional_arc": "困惑（获得系统）→ 探索（试用功能）→ 成长（完成任务）→ 挑战（系统升级）→ 更强敌人。",
                "toxic_warnings": "避免系统功能过于万能；避免过多系统提示打断叙事。",
                "recommended_hooks": "章尾用「系统新功能解锁」「隐藏任务触发」「SSR级奖励」作钩子。",
            },
            "种田文": {
                "opening_template": "主角穿越/重生到弱势起点，从零开始建设势力/家园。",
                "pacing": "慢热型，前20章打基础，中期势力扩张，后期争霸。每5章一个发展里程碑。",
                "emotional_arc": "困境（一无所有）→ 积累（小有成就）→ 危机（外敌入侵）→ 发展（势力壮大）→ 成就感。",
                "toxic_warnings": "避免前期节奏过慢读者流失；避免后期失去新鲜感。",
                "recommended_hooks": "章尾用「新技术/资源发现」「盟友出现」「敌对势力异动」作钩子。",
            },
            "女频言情": {
                "opening_template": "男女主初遇（误会/冲突/契约），建立强情感张力。",
                "pacing": "感情线四阶段：相遇→暧昧→考验→HE/BE，每阶段穿插副线。",
                "emotional_arc": "好奇（初遇）→ 心动（暧昧）→ 心碎（误会/分离）→ 重逢 → 圆满。",
                "toxic_warnings": "避免女主过于被动；避免感情线拖沓超过5章无进展；避免工具人配角。",
                "recommended_hooks": "章尾用「意外同居」「误会加深」「第三者出现」「身份揭露」作钩子。",
            },
            "悬疑推理": {
                "opening_template": "以案件/谜团开篇，主角介入调查。",
                "pacing": "信息逐步释放，每章揭露一层真相，最终章大反转。",
                "emotional_arc": "好奇（案件发生）→ 疑惑（线索矛盾）→ 紧张（危险逼近）→ 震惊（真相大白）→ 释然。",
                "toxic_warnings": "避免线索过于明显或过于隐晦；避免最终反转与前文矛盾。",
                "recommended_hooks": "章尾用「关键证人死亡」「嫌疑人新线索」「主角陷入危险」作钩子。",
            },
        }
        return formulas.get(genre, formulas["玄幻修仙"])
    # ------------------------------------------------------------------
    # 批量扩写 prompt
    # ------------------------------------------------------------------

    @staticmethod
    def build_batch_expand_from_outlines_prompt(
        start_chapter: int,
        batch_size: int,
        chapter_outlines: list[ChapterOutline],
        previous_summary: str,
        target_total_chapters: int | None = None,
        current_arc: StoryArc | None = None,
        timeline: list[TimelineEntry] | None = None,
        volume_summaries: list[VolumeSummary] | None = None,
        novel_summary: NovelSummary | None = None,
        arc_summaries: list[ArcSummary] | None = None,
        budget: TokenBudget | None = None,
        words_per_chapter: int = 3000,
    ) -> str:
        """构建批量扩写的 Layer 3 prompt。

        用户确认 N 份细纲后，一次性扩写为 N 章正文。
        AI 必须严格遵循每份细纲的小节顺序。
        """
        blocks: list[str] = []

        # 动态记忆注入
        memory_block = PromptManager._build_dynamic_memory_block(
            timeline=timeline,
            volume_summaries=volume_summaries,
            novel_summary=novel_summary,
            arc_summaries=arc_summaries,
            current_arc=current_arc,
            budget=budget,
        )
        if memory_block:
            blocks.append(memory_block)

        # 前文概要
        if previous_summary:
            prev_block = f"【前文概要 — 上一章内容摘要】\n{previous_summary}"
            if budget:
                prev_block = budget.consume_or_omit(prev_block, label="前文概要")
            if prev_block:
                blocks.append(prev_block)

        # 节奏控制（含张力分析）
        pacing_block = PromptManager._build_pacing_control_block(
            start_chapter,
            target_total_chapters,
            current_arc=current_arc,
            timeline=timeline,
        )
        blocks.append(pacing_block)

        # 逐章细纲（用户确认/编辑后的版本，含张力标注）
        for outline in chapter_outlines:
            chapter_tension = getattr(outline, "chapter_tension", 3)
            outline_lines: list[str] = [
                f"【第 {outline.chapter_number} 章细纲 — 本章张力等级：{chapter_tension}/5 — 必须严格遵循以下小节顺序扩写】"
            ]
            for item in outline.items:
                item_tension = getattr(item, "tension_level", 3)
                outline_lines.append(f"\n小节 {item.order}：{item.title}（张力{item_tension}级）")
                if item.description:
                    outline_lines.append(f"  展开说明：{item.description}")
            blocks.append("\n".join(outline_lines))

        # 批量扩写指令
        end_chapter = start_chapter + batch_size - 1
        blocks.append(
            f"\n【批量扩写指令】\n"
            f"请严格按照以上 {batch_size} 份细纲，依次扩写第 {start_chapter} 章到第 {end_chapter} 章的完整正文。\n\n"
            f"【要求】\n"
            f"1. 每章必须严格遵循对应细纲的小节顺序和主题，不可跳过或打乱。\n"
            f"2. 每个小节必须展开为丰富的叙事段落，融入对话、描写、心理活动等。\n"
            f"3. 【字数硬约束 — 极其重要】每章 content 字段的中文字符数必须 ≥ {words_per_chapter} 字。这是硬性要求，不可省略任何小节的展开。如果字数不足，请在每个小节中增加更多对话、心理描写、环境渲染和动作细节。\n"
            f"4. 章节之间要有自然衔接，后一章的开头要承接前一章的结尾。\n"
            f"5. 保持角色性格一致性，维持爆款风格节奏。\n"
            f"6. 每章必须提供本章摘要（150-300字，涵盖所有出场角色、关键转折、结局状态）和关键状态变更（50字以内）。\n"
            f"7. 【张力执行规则】严格按每章标注的张力等级执行扩写：\n"
            f"   - 低张力章（1-2级）：重点写环境氛围、角色日常、内心独白、世界观细节，允许慢节奏\n"
            f"   - 正常张力章（3级）：平衡推进与描写，张弛有度\n"
            f"   - 高张力章（4-5级）：节奏紧凑，冲突密集，聚焦动作和对话\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"chapters":['
            f'{{"chapter_number":{start_chapter},"title":"章节标题","content":"正文内容",'
            f'"summary":"本章摘要（150-300字，涵盖角色、转折、结局）","state_changes":"状态变更"}},'
            f'{{"chapter_number":{start_chapter + 1},"title":"章节标题","content":"正文内容",'
            f'"summary":"本章摘要（150-300字，涵盖角色、转折、结局）","state_changes":"状态变更"}}'
            f"]}}"
        )

    # ── 章节元数据提取 Prompt（统一 schema） ──────────────────

    @staticmethod
    def build_extraction_system_prompt(
        has_plot_context: bool = False,
    ) -> str:
        """章节元数据提取的 System Prompt。

        统一 schema：所有提取 Prompt 必须使用此方法，禁止在其他位置内联构建。
        输出格式遵循 ChapterExtractionResult 定义。

        Args:
            has_plot_context: 是否有卷/弧线上下文（影响伏笔字段数量）。
        """
        if has_plot_context:
            foreshadow_fields = (
                "description、status（planted/partially_resolved/resolved）、"
                "scale（small/medium/large）、priority（high/medium/low）、"
                "related_characters、planted_text、"
                "target_volume（卷序号或null）、target_arc（弧线标题或null）、"
                "target_milestone（里程碑序号或null）、target_chapter_hint（建议章节号或null）、"
                "recommend_reason（推荐理由50字以内）"
            )
            foreshadow_recommend_rule = (
                "  回收目标匹配逻辑：\n"
                "  - 小伏笔（small）：在当前卷内回收\n"
                "  - 中伏笔（medium）：在 1-2 卷内回收\n"
                "  - 大伏笔（large）：跨多卷回收，在关键弧线的高潮阶段回收\n"
                "  先定目标卷，再匹配弧线，最后匹配里程碑阶段。\n\n"
            )
        else:
            foreshadow_fields = (
                "description、status（planted/partially_resolved/resolved）、"
                "scale（small/medium/large）、priority（high/medium/low）、"
                "related_characters、planted_text"
            )
            foreshadow_recommend_rule = ""

        return (
            "你是一位资深小说编辑与剧情分析师。请从章节正文中一次性精准提取以下五类信息。\n\n"
            "【输出格式要求 — 严格遵守】\n"
            "1. JSON key 必须使用英文（如 summary、character_changes），禁止使用中文 key\n"
            "2. 所有字段必须位于 JSON 顶层，不要嵌套在子对象中\n"
            "3. 不要包含 Markdown 代码块标记（```json）\n"
            "请严格按以下 JSON 结构输出：\n"
            "{\n"
            '  "summary": "200-400字剧情摘要，涵盖所有出场角色、关键转折、重要得失、结局状态",\n'
            '  "state_changes": "本章不可逆变化（角色死亡、获得宝物、突破境界等），用；分隔",\n'
            '  "scene_location": "结尾场景具体地点",\n'
            '  "emotional_state": "结尾情绪基调",\n'
            '  "cliffhanger": "结尾悬念/钩子（无则留空字符串）",\n'
            '  "pending_actions": "未完成动作/待解决事项（无则留空字符串）",\n'
            '  "tension_level": 3,\n'
            '  "structured_prev_summary": "核心事件：（2-3句）\\n结尾状态：（场景+角色处境）\\n悬念钩子：（悬念）\\n待续线索：（未完成动作）",\n'
            '  "foreshadowing_updates": [\n'
            '    {"description":"伏笔描述","status":"planted/partially_resolved/resolved",'
            '"scale":"small/medium/large","priority":"high/medium/low",'
            '"related_characters":["角色名"]}\n'
            "  ],\n"
            '  "character_changes": [\n'
            '    {"name":"角色名","current_level":"当前实力等级","status":"alive/injured/missing/dead",'
            '"location":"当前位置","key_items":["物品1"],"relationships":{"角色B":"关系描述"},'
            '"significant_events":["事件1"]}\n'
            "  ],\n"
            '  "story_changes": {\n'
            '    "new_conflicts": [{"description":"冲突描述","related_characters":["角色A","角色B"],"related_locations":["地点A"]}],\n'
            '    "resolved_conflicts": [{"description":"本章解决的冲突描述","related_characters":["角色A"]}],\n'
            '    "new_dramatic_questions": [{"question":"新提出的戏剧问题"}],\n'
            '    "new_future_targets": [{"target":"新出现的未来剧情目标"}]\n'
            "  }\n"
            "}\n\n"
            "【字段说明】\n"
            "- tension_level：张力等级1-5（1=日常，2=铺垫，3=推进，4=冲突，5=高潮）\n"
            f"- foreshadowing_updates 每条含：{foreshadow_fields}\n"
            "  规模判定：small=本卷内可回收，medium=跨1-2卷，large=贯穿全书\n"
            f"{foreshadow_recommend_rule}"
            "- character_changes 只提取本章有戏份的角色。\n"
            "- story_changes 提取本章的故事结构变化：\n"
            "  - new_conflicts：本章新出现的矛盾冲突，每条必须包含：\n"
            "    - description：冲突描述（必须包含相关角色名）\n"
            "    - related_characters：涉及的角色名列表（必须填写）\n"
            "    - related_locations：涉及的地点列表（如有）\n"
            "  - resolved_conflicts：本章解决或缓和的已有冲突\n"
            '  - new_dramatic_questions：本章新提出的悬念问题（如"他能否活下来？""幕后黑手是谁？"）\n'
            '  - new_future_targets：本章暗示或明确的未来剧情方向（如"前往北荒""寻找解药"）\n'
            "  如果本章没有故事结构变化，story_changes 的各子字段可以为空数组。\n"
        )

    @staticmethod
    def build_extraction_user_prompt(
        context_block: str = "",
        char_hint: str = "",
        foreshadow_hint: str = "",
        plot_block: str = "",
        chapter_number: int = 1,
        chapter_content: str = "",
    ) -> str:
        """章节元数据提取的 User Prompt。

        统一 schema：所有提取 Prompt 必须使用此方法，禁止在其他位置内联构建。

        Args:
            context_block: 世界观+角色上下文。
            char_hint: 已知角色名列表。
            foreshadow_hint: 已有伏笔列表。
            plot_block: 卷/弧线结构信息。
            chapter_number: 章节号。
            chapter_content: 章节正文。
        """
        return (
            f"{context_block}"
            f"{char_hint}{foreshadow_hint}{plot_block}\n\n"
            f"【第 {chapter_number} 章正文】\n{chapter_content}\n\n"
            f"请一次性提取以上五类信息。"
        )

    @staticmethod
    def build_style_analysis_system_prompt() -> str:
        """风格分析的 System Prompt。"""
        return (
            "你是一位资深文学编辑与风格分析师。"
            "你会从给定的小说文段中精准分析作者的文风、节奏和行文特点。"
        )

    @staticmethod
    def build_style_analysis_user_prompt(raw_text: str) -> str:
        """风格分析的 User Prompt。"""
        return (
            f"请分析以下爆款小说文段的风格特征。\n\n"
            f"【文段】\n{raw_text[:2000]}\n\n"
            f"请严格按以下 JSON 格式输出（不要包含 Markdown 代码块标记）：\n"
            f'{{"writing_style":"文风特点描述（如：短句密集、大量心理描写、口语化）","pacing":"节奏特点描述（如：快节奏冲突推进、慢热细腻铺垫）","characteristics":"行文特点描述（如：大量环境描写烘托气氛、对话推进剧情）"}}'
        )

    @staticmethod
    def build_structured_prev_summary_system_prompt() -> str:
        """结构化前文摘要的 System Prompt。"""
        return (
            "你是一位资深小说编辑。你的任务是从章节正文中提取「下一章写作必需的衔接信息」。\n"
            "请输出以下结构化文本（直接输出内容，不要输出 JSON，不要加任何 Markdown 标记）：\n\n"
            "格式要求：\n"
            "核心事件：（3-5句话详细概括本章最重要的剧情推进，包含具体角色名和关键细节）\n"
            "结尾状态：（场景在哪里、关键角色的情绪/处境如何、正在做什么）\n"
            "悬念钩子：（本章结尾留下的悬念或吸引读者的钩子，要具体）\n"
            "待续线索：（本章结束时未完成的动作或下一章应该接住的所有线索）\n\n"
            "注意：每一项都必须具体、精准，包含角色名、地点、具体事件，不要泛泛而谈。"
            "这是给下一章写作的衔接指令，信息越详细越好。"
        )

    @staticmethod
    def build_structured_prev_summary_user_prompt(chapter_number: int, chapter_text: str) -> str:
        """结构化前文摘要的 User Prompt。"""
        return (
            f"【第 {chapter_number} 章正文】\n{chapter_text}\n\n"
            f"请提取本章的结构化衔接摘要："
        )

    @staticmethod
    def build_volume_summary_system_prompt() -> str:
        """卷级摘要的 System Prompt。"""
        return (
            "你是一位资深小说编辑。你的任务是将多章的详细摘要合并为一个卷级摘要。\n"
            "要求：\n"
            "1. 用 400-800 字概括本卷的核心剧情走向，要包含重要角色名和关键细节\n"
            "2. 提取 3-5 个关键事件（每条不超过 30 字）\n"
            "3. 为本卷起一个简短标题（不超过 15 字）\n\n"
            "请严格按以下 JSON 格式输出：\n"
            '{"title":"卷标题","summary":"卷级摘要（400-800字，包含角色名和关键细节）","key_events":["事件1","事件2","事件3"]}'
        )

    @staticmethod
    def build_volume_summary_user_prompt(
        start_chapter: int, end_chapter: int, chapters_text: str
    ) -> str:
        """卷级摘要的 User Prompt。"""
        return f"以下是第 {start_chapter} 章到第 {end_chapter} 章的剧情摘要：\n\n{chapters_text}"

    @staticmethod
    def build_novel_summary_system_prompt() -> str:
        """全书摘要的 System Prompt。"""
        return (
            "你是一位资深小说编辑。你的任务是基于各卷摘要，生成全书核心主线摘要。\n"
            "要求：用 200-400 字概括整本书的核心主线、主题和走向，包含主角名和关键转折。\n\n"
            "请严格按以下 JSON 格式输出：\n"
            '{"summary":"全书核心主线摘要（200-400字，包含主角名和关键转折）"}'
        )

    @staticmethod
    def build_novel_summary_user_prompt(
        title: str,
        genre: str,
        total_chapters: int,
        volumes_text: str,
        world_description: str = "",
    ) -> str:
        """全书摘要的 User Prompt。"""
        user_prompt = (
            f"书名：{title}\n类型：{genre}\n当前进度：{total_chapters} 章\n\n"
            f"各卷摘要：\n{volumes_text}"
        )
        if world_description:
            user_prompt += f"\n\n世界观概述：{world_description[:500]}"
        return user_prompt

        return "\n\n".join(blocks)
