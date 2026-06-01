from __future__ import annotations
"""存档路由 — /api/archive/*

企业级草稿箱双保险机制：
- GET /api/archive/load  : 前端首次打开时加载后端物理草稿
- POST /api/archive/save : 关键生成步骤完成后前端主动推存档
- POST /api/archive/finalize : 小说正式完结时删除草稿文件

所有接口均需携带：
- X-Workspace-ID 请求头（工作区 ID，用于数据隔离）
- X-Novel-Title 请求头（小说标题，用于子文件夹隔离）
"""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.deps import get_novel_context, get_workspace
from data import draft_manager
from data.random_ideas_manager import get_random_ideas_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/archive", tags=["archive"])


class SaveDraftRequest(BaseModel):
    """存档请求体 — 前端推送整本书的全部进度数据。"""

    step: int = Field(default=0, ge=0, le=4, description="当前向导步骤")
    style: dict | None = Field(default=None, description="风格配置")
    world: dict | None = Field(default=None, description="世界观设定")
    world_description: str = Field(default="", description="脑洞世界观文本")
    characters: list[dict] = Field(default_factory=list, description="已生成的角色列表")
    plot: dict | None = Field(default=None, description="剧情大纲")
    plot_idea: str = Field(default="", description="AI 推演大纲文本")
    chapter: dict | None = Field(default=None, description="当前章节")
    chapters: list[dict] = Field(default_factory=list, description="已生成并保存的章节列表")
    timeline: list[dict] = Field(default_factory=list, description="时间线记忆")
    novel_title: str = Field(default="", description="智能生成的书名")
    max_unlocked_step: int = Field(default=0, ge=0, le=4, description="最大已解锁步骤")
    chapter_outline: dict | None = Field(default=None, description="章内细纲")
    generation_config: dict | None = Field(default=None, description="生成配置")
    male_lead_name: str | None = Field(default=None, description="导演模式男主名")
    female_lead_name: str | None = Field(default=None, description="导演模式女主名")
    temp_injection: str | None = Field(default=None, description="临时加戏指令")
    world_style_hint: str = Field(default="", description="步骤缓存")
    character_extra_hint: str = Field(default="", description="步骤缓存")
    plot_hint: str = Field(default="", description="步骤缓存")
    chapter_prev_summary: str = Field(default="", description="步骤缓存")
    source_inspiration_id: str = Field(
        default="", description="开书时使用的脑洞灵感 ID（阅后即焚用）"
    )
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书级摘要")


@router.get("/load")
async def load_draft(ctx: tuple = Depends(get_novel_context)) -> dict:
    """加载后端物理草稿。"""
    workspace, novel_title = ctx
    try:
        data = draft_manager.load(workspace, novel_title)
        if data is None:
            return {"draft": None}
        return {"draft": data}
    except Exception as exc:
        logger.exception("加载草稿异常")
        raise HTTPException(status_code=500, detail=f"加载草稿失败: {exc}") from exc


@router.post("/save")
async def save_draft(req: SaveDraftRequest, ctx: tuple = Depends(get_novel_context)) -> dict:
    """前端主动推送进度到后端物理草稿箱。"""
    workspace, novel_title = ctx
    try:
        draft_manager.save(req.model_dump(), workspace, novel_title)
        return {"ok": True}
    except Exception as exc:
        logger.exception("存档失败")
        raise HTTPException(status_code=500, detail=f"存档失败: {exc}") from exc


@router.patch("/save")
async def save_draft_incremental(
    body: dict, ctx: tuple = Depends(get_novel_context)
) -> dict:
    """增量存档 — 只传输变化的字段，后端合并到已有草稿。"""
    workspace, novel_title = ctx
    try:
        draft_manager.merge_draft(body, workspace, novel_title)
        return {"ok": True}
    except Exception as exc:
        logger.exception("增量存档失败")
        raise HTTPException(status_code=500, detail=f"增量存档失败: {exc}") from exc


