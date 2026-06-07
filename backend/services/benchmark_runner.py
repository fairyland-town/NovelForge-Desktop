"""Quality Benchmark Runner — 自动化质量评测工具。

功能：
1. 对现有章节运行 QualityBenchmark，生成基线报告
2. 支持 A/B 对比（有 Registry vs 无 Registry）
3. 输出 markdown 格式的评测报告

用法：
    python -m services.benchmark_runner --all          # 回测所有小说
    python -m services.benchmark_runner --workspace X  # 回测指定小说
    python -m services.benchmark_runner --ab           # A/B 对比模式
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
from services.quality_benchmark import QualityBenchmark, QualityReport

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
                workspaces.append({
                    "workspace": ws_dir.name,
                    "novel_title": novel_dir.name,
                })

    return workspaces


def _get_chapters(workspace: str, novel_title: str) -> list[dict[str, Any]]:
    """获取指定小说的所有章节。"""
    driver = LocalJsonDriver()
    chapters = driver.list_chapters(workspace, novel_title)
    return sorted(chapters, key=lambda c: c.get("chapter_number", 0))


def _get_chapter_content(workspace: str, novel_title: str, chapter_number: int) -> str:
    """获取章节正文。"""
    driver = LocalJsonDriver()
    data = driver.load_chapter(chapter_number, workspace, novel_title)
    if data:
        return data.get("content", "")
    return ""


def run_baseline(
    workspace: str,
    novel_title: str,
) -> list[QualityReport]:
    """对指定小说的所有章节运行 QualityBenchmark。"""
    chapters = _get_chapters(workspace, novel_title)
    if not chapters:
        logger.warning("未找到章节: %s/%s", workspace, novel_title)
        return []

    benchmark = QualityBenchmark(workspace, novel_title)
    reports = []

    for ch in chapters:
        ch_num = ch.get("chapter_number", 0)
        content = _get_chapter_content(workspace, novel_title, ch_num)
        if not content:
            logger.warning("章节 %d 无正文，跳过", ch_num)
            continue

        report = benchmark.evaluate_chapter(ch_num, content)
        reports.append(report)
        logger.info("章节 %d 评分完成: %.1f/10", ch_num, report.overall_score)

    return reports


def run_baseline_all() -> dict[str, list[QualityReport]]:
    """回测所有小说。"""
    workspaces = _get_all_workspaces()
    all_reports = {}

    for ws in workspaces:
        key = f"{ws['workspace']}/{ws['novel_title']}"
        logger.info("回测: %s", key)
        reports = run_baseline(ws["workspace"], ws["novel_title"])
        all_reports[key] = reports

    return all_reports


def generate_report(
    all_reports: dict[str, list[QualityReport]],
    output_path: str = "benchmark_baseline.md",
) -> str:
    """生成 markdown 格式的评测报告。"""
    lines = [
        "# Quality Benchmark Baseline Report",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> 评测小说数：{len(all_reports)}",
        f"> 总章节数：{sum(len(r) for r in all_reports.values())}",
        "",
    ]

    # 总览表格
    lines.append("## 总览")
    lines.append("")
    lines.append("| 小说 | 章节数 | 综合评分 | 人物一致性 | 关系一致性 | 冲突延续性 | 伏笔回收率 | 剧情推进率 |")
    lines.append("|------|--------|---------|-----------|-----------|-----------|-----------|-----------|")

    for key, reports in all_reports.items():
        if not reports:
            continue

        avg_overall = sum(r.overall_score for r in reports) / len(reports)
        dim_scores = {}
        for r in reports:
            for d in r.dimensions:
                dim_scores.setdefault(d.name, []).append(d.score)

        avg_dims = {name: sum(scores) / len(scores) for name, scores in dim_scores.items()}

        lines.append(
            f"| {key} | {len(reports)} | {avg_overall:.1f} | "
            f"{avg_dims.get('人物一致性', 0):.1f} | "
            f"{avg_dims.get('关系一致性', 0):.1f} | "
            f"{avg_dims.get('冲突延续性', 0):.1f} | "
            f"{avg_dims.get('伏笔回收率', 0):.1f} | "
            f"{avg_dims.get('剧情推进率', 0):.1f} |"
        )

    lines.append("")

    # 每个小说的详细报告
    for key, reports in all_reports.items():
        if not reports:
            continue

        lines.append(f"## {key}")
        lines.append("")
        lines.append("| 章节 | 综合 | 人物 | 关系 | 冲突 | 伏笔 | 推进 |")
        lines.append("|------|------|------|------|------|------|------|")

        for r in reports:
            dim_scores = {d.name: d.score for d in r.dimensions}
            lines.append(
                f"| {r.chapter_number} | {r.overall_score:.1f} | "
                f"{dim_scores.get('人物一致性', 0):.1f} | "
                f"{dim_scores.get('关系一致性', 0):.1f} | "
                f"{dim_scores.get('冲突延续性', 0):.1f} | "
                f"{dim_scores.get('伏笔回收率', 0):.1f} | "
                f"{dim_scores.get('剧情推进率', 0):.1f} |"
            )

        lines.append("")

        # 建议汇总
        all_suggestions = []
        for r in reports:
            for d in r.dimensions:
                all_suggestions.extend(d.suggestions)

        if all_suggestions:
            lines.append("### 改进建议")
            lines.append("")
            # 去重并取前10条
            unique_suggestions = list(dict.fromkeys(all_suggestions))[:10]
            for s in unique_suggestions:
                lines.append(f"- {s}")
            lines.append("")

    report_text = "\n".join(lines)

    # 写入文件
    output = Path(output_path)
    output.write_text(report_text, encoding="utf-8")
    logger.info("报告已生成: %s", output_path)

    return report_text


def run_ab_comparison(
    workspace: str,
    novel_title: str,
) -> dict[str, Any]:
    """A/B 对比：有 Registry vs 无 Registry。

    通过检查 Registry 数据是否存在来判断。
    如果 Registry 为空，则无法进行有意义的对比。
    """
    from state.state_manager import StateManager

    sm = StateManager(workspace, novel_title)

    # 检查 Registry 数据
    story_reg = sm.get_story_registry()
    rel_reg = sm.get_relationship_registry()
    char_reg = sm.get_character_registry()

    story_data = story_reg._load()
    rel_data = rel_reg._load()

    has_story_data = bool(
        story_data.get("active_conflicts")
        or story_data.get("dramatic_questions")
        or story_data.get("future_targets")
    )
    has_rel_data = bool(rel_data.get("relations"))
    has_char_data = bool(char_reg.get_all())

    result = {
        "workspace": workspace,
        "novel_title": novel_title,
        "has_story_data": has_story_data,
        "has_rel_data": has_rel_data,
        "has_char_data": has_char_data,
        "can_compare": has_story_data or has_rel_data,
    }

    if not result["can_compare"]:
        result["message"] = "Registry 数据不足，无法进行 A/B 对比。请先运行几章生成以积累数据。"
        return result

    # 运行当前状态的评分
    reports_with_registry = run_baseline(workspace, novel_title)

    if reports_with_registry:
        avg_with = sum(r.overall_score for r in reports_with_registry) / len(reports_with_registry)
        result["avg_score_with_registry"] = avg_with
        result["chapters_evaluated"] = len(reports_with_registry)

        # 各维度平均分
        dim_scores = {}
        for r in reports_with_registry:
            for d in r.dimensions:
                dim_scores.setdefault(d.name, []).append(d.score)
        result["dimensions_with_registry"] = {
            name: sum(scores) / len(scores) for name, scores in dim_scores.items()
        }

    return result


# ── CLI 入口 ──────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    if "--all" in sys.argv:
        reports = run_baseline_all()
        generate_report(reports)
    elif "--ab" in sys.argv:
        workspaces = _get_all_workspaces()
        for ws in workspaces:
            result = run_ab_comparison(ws["workspace"], ws["novel_title"])
            print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("用法:")
        print("  python -m services.benchmark_runner --all    # 回测所有小说")
        print("  python -m services.benchmark_runner --ab     # A/B 对比")
