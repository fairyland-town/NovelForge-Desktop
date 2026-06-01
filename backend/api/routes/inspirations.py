"""脑洞灵感库路由 — /api/inspirations/*

所有接口均需携带 X-Workspace-ID 请求头进行数据隔离。
"""

import logging

from fastapi import APIRouter, Depends

from api.deps import get_novel_context
from data.random_ideas_manager import get_random_ideas_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/inspirations", tags=["inspirations"])


@router.get("/ideas")
async def list_ideas(ctx: tuple = Depends(get_novel_context)):
    """返回当前动态脑洞库中的全部预设列表。

    前端首次加载 / 刷新页面时调用此接口获取最新脑洞列表。
    """
    workspace, novel_title = ctx
    manager = get_random_ideas_manager()
    return {"ideas": manager.get_all(workspace, novel_title)}


@router.post("/consume")
async def consume_idea(body: dict, ctx: tuple = Depends(get_novel_context)):
    """消耗一条脑洞创意，触发后台异步 AI 补货。

    请求体：
    - id: 被消耗脑洞的 id
    - style: 被消耗脑洞的 targetPresetId（如 "tomato_爽文"）

    响应：
    - ok: true
    - message: 补货已触发（异步执行）
    """
    workspace, novel_title = ctx
    idea_id = body.get("id", "")
    style = body.get("style", "")

    if not idea_id or not style:
        return {"ok": False, "message": "缺少必要参数 id 或 style"}

    manager = get_random_ideas_manager()
    # 异步补货，不阻塞主线程
    await manager.consume(idea_id, style, workspace, novel_title)

    return {
        "ok": True,
        "message": f"脑洞 {idea_id} 已消耗，后台异步补货已触发",
        "style": style,
    }


@router.post("/ideas/delete")
async def delete_idea(body: dict, ctx: tuple = Depends(get_novel_context)):
    """阅后即焚：物理删除一条已被消耗的脑洞创意。

    在前端完结小说或重置创作时调用，将最初被消耗的老脑洞
    从 random_ideas.json 和内存中彻底删除。

    请求体：
    - id: 要删除的脑洞 id

    响应：
    - ok: true / false
    - message: 操作描述
    """
    workspace, novel_title = ctx
    idea_id = body.get("id", "")

    if not idea_id:
        return {"ok": False, "message": "缺少必要参数 id"}

    manager = get_random_ideas_manager()
    deleted = await manager.delete_idea(idea_id, workspace, novel_title)

    return {
        "ok": deleted,
        "message": f"脑洞 {idea_id} 已物理删除（阅后即焚）"
        if deleted
        else f"脑洞 {idea_id} 不存在，无需删除",
    }