@router.post("/finalize")
async def finalize_novel(body: dict, ctx: tuple = Depends(get_novel_context)) -> dict:
    """小说正式完结，删除后端物理草稿文件 + 阅后即焚。"""
    workspace, novel_title = ctx
    try:
        source_inspiration_id = body.get("source_inspiration_id", "")

        # 操作 1：删除物理草稿文件
        draft_manager.delete(workspace, novel_title)

        # 操作 2：阅后即焚 — 物理删除被消耗的脑洞灵感
        if source_inspiration_id:
            manager = get_random_ideas_manager()
            deleted = await manager.delete_idea(source_inspiration_id, workspace, novel_title)
            if deleted:
                logger.info(
                    "完结时阅后即焚: 脑洞 %s 已物理删除 (workspace=%s, novel=%s)",
                    source_inspiration_id,
                    workspace,
                    novel_title,
                )

        return {"ok": True}
    except Exception as exc:
        logger.exception("完结删除草稿失败")
        raise HTTPException(status_code=500, detail=f"完结删除草稿失败: {exc}") from exc


@router.delete("/workspace")
async def delete_workspace(workspace: str = Depends(get_workspace)) -> dict:
    """删除整个工作区目录（物理文件彻底清除）。"""
    try:
        draft_manager.delete_workspace(workspace)
        return {"ok": True}
    except Exception as exc:
        logger.exception("删除工作区失败: %s", workspace)
        raise HTTPException(status_code=500, detail=f"删除工作区失败: {exc}") from exc


@router.get("/exists")
async def draft_exists(ctx: tuple = Depends(get_novel_context)) -> dict:
    """快速检查是否存在草稿。"""
    workspace, novel_title = ctx
    return {"exists": draft_manager.exists(workspace, novel_title)}


# ── 按章存取 API（百万字长篇核心） ─────────────────────────


@router.get("/chapters")
async def list_chapters(ctx: tuple = Depends(get_novel_context)) -> dict:
    """获取所有章节的元数据列表（不含 content）。"""
    workspace, novel_title = ctx
    try:
        metas = draft_manager.list_chapters(workspace, novel_title)
        return {"chapters": metas}
    except Exception as exc:
        logger.exception("获取章节列表失败")
        raise HTTPException(status_code=500, detail=f"获取章节列表失败: {exc}") from exc


@router.get("/chapter/{chapter_number}")
async def load_chapter(chapter_number: int, ctx: tuple = Depends(get_novel_context)) -> dict:
    """加载单章正文。"""
    workspace, novel_title = ctx
    try:
        data = draft_manager.load_chapter(chapter_number, workspace, novel_title)
        if data is None:
            return {"chapter": None}
        return {"chapter": data}
    except Exception as exc:
        logger.exception("加载章节失败: 第%d章", chapter_number)
        raise HTTPException(status_code=500, detail=f"加载章节失败: {exc}") from exc


@router.post("/chapter/{chapter_number}")
async def save_chapter(
    chapter_number: int, body: dict, ctx: tuple = Depends(get_novel_context)
) -> dict:
    """保存单章正文，并触发后台状态提取和质量校验。"""
    workspace, novel_title = ctx
    try:
        draft_manager.save_chapter(chapter_number, body, workspace, novel_title)

        # 触发后台异步任务：状态提取 + 自动摘要刷新 + 一致性校验
        _trigger_post_save_hooks(workspace, novel_title, chapter_number, body)

        return {"ok": True}
    except Exception as exc:
        logger.exception("保存章节失败: 第%d章", chapter_number)
        raise HTTPException(status_code=500, detail=f"保存章节失败: {exc}") from exc


def _trigger_post_save_hooks(workspace: str, novel_title: str, chapter_number: int, chapter_data: dict) -> None:
    """触发章节保存后的后台异步任务。"""
    content = chapter_data.get("content", "")
    if not content or len(content) < 100:
        return  # 内容太短，跳过

    try:
        loop = asyncio.get_running_loop()
        # 状态提取（每章都执行）
        loop.create_task(_extract_and_update_state(workspace, novel_title, chapter_number, content, chapter_data))
        # 一致性校验（每 5 章执行一次）
        if chapter_number % 5 == 0:
            loop.create_task(_run_consistency_check(workspace, novel_title, chapter_number, content))
    except RuntimeError:
        logger.debug("无运行中的事件循环，跳过后台任务")


