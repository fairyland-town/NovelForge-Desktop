"""章节容量控制系统 — 管理单章事件密度。

核心原则：
- 不限制小说规划，只限制单章承载容量
- LLM 层负责创作，Audit 层负责质量
- 用户编辑后的细纲不自动重生成

容量模型：
- MAIN_EVENT 权重 3（推进剧情）
- SIDE_EVENT 权重 1（辅助内容）
- DETAIL 权重 0.2（细节描写）
- capacity_limit = (words_per_chapter / 600) × tension_multiplier

审计状态：
- PASS — 容量合规
- AUTO_FIXED — 轻度违规，已自动修复
- FAIL — 严重违规，需要用户修改

用法：
    from services.chapter_capacity import soft_audit, hard_audit, calculate_capacity_limit
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# ── 事件权重 ──────────────────────────────────────────

EVENT_WEIGHTS = {
    "MAIN_EVENT": 3.0,
    "SIDE_EVENT": 1.0,
    "DETAIL": 0.2,
}

# ── 张力系数 ──────────────────────────────────────────

TENSION_MULTIPLIER = {
    1: 0.8,
    2: 0.9,
    3: 1.0,
    4: 1.2,
    5: 1.4,
}


def calculate_capacity_limit(words_per_chapter: int, chapter_tension: int) -> float:
    """计算章节容量上限。

    Args:
        words_per_chapter: 目标字数。
        chapter_tension: 章节张力等级（1-5）。

    Returns:
        容量上限（浮点数）。
    """
    base = words_per_chapter / 600
    multiplier = TENSION_MULTIPLIER.get(chapter_tension, 1.0)
    return round(base * multiplier, 1)


def calculate_capacity_score(items: list[dict[str, Any]]) -> float:
    """计算细纲的容量得分。

    Args:
        items: 细纲小节列表，每个包含 event_type 字段。

    Returns:
        容量得分。
    """
    score = 0.0
    for item in items:
        event_type = item.get("event_type", "SIDE_EVENT")
        score += EVENT_WEIGHTS.get(event_type, 1.0)
    return round(score, 1)


def count_event_types(items: list[dict[str, Any]]) -> dict[str, int]:
    """统计各类型事件数量。"""
    counts = {"MAIN_EVENT": 0, "SIDE_EVENT": 0, "DETAIL": 0}
    for item in items:
        event_type = item.get("event_type", "SIDE_EVENT")
        if event_type in counts:
            counts[event_type] += 1
    return counts


# ── 审计结果 ──────────────────────────────────────────

@dataclass
class AuditResult:
    """审计结果。"""
    status: str  # PASS / AUTO_FIXED / FAIL
    capacity_score: float = 0.0
    capacity_limit: float = 0.0
    violations: list[str] = field(default_factory=list)
    fixes_applied: list[str] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)  # 修复后的细纲


# ── 自动修复逻辑 ──────────────────────────────────────────

def _auto_fix_items(
    items: list[dict[str, Any]],
    capacity_limit: float,
) -> tuple[list[dict[str, Any]], list[str]]:
    """自动修复轻度违规。

    Returns:
        (修复后的 items, 修复记录列表)
    """
    fixes = []
    fixed_items = [dict(item) for item in items]  # 深拷贝

    # 统计
    counts = count_event_types(fixed_items)

    # 规则 1：MAIN == 0 → 升级第一个 SIDE 为 MAIN
    if counts["MAIN_EVENT"] == 0 and counts["SIDE_EVENT"] > 0:
        for item in fixed_items:
            if item.get("event_type") == "SIDE_EVENT":
                item["event_type"] = "MAIN_EVENT"
                fixes.append(f"升级 '{item.get('title', '?')}' 为 MAIN_EVENT（原无主事件）")
                counts["MAIN_EVENT"] += 1
                counts["SIDE_EVENT"] -= 1
                break

    # 规则 2：MAIN > 1 → 保留最高张力 MAIN，其余降级 SIDE
    if counts["MAIN_EVENT"] > 1:
        main_items = [i for i in fixed_items if i.get("event_type") == "MAIN_EVENT"]
        # 保留第一个（通常是最高张力）
        kept = main_items[0]
        for item in main_items[1:]:
            item["event_type"] = "SIDE_EVENT"
            fixes.append(f"降级 '{item.get('title', '?')}' 为 SIDE_EVENT（多个主事件）")
            counts["MAIN_EVENT"] -= 1
            counts["SIDE_EVENT"] += 1

    # 规则 3：SIDE > 2 → 超出部分降级 DETAIL
    if counts["SIDE_EVENT"] > 2:
        side_items = [i for i in fixed_items if i.get("event_type") == "SIDE_EVENT"]
        for item in side_items[2:]:
            item["event_type"] = "DETAIL"
            fixes.append(f"降级 '{item.get('title', '?')}' 为 DETAIL（辅助事件过多）")
            counts["SIDE_EVENT"] -= 1
            counts["DETAIL"] += 1

    # 规则 4：DETAIL > 3 → 截断
    if counts["DETAIL"] > 3:
        detail_items = [i for i in fixed_items if i.get("event_type") == "DETAIL"]
        for item in detail_items[3:]:
            fixed_items.remove(item)
            fixes.append(f"删除 '{item.get('title', '?')}'（细节过多）")
            counts["DETAIL"] -= 1

    # 重新计算容量
    score = calculate_capacity_score(fixed_items)
    if score > capacity_limit:
        fixes.append(f"修复后容量仍超限：{score} > {capacity_limit}")

    return fixed_items, fixes


# ── Soft Audit（生成后） ──────────────────────────────────────────

def soft_audit(
    items: list[dict[str, Any]],
    words_per_chapter: int = 3000,
    chapter_tension: int = 3,
) -> AuditResult:
    """Soft Audit — 细纲生成后立即执行。

    自动修复轻度违规，输出优化建议。
    不阻塞流程。

    Args:
        items: 细纲小节列表。
        words_per_chapter: 目标字数。
        chapter_tension: 章节张力等级。

    Returns:
        AuditResult（状态为 PASS 或 AUTO_FIXED）。
    """
    capacity_limit = calculate_capacity_limit(words_per_chapter, chapter_tension)
    capacity_score = calculate_capacity_score(items)
    counts = count_event_types(items)
    violations = []

    # 检查违规
    if counts["MAIN_EVENT"] == 0:
        violations.append("无主事件（MAIN_EVENT）")
    if counts["MAIN_EVENT"] > 1:
        violations.append(f"主事件过多（{counts['MAIN_EVENT']} 个）")
    if counts["SIDE_EVENT"] > 2:
        violations.append(f"辅助事件过多（{counts['SIDE_EVENT']} 个）")
    if counts["DETAIL"] > 3:
        violations.append(f"细节过多（{counts['DETAIL']} 个）")
    if capacity_score > capacity_limit:
        violations.append(f"容量超限：{capacity_score} > {capacity_limit}")

    # 无违规 → PASS
    if not violations:
        return AuditResult(
            status="PASS",
            capacity_score=capacity_score,
            capacity_limit=capacity_limit,
            items=items,
        )

    # 自动修复
    fixed_items, fixes = _auto_fix_items(items, capacity_limit)
    fixed_score = calculate_capacity_score(fixed_items)

    return AuditResult(
        status="AUTO_FIXED",
        capacity_score=fixed_score,
        capacity_limit=capacity_limit,
        violations=violations,
        fixes_applied=fixes,
        items=fixed_items,
    )


# ── Hard Audit（扩写前） ──────────────────────────────────────────

def hard_audit(
    items: list[dict[str, Any]],
    words_per_chapter: int = 3000,
    chapter_tension: int = 3,
) -> AuditResult:
    """Hard Audit — 正文扩写前执行。

    守门员，防止超载细纲进入正文生成。
    不自动重生成用户已编辑的细纲。

    Args:
        items: 细纲小节列表（可能已被用户编辑）。
        words_per_chapter: 目标字数。
        chapter_tension: 章节张力等级。

    Returns:
        AuditResult（状态为 PASS 或 FAIL）。
    """
    capacity_limit = calculate_capacity_limit(words_per_chapter, chapter_tension)
    capacity_score = calculate_capacity_score(items)
    counts = count_event_types(items)
    violations = []

    # 检查
    if counts["MAIN_EVENT"] == 0 and counts["SIDE_EVENT"] == 0:
        violations.append("无主事件且无辅助事件，无法推进剧情")

    if counts["MAIN_EVENT"] > 1:
        violations.append(f"主事件过多（{counts['MAIN_EVENT']} 个），建议只保留 1 个")

    if capacity_score > capacity_limit * 1.5:
        violations.append(
            f"容量严重超限：{capacity_score} > {capacity_limit * 1.5:.1f}（上限 {capacity_limit} × 1.5）"
        )

    # 无违规 → PASS
    if not violations:
        return AuditResult(
            status="PASS",
            capacity_score=capacity_score,
            capacity_limit=capacity_limit,
            items=items,
        )

    # 生成修复建议
    suggestions = []
    if counts["MAIN_EVENT"] > 1:
        main_items = [i for i in items if i.get("event_type") == "MAIN_EVENT"]
        suggestions.append(f"建议保留 '{main_items[0].get('title', '?')}' 作为唯一主事件")
        for item in main_items[1:]:
            suggestions.append(f"建议将 '{item.get('title', '?')}' 降级为 SIDE_EVENT")

    if capacity_score > capacity_limit:
        suggestions.append(f"建议减少事件数量，当前容量 {capacity_score}，上限 {capacity_limit}")

    return AuditResult(
        status="FAIL",
        capacity_score=capacity_score,
        capacity_limit=capacity_limit,
        violations=violations,
        fixes_applied=suggestions,  # 作为建议返回
        items=items,
    )
