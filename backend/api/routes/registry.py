"""Registry 预填充 API — 冷启动支持。

提供 POST /api/registry/preseed 端点，从前端传入角色列表和大纲，
自动预填充 RelationshipRegistry 和 StoryRegistry。

解决新小说前几章无 Registry 数据的问题。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from urllib.parse import unquote

from data import draft_manager
from state.state_manager import StateManager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/registry", tags=["registry"])


# ── 请求模型 ──────────────────────────────────────────

class PreseedRequest(BaseModel):
    """预填充请求。"""
    characters: list[dict[str, Any]] = []
    plot: dict[str, Any] | None = None


# ── 依赖注入 ──────────────────────────────────────────

async def _get_context(
    x_workspace_id: str = Header(..., description="工作区 ID"),
    x_novel_title: str = Header(default="", description="小说标题"),
) -> tuple[str, str]:
    """从请求头提取 workspace 和 novel_title。"""
    if not x_workspace_id or not x_workspace_id.strip():
        raise HTTPException(status_code=401, detail="缺少 X-Workspace-ID")
    workspace = x_workspace_id.strip()
    novel_title = unquote(x_novel_title.strip()) if x_novel_title else ""
    if not novel_title:
        novel_title = draft_manager.get_current_novel(workspace)
    return workspace, novel_title


# ── 关系推断 ──────────────────────────────────────────

def _infer_relationships_from_characters(
    characters: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """从角色设定中推断基础关系。

    推断规则：
    1. 同阵营 → ally（盟友）
    2. 师徒关系关键词 → master/disciple
    3. 恋人/伴侣关键词 → love
    4. 家人/兄弟/姐妹关键词 → family
    5. 敌对/仇人关键词 → enemy
    6. 默认 → friend
    """
    relations = []

    # 按阵营分组
    faction_groups: dict[str, list[str]] = {}
    for char in characters:
        name = char.get("name", "")
        faction = char.get("faction", "")
        if name and faction:
            faction_groups.setdefault(faction, []).append(name)

    # 同阵营 → ally
    for faction, members in faction_groups.items():
        for i, m1 in enumerate(members):
            for m2 in members[i + 1:]:
                relations.append({
                    "source": m1,
                    "target": m2,
                    "type": "ally",
                    "value": 65,
                })

    # 从 background_story 推断关系
    for char in characters:
        name = char.get("name", "")
        bg = char.get("background_story", "").lower()
        if not name or not bg:
            continue

        # 检查其他角色是否在背景故事中被提及
        for other in characters:
            other_name = other.get("name", "")
            if not other_name or other_name == name:
                continue
            if other_name.lower() in bg or other_name in char.get("background_story", ""):
                # 根据关键词推断关系类型
                rel_type = _infer_type_from_context(bg, other_name)
                relations.append({
                    "source": name,
                    "target": other_name,
                    "type": rel_type,
                    "value": _default_strength(rel_type),
                })

    # 去重（同一对角色只保留一条关系）
    seen = set()
    deduped = []
    for r in relations:
        key = tuple(sorted([r["source"], r["target"]]))
        if key not in seen:
            seen.add(key)
            deduped.append(r)

    return deduped


def _infer_type_from_context(text: str, other_name: str) -> str:
    """从上下文推断关系类型。"""
    # 在 other_name 附近搜索关键词
    idx = text.find(other_name.lower())
    if idx < 0:
        return "friend"

    # 取 other_name 前后各50字符
    start = max(0, idx - 50)
    end = min(len(text), idx + len(other_name) + 50)
    context = text[start:end]

    if any(k in context for k in ["师", "师父", "师傅", "master"]):
        return "master"
    if any(k in context for k in ["徒", "弟子", "徒弟", "disciple"]):
        return "disciple"
    if any(k in context for k in ["爱", "恋人", "伴侣", "love", "妻子", "丈夫"]):
        return "love"
    if any(k in context for k in ["家人", "兄弟", "姐妹", "父", "母", "family"]):
        return "family"
    if any(k in context for k in ["敌", "仇", "enemy", "对手"]):
        return "enemy"
    return "friend"


def _default_strength(rel_type: str) -> int:
    """获取关系类型的默认强度。"""
    return {
        "love": 90,
        "enemy": 95,
        "family": 85,
        "master": 75,
        "disciple": 75,
        "friend": 70,
        "ally": 65,
        "rival": 60,
    }.get(rel_type, 50)


# ── 故事提取 ──────────────────────────────────────────

def _extract_story_from_plot(
    plot: dict[str, Any],
) -> dict[str, Any]:
    """从 PlotOutline 中提取故事结构数据。

    提取：
    - core_conflict → active_conflicts（含 related_characters）
    - arcs[].core_conflict → active_conflicts（含 related_characters）
    - arcs[].resolution → future_targets
    - theme → dramatic_questions
    """
    conflicts = []
    targets = []
    questions = []

    # 全局核心冲突
    core = plot.get("core_conflict", "")
    if core:
        # 从所有 arc 的 key_characters 中提取角色名
        all_chars = set()
        for arc in plot.get("arcs", []):
            for ch in arc.get("key_characters", []):
                all_chars.add(ch)
        conflicts.append({
            "description": core,
            "related_characters": list(all_chars)[:5],
            "related_locations": [],
        })

    # 弧线冲突和解决方案
    arcs = plot.get("arcs", [])
    if not arcs:
        # 从 volumes 中提取 arcs
        for vol in plot.get("volumes", []):
            arcs.extend(vol.get("arcs", []))

    for arc in arcs:
        arc_conflict = arc.get("core_conflict", "")
        if arc_conflict and arc_conflict != core:
            conflicts.append({
                "description": arc_conflict,
                "related_characters": arc.get("key_characters", []),
                "related_locations": [],
            })

        resolution = arc.get("resolution", "")
        if resolution:
            targets.append({"target": resolution})

    # 主题作为戏剧问题
    theme = plot.get("theme", "")
    if theme:
        questions.append({"question": theme})

    return {
        "conflicts": conflicts,
        "targets": targets,
        "questions": questions,
    }


# ── API 端点 ──────────────────────────────────────────

@router.post("/preseed")
async def preseed_registries(
    req: PreseedRequest,
    ctx: tuple[str, str] = Depends(_get_context),
) -> dict[str, Any]:
    """预填充 Registry（冷启动）。

    从前端传入角色列表和大纲，自动推断关系和故事结构，
    写入 RelationshipRegistry 和 StoryRegistry。

    重复调用安全：不会产生重复数据。
    """
    workspace, novel_title = ctx
    sm = StateManager(workspace, novel_title)
    result = {"relationships_created": 0, "conflicts_created": 0, "targets_created": 0, "questions_created": 0}

    # 预填充 RelationshipRegistry
    if req.characters:
        relations = _infer_relationships_from_characters(req.characters)
        rel_registry = sm.get_relationship_registry()
        for r in relations:
            rel_registry.create_relation(
                source=r["source"],
                target=r["target"],
                rel_type=r["type"],
                value=r["value"],
                chapter_number=0,  # 初始化，无章节号
                source_ref="preseed",
            )
            result["relationships_created"] += 1
        logger.info(
            "Registry 冷启动: %s/%s 预填充 %d 条关系",
            workspace, novel_title, result["relationships_created"],
        )

    # 预填充 StoryRegistry
    if req.plot:
        story_data = _extract_story_from_plot(req.plot)
        story_registry = sm.get_story_registry()

        for c in story_data["conflicts"]:
            # 检查是否已存在（避免重复）
            existing = story_registry.get_active_conflicts()
            if not any(e.get("description") == c["description"] for e in existing):
                story_registry.add_conflict(
                    description=c["description"],
                    chapter_number=0,
                    source="preseed",
                    related_characters=c.get("related_characters", []),
                    related_locations=c.get("related_locations", []),
                )
                result["conflicts_created"] += 1

        for t in story_data["targets"]:
            existing = story_registry.get_future_targets()
            if not any(e.get("target") == t["target"] for e in existing):
                story_registry.add_future_target(
                    target=t["target"],
                    chapter_number=0,
                    source_ref="preseed",
                )
                result["targets_created"] += 1

        for q in story_data["questions"]:
            existing = story_registry.get_dramatic_questions()
            if not any(e.get("question") == q["question"] for e in existing):
                story_registry.add_dramatic_question(
                    question=q["question"],
                    chapter_number=0,
                    source_ref="preseed",
                )
                result["questions_created"] += 1

        logger.info(
            "Registry 冷启动: %s/%s 预填充 %d 冲突, %d 目标, %d 问题",
            workspace, novel_title,
            result["conflicts_created"],
            result["targets_created"],
            result["questions_created"],
        )

    return result