async def _extract_and_update_state(
    workspace: str, novel_title: str, chapter_number: int, content: str, chapter_data: dict,
) -> None:
    """后台任务：从章节中提取角色状态和伏笔更新。"""
    try:
        from services.state_extraction_service import StateExtractionService
        from data.character_registry import get_character_registry
        from data.foreshadowing_registry import get_foreshadowing_registry

        # 获取已知角色名
        char_registry = get_character_registry(workspace, novel_title)
        known_names = list(char_registry.get_all().keys())

        # 获取已有伏笔描述
        fs_registry = get_foreshadowing_registry(workspace, novel_title)
        existing_fs = [t.description for t in fs_registry.get_planted()]

        # 提取
        extractor = StateExtractionService()
        result = await extractor.extract(
            chapter_content=content,
            chapter_number=chapter_number,
            character_names=known_names,
            existing_foreshadowing=existing_fs,
        )

        # 更新角色注册表
        if result.character_changes:
            char_registry.apply_extraction(result.character_changes, chapter_number)
            logger.info("角色状态更新: 第%d章, %d 个角色", chapter_number, len(result.character_changes))

        # 更新伏笔注册表
        if result.foreshadowing_updates:
            fs_registry.apply_extraction(result.foreshadowing_updates, chapter_number)
            logger.info("伏笔更新: 第%d章, %d 条", chapter_number, len(result.foreshadowing_updates))

        # 自动摘要刷新（每 10 章）
        from services.auto_summary_refresh import should_refresh
        if should_refresh(chapter_number):
            logger.info("第%d章触发自动摘要刷新", chapter_number)
            # 此处可扩展为自动刷新 novel_summary 和 volume_summary

    except Exception as exc:
        logger.warning("后台状态提取失败: %s", exc)


async def _run_consistency_check(
    workspace: str, novel_title: str, chapter_number: int, content: str,
) -> None:
    """后台任务：一致性校验。"""
    try:
        from services.consistency_validator import validate_and_log
        from data.character_registry import get_character_registry

        # 获取角色状态上下文
        char_registry = get_character_registry(workspace, novel_title)
        all_chars = list(char_registry.get_all().keys())
        char_states = char_registry.build_context_for_chapter(all_chars[:10]) if all_chars else ""

        result = await validate_and_log(
            chapter_content=content,
            chapter_number=chapter_number,
            character_states=char_states,
            workspace=workspace,
            novel_title=novel_title,
        )

        if not result.consistent:
            logger.warning(
                "一致性校验发现问题: 第%d章, %d 个问题",
                chapter_number, len(result.issues),
            )
    except Exception as exc:
        logger.warning("一致性校验失败: %s", exc)


@router.delete("/chapter/{chapter_number}")
async def delete_chapter(chapter_number: int, ctx: tuple = Depends(get_novel_context)) -> dict:
    """删除单章正文。"""
    workspace, novel_title = ctx
    try:
        draft_manager.delete_chapter(chapter_number, workspace, novel_title)
        return {"ok": True}
    except Exception as exc:
        logger.exception("删除章节失败: 第%d章", chapter_number)
        raise HTTPException(status_code=500, detail=f"删除章节失败: {exc}") from exc


@router.post("/chapters/rebuild-index")
async def rebuild_chapter_index(ctx: tuple = Depends(get_novel_context)) -> dict:
    """重建章节索引缓存。"""
    workspace, novel_title = ctx
    try:
        count = draft_manager.rebuild_chapter_index(workspace, novel_title)
        return {"ok": True, "count": count}
    except Exception as exc:
        logger.exception("重建索引失败")
        raise HTTPException(status_code=500, detail=f"重建索引失败: {exc}") from exc


