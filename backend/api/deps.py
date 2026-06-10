"""FastAPI 依赖注入 — 工作区（Workspace）+ 小说标题数据隔离。

提供 get_workspace 和 get_novel_context 依赖函数。
- get_workspace: 从 X-Workspace-ID 提取工作区标识
- get_novel_context: 同时提取 workspace 和 novel_title
- get_optional_novel_context: 可选版本，不强制要求 headers

目录结构：{storage_root}/{workspace}/{novel_title}/
"""

import logging
from urllib.parse import unquote

from fastapi import Header, HTTPException

from data import draft_manager

logger = logging.getLogger(__name__)


async def get_workspace(
    x_workspace_id: str = Header(..., description="工作区 ID，用于数据隔离"),
) -> str:
    """从请求头提取 X-Workspace-ID 作为工作区标识。"""
    if not x_workspace_id or not x_workspace_id.strip():
        raise HTTPException(
            status_code=401,
            detail="缺少 X-Workspace-ID 请求头",
        )
    return x_workspace_id.strip()


async def get_novel_context(
    x_workspace_id: str = Header(..., description="工作区 ID，用于数据隔离"),
    x_novel_title: str = Header(default="", description="当前小说标题，用于子文件夹隔离"),
) -> tuple[str, str]:
    """从请求头提取 workspace 和 novel_title。

    Returns:
        (workspace, novel_title) 元组

    使用方式：
        @router.get("/example")
        async def example(ctx: tuple = Depends(get_novel_context)):
            workspace, novel_title = ctx
            data = draft_manager.load(workspace=workspace, novel_title=novel_title)
    """
    if not x_workspace_id or not x_workspace_id.strip():
        raise HTTPException(
            status_code=401,
            detail="缺少 X-Workspace-ID 请求头",
        )
    workspace = x_workspace_id.strip()
    novel_title = unquote(x_novel_title.strip()) if x_novel_title else ""

    # 前端首次加载新项目时 novel_title 可能为空，从 .project_meta.json 回退
    if not novel_title:
        novel_title = draft_manager.get_current_novel(workspace)

    return (workspace, novel_title)


async def get_optional_novel_context(
    x_workspace_id: str = Header(default="", description="工作区 ID（可选）"),
    x_novel_title: str = Header(default="", description="当前小说标题（可选）"),
) -> tuple[str, str]:
    """可选版本的 novel_context，不强制要求 headers。

    用于生成路由：如果前端传了 headers，可以加载注册表上下文；
    如果没传，返回空字符串，跳过注册表注入。
    """
    workspace = x_workspace_id.strip() if x_workspace_id else ""
    novel_title = unquote(x_novel_title.strip()) if x_novel_title else ""
    return (workspace, novel_title)


async def get_state_manager(
    ctx: tuple[str, str] = None,
) -> object:
    """获取 StateManager 实例（请求级生命周期，无缓存）。

    使用方式：
        @router.get("/example")
        async def example(sm = Depends(get_state_manager)):
            registry = sm.get_story_registry()
    """
    from state.state_manager import StateManager

    if ctx is None:
        ctx = await get_novel_context()
    workspace, novel_title = ctx
    return StateManager(workspace, novel_title)


def load_registry_context(
    workspace: str,
    novel_title: str,
    chapter_number: int,
    character_names: list[str] | None = None,
    chapter_outline_text: str = "",
    timeline: list | None = None,
    chapter_outline: object | None = None,
    world_setting: object | None = None,
    characters: list | None = None,
    plot: object | None = None,
) -> tuple[str, str, str, str, str]:
    """加载角色状态、伏笔清单、智能上下文、故事状态、人物关系。

    使用 ContextBuilder 统一构建，按需加载：
    - 角色：细纲角色 ∪ 最近活跃角色
    - 伏笔：相关性评分 + Top 5
    - 时间线：最近3章 + 关键事件

    Returns:
        (character_states_context, foreshadowing_context, smart_context, story_context, relationship_context)
    """
    if not workspace or not novel_title:
        return "", "", "", "", ""

    # 如果传入了 chapter_outline 和 plot，使用 ContextBuilder
    if chapter_outline is not None and plot is not None:
        try:
            from services.context_builder import get_context_builder
            builder = get_context_builder()
            context = builder.build_chapter_context(
                chapter_outline=chapter_outline,
                chapter_number=chapter_number,
                timeline=timeline or [],
                world_setting=world_setting,
                characters=characters or [],
                plot=plot,
                workspace=workspace,
                novel_title=novel_title,
            )
            return (
                context["character_states_context"],
                context["foreshadowing_context"],
                "",  # smart_context 由 ContextBuilder 内部处理
                context["story_context"],
                context["relationship_context"],
            )
        except Exception as exc:
            logger.warning("ContextBuilder 失败，降级到原有逻辑: %s", exc)

    # 降级：原有逻辑
    char_ctx = ""
    foreshadow_ctx = ""
    smart_ctx = ""
    story_ctx = ""
    rel_ctx = ""

    try:
        from data.character_registry import get_character_registry
        registry = get_character_registry(workspace, novel_title)
        if character_names:
            char_ctx = registry.build_context_for_chapter(character_names)
    except Exception as exc:
        logger.debug("加载角色注册表失败: %s", exc)

    try:
        from services.foreshadowing_service import get_foreshadowing_service
        fs_service = get_foreshadowing_service(workspace, novel_title)
        foreshadow_ctx = fs_service.build_context_for_chapter(
            current_chapter=chapter_number,
        )
    except Exception as exc:
        logger.debug("加载伏笔上下文失败: %s", exc)

    try:
        if chapter_outline_text and timeline:
            from services.smart_context import retrieve_smart_context
            smart_ctx = retrieve_smart_context(chapter_outline_text, timeline, chapter_number)
    except Exception as exc:
        logger.debug("智能上下文检索失败: %s", exc)

    try:
        from state.state_manager import StateManager
        sm = StateManager(workspace, novel_title)
        story_registry = sm.get_story_registry()
        story_ctx = story_registry.build_context_for_chapter(
            character_names=character_names,
            current_chapter=chapter_number,
        )
    except Exception as exc:
        logger.debug("加载故事状态上下文失败: %s", exc)

    try:
        from state.state_manager import StateManager
        sm = StateManager(workspace, novel_title)
        rel_registry = sm.get_relationship_registry()
        if character_names:
            rel_ctx = rel_registry.build_context_for_chapter(character_names)
    except Exception as exc:
        logger.debug("加载人物关系上下文失败: %s", exc)

    return char_ctx, foreshadow_ctx, smart_ctx, story_ctx, rel_ctx
