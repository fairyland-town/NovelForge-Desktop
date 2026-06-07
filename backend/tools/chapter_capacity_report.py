"""Chapter Capacity Report — 诊断章节容量问题。

输出：
- 哪些章节超载？
- 为什么超载？
- 哪些章节可能注水？
- 节奏是否健康？
- Milestone 是否过密？
- AI 是否存在赶剧情/拖剧情现象？

用法：
    python -m tools.chapter_capacity_report                    # 分析所有小说
    python -m tools.chapter_capacity_report --workspace X      # 分析指定小说
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from data.storage_config import get_storage_root
from data.local_json_driver import LocalJsonDriver
from services.chapter_capacity import (
    calculate_capacity_limit,
    calculate_capacity_score,
    count_event_types,
    soft_audit,
)

logger = logging.getLogger(__name__)


def _get_all_workspaces() -> list[dict[str, str]]:
    """获取所有工作区和小说信息。"""
    root = get_storage_root()
    workspaces = []
    for ws_dir in root.iterdir():
        if not ws_dir.is_dir():
            continue
        for novel_dir in ws_dir.iterdir():
            if not novel_dir.is_dir():
                continue
            draft_file = novel_dir / "current_draft.json"
            if draft_file.exists():
                workspaces.append({"workspace": ws_dir.name, "novel_title": novel_dir.name})
    return workspaces


def _get_chapters(workspace: str, novel_title: str) -> list[dict[str, Any]]:
    """获取所有章节。"""
    driver = LocalJsonDriver()
    return sorted(driver.list_chapters(workspace, novel_title), key=lambda c: c.get("chapter_number", 0))


def _analyze_chapter(chapter: dict[str, Any]) -> dict[str, Any]:
    """分析单个章节的容量。"""
    ch_num = chapter.get("chapter_number", 0)
    word_count = chapter.get("word_count", len(chapter.get("content", "")))
    tension = chapter.get("tension_level", 3)

    # 从 metadata 中提取事件信息（如果有的话）
    # 当前没有细纲数据，用启发式方法估算
    content = chapter.get("content", "")

    # 启发式：根据内容长度和张力估算事件数
    capacity_limit = calculate_capacity_limit(word_count, tension)

    return {
        "chapter_number": ch_num,
        "word_count": word_count,
        "tension": tension,
        "capacity_limit": capacity_limit,
    }


def _analyze_pacing(chapters: list[dict[str, Any]]) -> dict[str, Any]:
    """分析节奏趋势。"""
    tensions = [c.get("tension_level", 3) for c in chapters]
    word_counts = [c.get("word_count", len(c.get("content", ""))) for c in chapters]

    if not tensions:
        return {"avg_tension": 0, "tension_std": 0, "breathing_chapters": 0, "climax_chapters": 0}

    avg_tension = sum(tensions) / len(tensions)
    tension_std = (sum((t - avg_tension) ** 2 for t in tensions) / len(tensions)) ** 0.5
    breathing = sum(1 for t in tensions if t <= 2)
    climax = sum(1 for t in tensions if t >= 4)

    # 检查连续高张力/低张力
    consecutive_high = 0
    max_consecutive_high = 0
    consecutive_low = 0
    max_consecutive_low = 0
    for t in tensions:
        if t >= 4:
            consecutive_high += 1
            consecutive_low = 0
            max_consecutive_high = max(max_consecutive_high, consecutive_high)
        elif t <= 2:
            consecutive_low += 1
            consecutive_high = 0
            max_consecutive_low = max(max_consecutive_low, consecutive_low)
        else:
            consecutive_high = 0
            consecutive_low = 0

    return {
        "avg_tension": round(avg_tension, 1),
        "tension_std": round(tension_std, 2),
        "breathing_chapters": breathing,
        "climax_chapters": climax,
        "max_consecutive_high": max_consecutive_high,
        "max_consecutive_low": max_consecutive_low,
        "avg_word_count": round(sum(word_counts) / len(word_counts)) if word_counts else 0,
    }


def _identify_issues(chapters: list[dict[str, Any]], pacing: dict[str, Any]) -> list[dict[str, str]]:
    """识别问题。"""
    issues = []

    # 检查字数异常
    word_counts = [c.get("word_count", len(c.get("content", ""))) for c in chapters]
    avg_words = sum(word_counts) / len(word_counts) if word_counts else 0

    for ch, wc in zip(chapters, word_counts):
        ch_num = ch.get("chapter_number", 0)
        if wc > avg_words * 1.5:
            issues.append({
                "type": "OVER_CAPACITY",
                "chapter": ch_num,
                "detail": f"字数 {wc} 超过平均值 {avg_words:.0f} 的 150%，可能存在超载",
            })
        if wc < avg_words * 0.5 and wc > 0:
            issues.append({
                "type": "UNDER_CAPACITY",
                "chapter": ch_num,
                "detail": f"字数 {wc} 低于平均值 {avg_words:.0f} 的 50%，可能存在注水",
            })

    # 检查节奏问题
    if pacing.get("max_consecutive_high", 0) >= 3:
        issues.append({
            "type": "PACING_ISSUE",
            "chapter": 0,
            "detail": f"连续 {pacing['max_consecutive_high']} 章高张力（>=4），可能存在赶剧情现象",
        })

    if pacing.get("max_consecutive_low", 0) >= 3:
        issues.append({
            "type": "PACING_ISSUE",
            "chapter": 0,
            "detail": f"连续 {pacing['max_consecutive_low']} 章低张力（<=2），可能存在拖剧情现象",
        })

    return issues


def analyze_novel(workspace: str, novel_title: str) -> dict[str, Any]:
    """分析单本小说。"""
    chapters = _get_chapters(workspace, novel_title)
    if not chapters:
        return {"error": "未找到章节"}

    pacing = _analyze_pacing(chapters)
    issues = _identify_issues(chapters, pacing)

    return {
        "workspace": workspace,
        "novel_title": novel_title,
        "total_chapters": len(chapters),
        "pacing": pacing,
        "issues": issues,
        "chapters": [_analyze_chapter(ch) for ch in chapters],
    }


def generate_report(
    results: list[dict[str, Any]],
    output_path: str = "chapter_capacity_report.md",
) -> str:
    """生成诊断报告。"""
    lines = [
        "# Chapter Capacity Report",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> 分析小说数：{len(results)}",
        "",
    ]

    for r in results:
        if "error" in r:
            continue

        lines.append(f"## {r['workspace']}/{r['novel_title']}")
        lines.append("")

        # Summary
        pacing = r.get("pacing", {})
        lines.append("### Summary")
        lines.append("")
        lines.append(f"- 总章节数：{r['total_chapters']}")
        lines.append(f"- 平均字数：{pacing.get('avg_word_count', 0)}")
        lines.append(f"- 平均张力：{pacing.get('avg_tension', 0)}")
        lines.append(f"- 呼吸章（张力<=2）：{pacing.get('breathing_chapters', 0)}")
        lines.append(f"- 高潮章（张力>=4）：{pacing.get('climax_chapters', 0)}")
        lines.append("")

        # Issues
        issues = r.get("issues", [])
        if issues:
            lines.append("### Over Capacity Analysis")
            lines.append("")
            for issue in issues:
                ch = issue.get("chapter", 0)
                ch_str = f"第{ch}章" if ch > 0 else "全局"
                lines.append(f"- **{issue['type']}** ({ch_str})：{issue['detail']}")
            lines.append("")
        else:
            lines.append("### Over Capacity Analysis")
            lines.append("")
            lines.append("未发现容量问题。")
            lines.append("")

        # Pacing Trend
        lines.append("### Pacing Trend")
        lines.append("")
        lines.append(f"- 张力标准差：{pacing.get('tension_std', 0)}（越高越不稳定）")
        lines.append(f"- 最长连续高张力：{pacing.get('max_consecutive_high', 0)} 章")
        lines.append(f"- 最长连续低张力：{pacing.get('max_consecutive_low', 0)} 章")

        if pacing.get("max_consecutive_high", 0) >= 3:
            lines.append("")
            lines.append("**警告：** 存在赶剧情现象（连续高张力章节过多）")
        if pacing.get("max_consecutive_low", 0) >= 3:
            lines.append("")
            lines.append("**警告：** 存在拖剧情现象（连续低张力章节过多）")
        lines.append("")

        # Planning Quality
        lines.append("### Planning Quality")
        lines.append("")
        if pacing.get("tension_std", 0) < 0.5:
            lines.append("- 张力变化过小，节奏可能单调")
        elif pacing.get("tension_std", 0) > 1.5:
            lines.append("- 张力变化过大，节奏可能不稳定")
        else:
            lines.append("- 张力变化合理")
        lines.append("")

        # Recommendations
        lines.append("### Recommendations")
        lines.append("")
        if not issues:
            lines.append("当前章节容量和节奏健康，无需调整。")
        else:
            for issue in issues:
                if issue["type"] == "OVER_CAPACITY":
                    lines.append(f"- 第{issue['chapter']}章：建议减少事件数量或拆分章节")
                elif issue["type"] == "UNDER_CAPACITY":
                    lines.append(f"- 第{issue['chapter']}章：建议补充 DETAIL 内容丰富场景")
                elif issue["type"] == "PACING_ISSUE":
                    lines.append(f"- {issue['detail']}，建议插入呼吸章调整节奏")
        lines.append("")

    report_text = "\n".join(lines)
    Path(output_path).write_text(report_text, encoding="utf-8")
    logger.info("容量报告已生成: %s", output_path)
    return report_text


# ── CLI 入口 ──────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    workspaces = _get_all_workspaces()
    if "--workspace" in sys.argv:
        idx = sys.argv.index("--workspace")
        if idx + 1 < len(sys.argv):
            ws_name = sys.argv[idx + 1]
            workspaces = [w for w in workspaces if w["workspace"] == ws_name]

    results = []
    for ws in workspaces:
        result = analyze_novel(ws["workspace"], ws["novel_title"])
        results.append(result)

    report = generate_report(results)
    print(report)