# ── 质量保障注册表 API ─────────────────────────


@router.get("/registry/characters")
async def get_character_registry(ctx: tuple = Depends(get_novel_context)) -> dict:
    """获取角色状态注册表。"""
    workspace, novel_title = ctx
    try:
        from data.character_registry import get_character_registry
        registry = get_character_registry(workspace, novel_title)
        from dataclasses import asdict
        chars = {name: asdict(state) for name, state in registry.get_all().items()}
        return {"characters": chars, "count": len(chars)}
    except Exception as exc:
        logger.exception("获取角色注册表失败")
        raise HTTPException(status_code=500, detail=f"获取角色注册表失败: {exc}") from exc


@router.get("/registry/foreshadowing")
async def get_foreshadowing_registry(ctx: tuple = Depends(get_novel_context)) -> dict:
    """获取伏笔注册表。"""
    workspace, novel_title = ctx
    try:
        from data.foreshadowing_registry import get_foreshadowing_registry
        registry = get_foreshadowing_registry(workspace, novel_title)
        from dataclasses import asdict
        planted = [asdict(t) for t in registry.get_planted()]
        resolved = [asdict(t) for t in registry.get_resolved()]
        return {
            "planted": planted,
            "resolved": resolved,
            "planted_count": len(planted),
            "resolved_count": len(resolved),
        }
    except Exception as exc:
        logger.exception("获取伏笔注册表失败")
        raise HTTPException(status_code=500, detail=f"获取伏笔注册表失败: {exc}") from exc


@router.get("/registry/consistency")
async def get_consistency_log(ctx: tuple = Depends(get_novel_context)) -> dict:
    """获取一致性校验日志。"""
    workspace, novel_title = ctx
    try:
        from services.consistency_validator import get_consistency_log
        log = get_consistency_log(workspace, novel_title)
        return {
            "entries": log.get_recent_issues(20),
            "unresolved_count": log.get_unresolved_count(),
        }
    except Exception as exc:
        logger.exception("获取一致性日志失败")
        raise HTTPException(status_code=500, detail=f"获取一致性日志失败: {exc}") from exc


@router.post("/registry/rebuild")
async def rebuild_registries(ctx: tuple = Depends(get_novel_context)) -> dict:
    """从所有已有章节重建角色和伏笔注册表。"""
    workspace, novel_title = ctx
    try:
        from data.character_registry import get_character_registry
        from data.foreshadowing_registry import get_foreshadowing_registry
        from services.state_extraction_service import StateExtractionService

        chapters = draft_manager.list_chapters(workspace, novel_title)
        if not chapters:
            return {"ok": True, "processed": 0, "message": "没有已保存的章节"}

        char_registry = get_character_registry(workspace, novel_title)
        fs_registry = get_foreshadowing_registry(workspace, novel_title)
        extractor = StateExtractionService()

        processed = 0
        for ch_meta in chapters:
            ch_num = ch_meta.get("chapter_number")
            if ch_num is None:
                continue
            ch_data = draft_manager.load_chapter(ch_num, workspace, novel_title)
            if not ch_data or not ch_data.get("content"):
                continue

            known_names = list(char_registry.get_all().keys())
            existing_fs = [t.description for t in fs_registry.get_planted()]

            result = await extractor.extract(
                chapter_content=ch_data["content"],
                chapter_number=ch_num,
                character_names=known_names,
                existing_foreshadowing=existing_fs,
            )

            if result.character_changes:
                char_registry.apply_extraction(result.character_changes, ch_num)
            if result.foreshadowing_updates:
                fs_registry.apply_extraction(result.foreshadowing_updates, ch_num)
            processed += 1

        return {
            "ok": True,
            "processed": processed,
            "characters": len(char_registry.get_all()),
            "foreshadowing_planted": len(fs_registry.get_planted()),
        }
    except Exception as exc:
        logger.exception("重建注册表失败")
        raise HTTPException(status_code=500, detail=f"重建注册表失败: {exc}") from exc
