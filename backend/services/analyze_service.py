"""拆文分析服务 — 对参考文本进行深度分析，提取风格、钩子、情绪曲线等结构化信息。"""

from __future__ import annotations

import json
import logging
from typing import Any

from engine.llm_client import LLMClient
from shared.schemas import AnalysisReport, EmotionalPoint, HookTechnique

logger = logging.getLogger(__name__)


class AnalyzeServiceError(Exception):
    """拆文分析异常。"""


class AnalyzeService:
    """拆文分析服务 — 接受参考文本，输出结构化拆文报告。"""

    def __init__(self) -> None:
        self._llm = LLMClient(response_format={"type": "json_object"})

    async def analyze_text(
        self,
        text: str,
        source_title: str = "",
    ) -> AnalysisReport:
        """对参考文本进行深度拆文分析。

        Args:
            text: 参考文本（建议 2000~10000 字）。
            source_title: 来源标题。

        Returns:
            AnalysisReport 结构化拆文报告。
        """
        if len(text) < 200:
            raise AnalyzeServiceError("参考文本过短，至少需要 200 字。")
        if len(text) > 50000:
            text = text[:50000]
            logger.warning("参考文本超过 50000 字，已截断。")

        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(text, source_title)

        try:
            content, usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
            logger.info("拆文分析 LLM 调用完成，tokens: %s", usage)
        except Exception as exc:
            raise AnalyzeServiceError(f"LLM 调用失败: {exc}") from exc

        return self._parse_response(content, source_title, len(text))

    # ------------------------------------------------------------------
    # Prompt 构建
    # ------------------------------------------------------------------

    @staticmethod
    def _build_system_prompt() -> str:
        return (
            "你是一位资深网文编辑和文学分析师。你的任务是对用户提供的参考文本进行深度拆解分析。\n\n"
            "分析维度：\n"
            "1. 黄金三章分析：前 3 章的开头设计、悬念铺设、读者钩子\n"
            "2. 钩子技法：识别文本中使用的章首钩子、章尾钩子、段落钩子\n"
            "3. 情绪曲线：每章的情绪走向（紧张/轻松/感动/愤怒等），-10 到 +10 评分\n"
            "4. 节奏分析：快节奏/慢节奏章节分布、平均张力等级\n"
            "5. 角色弧线：主要角色的成长/变化轨迹\n"
            "6. 文风特征：句长、对话比例、描写密度、标点习惯\n"
            "7. 可复用套路：可借鉴的桥段、反转、冲突设计\n"
            "8. 题材标签：识别出的题材类型\n\n"
            "输出要求：\n"
            "- 必须输出合法 JSON，不要输出任何其他文字\n"
            "- 所有字段名使用英文，值可以是中文\n"
            "- 情绪评分使用 -10 到 +10 的浮点数\n"
            "- 钩子技法需要给出原文示例（前 30 字）\n"
            "- 拆文总评（summary）控制在 200-400 字\n"
        )

    @staticmethod
    def _build_user_prompt(text: str, source_title: str) -> str:
        title_hint = f"标题：《{source_title}》\n" if source_title else ""
        return (
            f"{title_hint}"
            f"以下是需要分析的参考文本（共 {len(text)} 字）：\n\n"
            f"---\n{text}\n---\n\n"
            "请按照系统指令中的 8 个维度进行深度分析，输出 JSON。\n\n"
            "JSON 结构要求：\n"
            '{\n'
            '  "golden_chapters": [{"chapter": 1, "analysis": "分析内容"}],\n'
            '  "hook_techniques": [{"name": "技法名", "description": "说明", "example": "原文前30字", "hook_type": "chapter_end"}],\n'
            '  "emotional_curve": [{"chapter": 1, "emotion": "紧张", "score": 7.5, "description": "描述"}],\n'
            '  "pacing_analysis": {"fast_count": 5, "slow_count": 3, "avg_tension": 3.2},\n'
            '  "character_arcs": [{"name": "角色名", "arc": "成长轨迹"}],\n'
            '  "writing_style": {"sentence_len": "中等", "dialog_ratio": "40%", "description_density": "高"},\n'
            '  "reusable_patterns": ["套路1", "套路2"],\n'
            '  "genre_tags": ["玄幻", "升级流"],\n'
            '  "summary": "200-400字总评"\n'
            '}\n'
        )

    # ------------------------------------------------------------------
    # 响应解析
    # ------------------------------------------------------------------

    def _parse_response(
        self, content: str, source_title: str, text_length: int
    ) -> AnalysisReport:
        """将 LLM JSON 响应解析为 AnalysisReport。"""
        from utils.json_extractor import parse_llm_json
        try:
            data = parse_llm_json(content, "analyze_report")
        except ValueError as exc:
            raise AnalyzeServiceError(f"LLM 输出非合法 JSON: {exc}") from exc

        # 解析钩子技法
        hooks_raw = data.get("hook_techniques", [])
        hooks = [
            HookTechnique(
                name=h.get("name", "未知"),
                description=h.get("description", ""),
                example=h.get("example", ""),
                hook_type=h.get("hook_type", "chapter_end"),
            )
            for h in hooks_raw
        ]

        # 解析情绪曲线
        curve_raw = data.get("emotional_curve", [])
        curve = [
            EmotionalPoint(
                chapter=ep.get("chapter", 0),
                emotion=ep.get("emotion", ""),
                score=float(ep.get("score", 0)),
                description=ep.get("description", ""),
            )
            for ep in curve_raw
        ]

        return AnalysisReport(
            source_title=source_title,
            source_text_length=text_length,
            golden_chapters=data.get("golden_chapters", []),
            hook_techniques=hooks,
            emotional_curve=curve,
            pacing_analysis=data.get("pacing_analysis", {}),
            character_arcs=data.get("character_arcs", []),
            writing_style=data.get("writing_style", {}),
            reusable_patterns=data.get("reusable_patterns", []),
            genre_tags=data.get("genre_tags", []),
            summary=data.get("summary", ""),
        )
