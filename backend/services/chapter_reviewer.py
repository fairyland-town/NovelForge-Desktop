"""章节审核员 — 生成后以独立编辑视角审核新章节质量。

五个审核维度：
1. arc_alignment — 弧线合规性（高权重）
2. continuity — 连续性（高权重）
3. plot_holes — 剧情合理性（高权重）
4. character_consistency — 角色一致性（中权重）
5. transition_natural — 衔接自然度（中权重）

非阻塞设计，不改变现有生成流程。
"""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from engine.llm_client import LLMClient, LLMClientError
from engine.prompt_manager import PromptManager
from shared.schemas import ReviewDimension, ReviewResult

logger = logging.getLogger(__name__)

# 高权重维度 — 这些维度分数 < 50 时直接判定不通过
_HIGH_WEIGHT_DIMS = {"arc_alignment", "continuity", "plot_holes"}

# 维度权重（用于计算加权总分）
_DIM_WEIGHTS = {
    "arc_alignment": 1.5,
    "continuity": 1.5,
    "plot_holes": 1.5,
    "character_consistency": 1.0,
    "transition_natural": 1.0,
}


class ChapterReviewer:
    """章节审核员 — 独立 LLM 调用，以编辑视角审核章节质量。"""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self._llm = llm_client or LLMClient()
        self._pm = PromptManager()

    async def review(
        self,
        chapter_content: str,
        chapter_number: int,
        recent_summaries: str = "",
        arc_context: str = "",
        character_states: str = "",
        world_rules: str = "",
    ) -> ReviewResult:
        """审核新生成的章节。

        Args:
            chapter_content: 新章节正文（截取前 4000 字）
            chapter_number: 章节号
            recent_summaries: 前 3 章摘要（检查连续性和衔接）
            arc_context: 当前弧线/卷设定信息
            character_states: 角色当前状态上下文
            world_rules: 世界观核心规则

        Returns:
            ReviewResult 包含五维度评分和综合判定
        """
        if not chapter_content.strip():
            return ReviewResult(
                passed=True,
                total_score=100,
                summary="空章节，跳过审核",
                chapter_number=chapter_number,
            )

        system_prompt, user_prompt = self._pm.build_chapter_review_prompt(
            chapter_content=chapter_content,
            chapter_number=chapter_number,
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
            logger.warning("章节审核 LLM 调用失败: %s", exc)
            # 审核失败不阻塞流程，默认通过
            return ReviewResult(
                passed=True,
                total_score=0,
                summary=f"审核失败（{exc}），默认通过",
                chapter_number=chapter_number,
                checked_at=datetime.now(timezone.utc).isoformat(),
            )

        return self._parse_review_result(raw, chapter_number)

    async def review_and_validate(
        self,
        chapter_content: str,
        chapter_number: int,
        recent_summaries: str = "",
        arc_context: str = "",
        character_states: str = "",
        world_rules: str = "",
        recent_timeline: str = "",
    ) -> dict:
        """合并章节审核与一致性校验为单次 LLM 调用。

        替代原 ChapterReviewer.review() + ConsistencyValidator.validate_chapter()。

        Returns:
            {"review": ReviewResult, "consistency": {"consistent": bool, "issues": [...]}}
        """
        if not chapter_content.strip():
            return {
                "review": ReviewResult(
                    passed=True, total_score=100, summary="空章节，跳过审核",
                    chapter_number=chapter_number,
                ),
                "consistency": {"consistent": True, "issues": []},
            }

        system_prompt = (
            "你是一位严谨的小说编辑，同时承担「质量审核」和「一致性校验」两项任务。\n\n"
            "【质量审核 — 五维度评分】\n"
            "1. arc_alignment — 弧线合规性（高权重）\n"
            "2. continuity — 连续性（高权重）\n"
            "3. plot_holes — 剧情合理性（高权重）\n"
            "4. character_consistency — 角色一致性（中权重）\n"
            "5. transition_natural — 衔接自然度（中权重）\n"
            "每维度 0-100 分，低于 50 的高权重维度直接判定不通过。总分 < 70 也不通过。\n\n"
            "【一致性校验 — 四维度检查】\n"
            "1. 角色状态一致性 — 实力、伤势、物品、位置是否矛盾\n"
            "2. 时间线一致性 — 本章事件是否与既定事实矛盾\n"
            "3. 世界观一致性 — 是否违反已建立的世界规则\n"
            "4. 剧情逻辑 — 是否存在明显剧情漏洞\n\n"
            "请严格按以下 JSON 格式输出，不要包含 Markdown 代码块标记：\n"
            '{"review": {"total_score": 数字, "passed": true/false, "summary": "整体评价", '
            '"dimensions": [{"name":"维度名","score":分数,"issues":["问题1"]}]}, '
            '"consistency": {"consistent": true/false, '
            '"issues": [{"severity":"warning/error","category":"类别","description":"描述","suggestion":"建议"}]}}'
        )

        context_parts = []
        if character_states:
            context_parts.append(f"【角色状态记录】\n{character_states}")
        if recent_timeline:
            context_parts.append(f"【近期时间线】\n{recent_timeline}")
        if world_rules:
            context_parts.append(f"【世界观规则】\n{world_rules}")
        if recent_summaries:
            context_parts.append(f"【前3章摘要】\n{recent_summaries}")
        if arc_context:
            context_parts.append(f"【当前弧线上下文】\n{arc_context}")
        context_parts.append(f"【待校验章节·第 {chapter_number} 章】\n{chapter_content}")

        user_prompt = "\n\n".join(context_parts)

        try:
            raw, _usage = await self._llm.generate(prompt=user_prompt, system_prompt=system_prompt)
        except LLMClientError as exc:
            logger.warning("审核+校验 LLM 调用失败: %s", exc)
            return {
                "review": ReviewResult(
                    passed=True, total_score=0,
                    summary=f"审核失败（{exc}），默认通过",
                    chapter_number=chapter_number,
                    checked_at=datetime.now(timezone.utc).isoformat(),
                ),
                "consistency": {"consistent": True, "issues": []},
            }

        data = self._parse_json(raw)

        # 解析 review 部分
        review_data = data.get("review", {})
        review_result = self._parse_review_result_dict(review_data, chapter_number)

        # 解析 consistency 部分
        consistency_data = data.get("consistency", {"consistent": True, "issues": []})

        return {
            "review": review_result,
            "consistency": consistency_data,
        }

    def _parse_review_result_dict(self, data: dict, chapter_number: int) -> ReviewResult:
        """从已解析的 dict 构建 ReviewResult。"""
        dimensions = []
        for dim_data in data.get("dimensions", []):
            dim = ReviewDimension(
                name=dim_data.get("name", "unknown"),
                score=max(0, min(100, dim_data.get("score", 0))),
                issues=dim_data.get("issues", []),
            )
            dimensions.append(dim)

        total_score = data.get("total_score", 0)
        if not (0 <= total_score <= 100) and dimensions:
            total_score = self._calculate_weighted_score(dimensions)

        passed = data.get("passed", True)
        if dimensions:
            for dim in dimensions:
                if dim.name in _HIGH_WEIGHT_DIMS and dim.score < 50:
                    passed = False
                    break
            if total_score < 70:
                passed = False

        return ReviewResult(
            passed=passed,
            total_score=total_score,
            summary=data.get("summary", ""),
            dimensions=dimensions,
            chapter_number=chapter_number,
            checked_at=datetime.now(timezone.utc).isoformat(),
        )

    def _parse_review_result(self, raw: str, chapter_number: int) -> ReviewResult:
        """解析 LLM 返回的审核 JSON。"""
        data = self._parse_json(raw)

        # 解析各维度
        dimensions = []
        for dim_data in data.get("dimensions", []):
            dim = ReviewDimension(
                name=dim_data.get("name", "unknown"),
                score=max(0, min(100, dim_data.get("score", 0))),
                issues=dim_data.get("issues", []),
            )
            dimensions.append(dim)

        # 计算加权总分（如果 LLM 没返回或返回不合理值）
        total_score = data.get("total_score", 0)
        if not (0 <= total_score <= 100) and dimensions:
            total_score = self._calculate_weighted_score(dimensions)

        # 判定是否通过
        passed = data.get("passed", True)
        if dimensions:
            # 任一高权重维度 < 50 → 不通过
            for dim in dimensions:
                if dim.name in _HIGH_WEIGHT_DIMS and dim.score < 50:
                    passed = False
                    break
            # 总分 < 70 → 不通过
            if total_score < 70:
                passed = False

        return ReviewResult(
            passed=passed,
            total_score=total_score,
            summary=data.get("summary", ""),
            dimensions=dimensions,
            chapter_number=chapter_number,
            checked_at=datetime.now(timezone.utc).isoformat(),
        )

    @staticmethod
    def _calculate_weighted_score(dimensions: list[ReviewDimension]) -> int:
        """根据维度权重计算加权总分。"""
        total_weight = 0.0
        weighted_sum = 0.0
        for dim in dimensions:
            w = _DIM_WEIGHTS.get(dim.name, 1.0)
            weighted_sum += dim.score * w
            total_weight += w
        if total_weight == 0:
            return 0
        return int(round(weighted_sum / total_weight))

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """安全解析 LLM 返回的 JSON。"""
        cleaned = raw.strip()
        m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", cleaned, re.DOTALL)
        if m:
            cleaned = m.group(1).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
        try:
            fixed = cleaned.replace("'", '"')
            fixed = re.sub(r",(\s*[}\]])", r"\1", fixed)
            return json.loads(fixed)
        except json.JSONDecodeError:
            logger.warning("章节审核 JSON 解析失败: %s", raw[:200])
            return {}


class ReviewLog:
    """审核日志 — 持久化审核结果。"""

    def __init__(self, log_path: Path) -> None:
        self._path = log_path
        self._entries: list[dict] = []
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._entries = data.get("entries", [])
        except (json.JSONDecodeError, OSError):
            pass

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "entries": self._entries}
        tmp_path = self._path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        os.replace(tmp_path, self._path)

    def add_result(self, result: ReviewResult) -> None:
        """添加审核结果到日志。"""
        entry = {
            "chapter_number": result.chapter_number,
            "passed": result.passed,
            "total_score": result.total_score,
            "summary": result.summary,
            "dimensions": [asdict(d) for d in result.dimensions],
            "checked_at": result.checked_at,
        }
        self._entries.append(entry)
        # 只保留最近 50 条
        if len(self._entries) > 50:
            self._entries = self._entries[-50:]
        self.save()

    def get_result_for_chapter(self, chapter_number: int) -> dict | None:
        """获取指定章节的审核结果。"""
        for entry in reversed(self._entries):
            if entry.get("chapter_number") == chapter_number:
                return entry
        return None

    def get_recent_results(self, limit: int = 10) -> list[dict]:
        """获取最近的审核结果。"""
        return self._entries[-limit:]


def get_review_log(workspace: str, novel_title: str) -> ReviewLog:
    """获取审核日志实例。"""
    from data.local_json_driver import _novel_dir
    path = _novel_dir(workspace, novel_title) / "review_log.json"
    return ReviewLog(path)
