"""拆文分析库 — 存储拆文分析结果，支持选择/取消选择注入到生成。

存储：{storage_root}/{workspace}/{novel_title}/analysis_library.json
格式：{"version": 1, "reports": [...]}
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class AnalysisLibrary:
    """拆文分析库 — 每小说独立，JSON 文件持久化。"""

    def __init__(self, filepath: Path) -> None:
        self._path = filepath
        self._reports: list[dict[str, Any]] = []
        self._load()

    # ── 持久化 ──────────────────────────────────────────

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._reports = data.get("reports", [])
            logger.info("分析库加载成功: %d 条报告", len(self._reports))
        except (json.JSONDecodeError, OSError, TypeError) as exc:
            logger.warning("分析库加载失败: %s", exc)

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "reports": self._reports}
        tmp_path = self._path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        os.replace(tmp_path, self._path)

    # ── CRUD ──────────────────────────────────────────

    def add(self, report: dict[str, Any]) -> str:
        """添加一条分析报告，返回 ID。"""
        report_id = report.get("id") or f"analysis_{uuid4().hex[:8]}"
        report["id"] = report_id
        report.setdefault("selected", False)
        report.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        self._reports.append(report)
        self.save()
        logger.info("分析报告已保存: %s (%s)", report.get("source_title", ""), report_id)
        return report_id

    def get_all(self) -> list[dict[str, Any]]:
        """获取所有报告。"""
        return list(self._reports)

    def get_selected(self) -> list[dict[str, Any]]:
        """获取所有已选中的报告。"""
        return [r for r in self._reports if r.get("selected", False)]

    def get_by_id(self, report_id: str) -> dict[str, Any] | None:
        """按 ID 获取报告。"""
        for r in self._reports:
            if r.get("id") == report_id:
                return r
        return None

    def set_selected(self, report_id: str, selected: bool) -> bool:
        """设置报告的选中状态。返回是否成功。"""
        for r in self._reports:
            if r.get("id") == report_id:
                r["selected"] = selected
                self.save()
                logger.info("报告 %s 选中状态: %s", report_id, selected)
                return True
        return False

    def delete(self, report_id: str) -> bool:
        """删除报告。返回是否成功。"""
        before = len(self._reports)
        self._reports = [r for r in self._reports if r.get("id") != report_id]
        if len(self._reports) < before:
            self.save()
            logger.info("报告已删除: %s", report_id)
            return True
        return False

    # ── 风格参考格式化（注入 Prompt 用） ──────────────────

    def build_style_references(self, max_chars: int = 1500) -> str:
        """将选中的报告格式化为风格参考块，用于注入 Prompt。

        Args:
            max_chars: 最大字符数，防止 Prompt 过长。

        Returns:
            格式化的风格参考文本，无选中时返回空字符串。
        """
        selected = self.get_selected()
        if not selected:
            return ""

        blocks: list[str] = []
        for report in selected:
            block = self._format_single_report(report)
            blocks.append(block)

        result = "\n\n".join(blocks)
        if len(result) > max_chars:
            result = result[:max_chars] + "\n...(风格参考已截断)"
        return result

    def _format_single_report(self, report: dict[str, Any]) -> str:
        """格式化单条报告为可读文本。"""
        title = report.get("source_title", "未知来源")
        lines: list[str] = []
        lines.append(f"【风格参考 — 来自《{title}》拆文分析】")

        # 文风
        style = report.get("writing_style", {})
        if style:
            parts = []
            if style.get("sentence_len"):
                parts.append(f"句长：{style['sentence_len']}")
            if style.get("dialog_ratio"):
                parts.append(f"对话比例：{style['dialog_ratio']}")
            if style.get("description_density"):
                parts.append(f"描写密度：{style['description_density']}")
            if parts:
                lines.append("文风：" + "，".join(parts))

        # 节奏
        pacing = report.get("pacing_analysis", {})
        if pacing:
            if pacing.get("avg_tension"):
                lines.append(f"平均张力：{pacing['avg_tension']}")

        # 可复用套路
        patterns = report.get("reusable_patterns", [])
        if patterns:
            lines.append("可复用套路：")
            for p in patterns[:5]:
                lines.append(f"  - {p}")

        # 钩子技法
        hooks = report.get("hook_techniques", [])
        if hooks:
            hook_names = [h.get("name", "") for h in hooks[:3] if h.get("name")]
            if hook_names:
                lines.append(f"常用钩子：{'、'.join(hook_names)}")

        # 总评摘要
        summary = report.get("summary", "")
        if summary:
            lines.append(f"总评：{summary[:200]}")

        return "\n".join(lines)


# ── 工厂函数 ──────────────────────────────────────────

def get_analysis_library(workspace: str, novel_title: str) -> AnalysisLibrary:
    """获取分析库实例。"""
    from data.local_json_driver import _novel_dir
    path = _novel_dir(workspace, novel_title) / "analysis_library.json"
    return AnalysisLibrary(path)
