"""一致性校验器 — 生成后校验新章节与角色状态、timeline、世界观的一致性。

不阻塞生成流程，异步执行。
发现不一致时记录到 consistency_log.json，前端可展示警告。
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from engine.llm_client import LLMClient, LLMClientError

logger = logging.getLogger(__name__)


@dataclass
class ConsistencyIssue:
    """单条一致性问题。"""
    severity: str               # warning / error
    category: str               # character_state / timeline / world_rule / plot_hole
    description: str            # 问题描述
    chapter_number: int         # 出问题的章节号
    suggestion: str = ""        # 修复建议


@dataclass
class ValidationResult:
    """校验结果。"""
    consistent: bool
    issues: list[ConsistencyIssue] = field(default_factory=list)
    chapter_number: int = 0
    checked_at: str = ""


class ConsistencyValidator:
    """一致性校验器。"""

    def __init__(self, llm_client: LLMClient | None = None) -> None:
        self._llm = llm_client or LLMClient()

    async def validate_chapter(
        self,
        chapter_content: str,
        chapter_number: int,
        character_states: str = "",
        recent_timeline: str = "",
        world_rules: str = "",
    ) -> ValidationResult:
        """校验新章节的一致性。

        Args:
            chapter_content: 新章节正文（截取前 4000 字）
            chapter_number: 章节号
            character_states: 角色状态上下文文本
            recent_timeline: 最近 timeline 上下文文本
            world_rules: 世界观核心规则文本

        Returns:
            ValidationResult
        """
        if not chapter_content.strip():
            return ValidationResult(consistent=True, chapter_number=chapter_number)

        system_prompt = (
            "你是一位严谨的小说编辑，专门检查小说的一致性问题。"
            "请仔细比对以下内容，找出任何矛盾或不合理之处。\n\n"
            "检查维度：\n"
            "1. 角色状态一致性 — 角色的实力、伤势、物品、位置是否与记录矛盾\n"
            "2. 时间线一致性 — 本章事件是否与之前章节的既定事实矛盾\n"
            "3. 世界观一致性 — 是否违反了已建立的世界规则\n"
            "4. 剧情逻辑 — 是否存在明显的剧情漏洞\n\n"
            "如果没有发现问题，返回 {\"consistent\": true, \"issues\": []}\n"
            "如果发现问题，返回具体问题列表。\n\n"
            "请严格按 JSON 格式输出，不要包含 Markdown 代码块标记：\n"
            '{"consistent": true/false, '
            '"issues": [{"severity":"warning/error", "category":"character_state/timeline/world_rule/plot_hole", '
            '"description":"问题描述", "suggestion":"修复建议"}]}'
        )

        context_parts = []
        if character_states:
            context_parts.append(f"【角色状态记录】\n{character_states[:1500]}")
        if recent_timeline:
            context_parts.append(f"【近期时间线】\n{recent_timeline[:1500]}")
        if world_rules:
            context_parts.append(f"【世界观规则】\n{world_rules[:800]}")
        context_parts.append(f"【待校验章节·第 {chapter_number} 章】\n{chapter_content[:4000]}")

        user_prompt = "\n\n".join(context_parts)

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.warning("一致性校验 LLM 调用失败: %s", exc)
            return ValidationResult(consistent=True, chapter_number=chapter_number)

        data = self._parse_json(raw)
        issues = []
        for issue_data in data.get("issues", []):
            issues.append(ConsistencyIssue(
                severity=issue_data.get("severity", "warning"),
                category=issue_data.get("category", "unknown"),
                description=issue_data.get("description", ""),
                chapter_number=chapter_number,
                suggestion=issue_data.get("suggestion", ""),
            ))

        return ValidationResult(
            consistent=data.get("consistent", True),
            issues=issues,
            chapter_number=chapter_number,
            checked_at=datetime.now(timezone.utc).isoformat(),
        )

    @staticmethod
    def _parse_json(raw: str) -> dict:
        """安全解析 LLM 返回的 JSON。"""
        import re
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
            logger.warning("一致性校验 JSON 解析失败: %s", raw[:200])
            return {"consistent": True, "issues": []}


class ConsistencyLog:
    """一致性校验日志 — 持久化校验结果。"""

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

    def add_result(self, result: ValidationResult) -> None:
        """添加校验结果到日志。"""
        if result.consistent:
            return  # 一致的不记录
        entry = {
            "chapter_number": result.chapter_number,
            "checked_at": result.checked_at,
            "issues": [asdict(issue) for issue in result.issues],
        }
        self._entries.append(entry)
        # 只保留最近 100 条
        if len(self._entries) > 100:
            self._entries = self._entries[-100:]
        self.save()

    def get_issues_for_chapter(self, chapter_number: int) -> list[dict]:
        """获取指定章节的校验问题。"""
        for entry in self._entries:
            if entry.get("chapter_number") == chapter_number:
                return entry.get("issues", [])
        return []

    def get_recent_issues(self, limit: int = 10) -> list[dict]:
        """获取最近的校验问题。"""
        return self._entries[-limit:]

    def get_unresolved_count(self) -> int:
        """获取未解决问题总数。"""
        count = 0
        for entry in self._entries:
            count += len(entry.get("issues", []))
        return count


def get_consistency_log(workspace: str, novel_title: str) -> ConsistencyLog:
    """获取一致性校验日志实例。"""
    from data.local_json_driver import _novel_dir
    path = _novel_dir(workspace, novel_title) / "consistency_log.json"
    return ConsistencyLog(path)


async def validate_and_log(
    chapter_content: str,
    chapter_number: int,
    character_states: str = "",
    recent_timeline: str = "",
    world_rules: str = "",
    workspace: str = "",
    novel_title: str = "",
    llm_client: LLMClient | None = None,
) -> ValidationResult:
    """校验并记录结果的便捷函数。"""
    validator = ConsistencyValidator(llm_client)
    result = await validator.validate_chapter(
        chapter_content=chapter_content,
        chapter_number=chapter_number,
        character_states=character_states,
        recent_timeline=recent_timeline,
        world_rules=world_rules,
    )
    if not result.consistent:
        log = get_consistency_log(workspace, novel_title)
        log.add_result(result)
        logger.warning(
            "一致性校验发现问题: 第%d章, %d 个问题",
            chapter_number, len(result.issues),
        )
    return result
