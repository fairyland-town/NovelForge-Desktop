"""Registry ROI Report — 量化 Registry 的真实收益。

对比模式：
- Registry ON：使用当前 QualityBenchmark 评分
- Registry OFF：清空 Registry 后评分（模拟无 Registry 场景）

输出：registry_roi_report.md

用法：
    python -m tools.registry_roi_report                    # 回测所有小说
    python -m tools.registry_roi_report --workspace X      # 回测指定小说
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
from services.metrics_collector import MetricsCollector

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


def _evaluate_with_registry(
    workspace: str, novel_title: str, chapters: list[dict]
) -> list[QualityReport]:
    """Registry ON 评分。"""
    benchmark = QualityBenchmark(workspace, novel_title)
    reports = []

    for ch in chapters:
        ch_num = ch.get("chapter_number", 0)
        content = _get_chapter_content(workspace, novel_title, ch_num)
        if not content:
            continue
        report = benchmark.evaluate_chapter(ch_num, content)
        reports.append(report)

    return reports


def _evaluate_without_registry(
    workspace: str, novel_title: str, chapters: list[dict]
) -> list[QualityReport]:
    """Registry OFF 评分（清空 Registry 后评分）。

    注意：这只是模拟无 Registry 场景，实际 Registry 数据未被删除。
    QualityBenchmark 在 Registry 为空时返回默认基础分（7.0）。
    """
    from unittest.mock import patch, MagicMock

    # 创建一个空的 StateManager mock
    class EmptyRegistry:
        def get_all(self): return {}
        def get(self, name): return None
        def get_states(self, names): return []
        def build_context_for_chapter(self, *args, **kwargs): return ""

    class EmptyStoryRegistry:
        def get_active_conflicts(self): return []
        def get_dramatic_questions(self): return []
        def get_future_targets(self): return []

    class EmptyRelationshipRegistry:
        def get_relations_for(self, name): return []

    class EmptyForeshadowingService:
        def get_open_items(self): return []

    # 临时替换 Registry 返回空数据
    reports = []
    for ch in chapters:
        ch_num = ch.get("chapter_number", 0)
        content = _get_chapter_content(workspace, novel_title, ch_num)
        if not content:
            continue

        # 创建一个使用空 Registry 的 benchmark
        with patch("state.state_manager.StateManager") as MockSM:
            mock_sm = MagicMock()
            mock_sm.get_character_registry.return_value = EmptyRegistry()
            mock_sm.get_story_registry.return_value = EmptyStoryRegistry()
            mock_sm.get_relationship_registry.return_value = EmptyRelationshipRegistry()
            MockSM.return_value = mock_sm

            with patch("services.quality_benchmark.StateManager", return_value=mock_sm):
                benchmark = QualityBenchmark(workspace, novel_title)
                # 覆盖内部 StateManager
                benchmark._sm = mock_sm
                report = benchmark.evaluate_chapter(ch_num, content)
                reports.append(report)

    return reports


def _calculate_avg_scores(reports: list[QualityReport]) -> dict[str, float]:
    """计算各维度平均分。"""
    if not reports:
        return {}

    dim_scores: dict[str, list[float]] = {}
    for r in reports:
        for d in r.dimensions:
            dim_scores.setdefault(d.name, []).append(d.score)

    return {name: sum(scores) / len(scores) for name, scores in dim_scores.items()}


def _get_metrics_summary(workspace: str, novel_title: str) -> dict[str, Any]:
    """获取生成指标摘要。"""
    try:
        from state.state_manager import StateManager
        sm = StateManager(workspace, novel_title)
        collector = MetricsCollector(sm.storage, workspace, novel_title)
        return collector.get_summary()
    except Exception:
        return {}


def run_roi_analysis(workspace: str, novel_title: str) -> dict[str, Any]:
    """运行 ROI 分析。"""
    chapters = _get_chapters(workspace, novel_title)
    if not chapters:
        return {"error": "未找到章节"}

    logger.info("分析: %s/%s (%d 章)", workspace, novel_title, len(chapters))

    # Registry ON
    reports_on = _evaluate_with_registry(workspace, novel_title, chapters)
    scores_on = _calculate_avg_scores(reports_on)
    overall_on = sum(r.overall_score for r in reports_on) / len(reports_on) if reports_on else 0

    # Registry OFF
    reports_off = _evaluate_without_registry(workspace, novel_title, chapters)
    scores_off = _calculate_avg_scores(reports_off)
    overall_off = sum(r.overall_score for r in reports_off) / len(reports_off) if reports_off else 0

    # 指标
    metrics = _get_metrics_summary(workspace, novel_title)

    # 计算增益
    gains = {}
    for dim in scores_on:
        on = scores_on.get(dim, 0)
        off = scores_off.get(dim, 0)
        if off > 0:
            gains[dim] = {"on": round(on, 1), "off": round(off, 1), "gain": round(on - off, 1), "pct": round((on - off) / off * 100, 1)}
        else:
            gains[dim] = {"on": round(on, 1), "off": 0, "gain": round(on, 1), "pct": 0}

    return {
        "workspace": workspace,
        "novel_title": novel_title,
        "chapters_evaluated": len(chapters),
        "overall_on": round(overall_on, 1),
        "overall_off": round(overall_off, 1),
        "overall_gain": round(overall_on - overall_off, 1),
        "overall_pct": round((overall_on - overall_off) / overall_off * 100, 1) if overall_off > 0 else 0,
        "dimensions": gains,
        "metrics": metrics,
    }


def generate_roi_report(
    results: list[dict[str, Any]],
    output_path: str = "registry_roi_report.md",
) -> str:
    """生成 ROI 报告。"""
    lines = [
        "# Registry ROI Report",
        "",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"> 分析小说数：{len(results)}",
        "",
    ]

    # 总览
    lines.append("## 总览")
    lines.append("")
    lines.append("| 小说 | 章节数 | Registry OFF | Registry ON | 增益 | 增益% |")
    lines.append("|------|--------|-------------|-------------|------|-------|")

    for r in results:
        if "error" in r:
            continue
        lines.append(
            f"| {r['workspace']}/{r['novel_title']} | {r['chapters_evaluated']} | "
            f"{r['overall_off']} | {r['overall_on']} | "
            f"+{r['overall_gain']} | +{r['overall_pct']}% |"
        )

    lines.append("")

    # 各维度详情
    for r in results:
        if "error" in r:
            continue

        lines.append(f"## {r['workspace']}/{r['novel_title']}")
        lines.append("")
        lines.append("| 维度 | Registry OFF | Registry ON | 增益 | 增益% |")
        lines.append("|------|-------------|-------------|------|-------|")

        for dim, data in r.get("dimensions", {}).items():
            lines.append(
                f"| {dim} | {data['off']} | {data['on']} | "
                f"+{data['gain']} | +{data['pct']}% |"
            )

        lines.append("")

        # Token 成本
        metrics = r.get("metrics", {})
        if metrics.get("count", 0) > 0:
            lines.append("### Token 成本")
            lines.append("")
            lines.append(f"- 平均耗时：{metrics.get('avg_elapsed', 0)} 秒/章")
            lines.append(f"- 平均 Prompt Token：{metrics.get('avg_prompt_tokens', 0)}")
            lines.append(f"- 平均 Output Token：{metrics.get('avg_completion_tokens', 0)}")
            lines.append(f"- 平均总 Token：{metrics.get('avg_total_tokens', 0)}")
            lines.append("")

    # ROI 结论
    lines.append("## ROI 结论")
    lines.append("")

    valid_results = [r for r in results if "error" not in r]
    if not valid_results:
        lines.append("无有效数据。")
        report_text = "\n".join(lines)
        Path(output_path).write_text(report_text, encoding="utf-8")
        return report_text

    avg_gain = sum(r.get("overall_gain", 0) for r in valid_results) / len(valid_results)
    avg_pct = sum(r.get("overall_pct", 0) for r in valid_results) / len(valid_results)

    lines.append(f"- 平均综合增益：+{avg_gain:.1f} 分")
    lines.append(f"- 平均增益百分比：+{avg_pct:.1f}%")

    if avg_pct >= 15:
        lines.append("")
        lines.append("**结论：ROI 明显（增益 >15%），建议继续投入 Registry 开发。**")
    elif avg_pct >= 10:
        lines.append("")
        lines.append("**结论：ROI 中等（增益 10-15%），建议优化 Registry 质量后再继续。**")
    else:
        lines.append("")
        lines.append("**结论：ROI 不明显（增益 <10%），建议暂停 Registry 开发，先优化提取质量。**")

    report_text = "\n".join(lines)

    output = Path(output_path)
    output.write_text(report_text, encoding="utf-8")
    logger.info("ROI 报告已生成: %s", output_path)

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
        result = run_roi_analysis(ws["workspace"], ws["novel_title"])
        results.append(result)

    report = generate_roi_report(results)
    print(report)
