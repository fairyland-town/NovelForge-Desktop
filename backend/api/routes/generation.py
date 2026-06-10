from __future__ import annotations

"""生成相关路由 — /api/generate/*"""

import json
import logging
import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.deps import get_novel_context, get_optional_novel_context, get_workspace, load_registry_context
from services.generation_service import GenerationService, GenerationServiceError
from services.market_trends import (
    fetch_fanqie_trends, save_trends, load_trends,
    build_trends_prompt_context, build_idea_generation_prompt,
)
from data.storage_config import get_storage_root

from shared.schemas import (
    ArcSummary,
    Chapter,
    ChapterOutline,
    Character,
    Foreshadowing,
    PlotOutline,
    ReviewResult,
    StoryArc,
    Volume,
    StyleProfile,
    TimelineEntry,
    WorldSetting,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/generate", tags=["generation"])
_service = GenerationService()


def _inject_market_context(workspace: str) -> None:
    """从本地缓存加载市场数据并注入到生成服务。"""
    try:
        workspace_path = str(get_storage_root() / workspace)
        data = load_trends(workspace_path)
        if data:
            ctx = build_trends_prompt_context(data)
            _service.set_market_context(ctx)
        else:
            _service.set_market_context("")
    except Exception:
        _service.set_market_context("")


class GenerateWorldRequest(BaseModel):
    """世界观生成请求体。"""

    prompt: str = Field(..., min_length=1, description="用户输入的提示词")
    style_hint: str = Field(default="", description="风格提示（可选）")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")


@router.post("/world", response_model=WorldSetting)
async def generate_world(req: GenerateWorldRequest) -> WorldSetting:
    """根据用户提示词生成世界观设定。"""
    try:
        return await _service.generate_world(
            user_input=req.prompt,
            style_hint=req.style_hint,
            style_profile=req.style_profile,
        )
    except GenerationServiceError as exc:
        logger.exception("世界观生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateCharacterRequest(BaseModel):
    """角色生成请求体。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    character_hint: str = Field(..., min_length=1, description="用户对角色的要求")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    male_lead_name: str | None = Field(
        default=None, max_length=50, description="【导演模式】男主自定义名字"
    )
    female_lead_name: str | None = Field(
        default=None, max_length=50, description="【导演模式】女主自定义名字"
    )
    plot_outline: PlotOutline | None = Field(default=None, description="情节大纲（存在时 AI 推断出场章节）")
    existing_characters: list[Character] = Field(default_factory=list, description="已有角色列表（用于出场分布参考）")


@router.post("/character", response_model=Character)
async def generate_character(req: GenerateCharacterRequest) -> Character:
    """基于世界观生成角色设定。"""
    try:
        return await _service.generate_character(
            world_setting=req.world_setting,
            character_hint=req.character_hint,
            style_profile=req.style_profile,
            male_lead_name=req.male_lead_name,
            female_lead_name=req.female_lead_name,
            plot_outline=req.plot_outline,
            existing_characters=req.existing_characters,
        )
    except GenerationServiceError as exc:
        logger.exception("角色生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateBatchCharactersRequest(BaseModel):
    """批量角色生成请求体。

    前端传入角色名数组 names，后端逻辑：
    - 若 names 非空 → AI 必须为列表中所有名字生成完整人物卡
    - 若 names 为空 → AI 根据世界观自动衍生一男一女核心主角
    """

    world_setting: WorldSetting = Field(..., description="前置世界观")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    names: list[str] = Field(
        default_factory=list,
        description="用户指定的角色名数组（男主/女主等），空则自动生成",
    )
    plot_outline: PlotOutline | None = Field(default=None, description="情节大纲（存在时 AI 推断出场章节）")
    existing_characters: list[Character] = Field(default_factory=list, description="已有角色列表（用于出场分布参考）")


@router.post("/characters/batch", response_model=list[Character])
async def generate_characters_batch(req: GenerateBatchCharactersRequest) -> list[Character]:
    """批量生成角色 — 一次 LLM 调用生成完整人物卡数组。

    - 若 names 非空，必须为其中每个名字生成人物卡
    - 若 names 为空，AI 根据世界观自然衍生一男一女核心主角
    """
    try:
        return await _service.generate_main_characters_batch(
            world_setting=req.world_setting,
            style_profile=req.style_profile,
            names=req.names,
            plot_outline=req.plot_outline,
            existing_characters=req.existing_characters,
        )
    except GenerationServiceError as exc:
        logger.exception("批量角色生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateExtraCharacterRequest(BaseModel):
    """配角生成请求体。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    character_hint: str = Field(..., min_length=1, description="用户对角色的描述")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    plot_outline: PlotOutline | None = Field(default=None, description="情节大纲（存在时 AI 推断出场章节）")
    existing_characters: list[Character] = Field(default_factory=list, description="已有角色列表（用于出场分布参考）")


@router.post("/character/extra", response_model=Character)
async def generate_extra_character(req: GenerateExtraCharacterRequest) -> Character:
    """基于世界观生成配角设定（不涉及主角核心设定约束）。"""
    try:
        return await _service.generate_extra_character(
            world_setting=req.world_setting,
            character_hint=req.character_hint,
            style_profile=req.style_profile,
            plot_outline=req.plot_outline,
            existing_characters=req.existing_characters,
        )
    except GenerationServiceError as exc:
        logger.exception("配角生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GeneratePlotRequest(BaseModel):
    """剧情大纲生成请求体。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="主要角色列表")

    plot_hint: str = Field(..., min_length=1, description="剧情主线诉求")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    target_total_chapters: int | None = Field(default=None, ge=1, description="预期总章数（None=不限制）")


@router.post("/plot", response_model=PlotOutline)
async def generate_plot(req: GeneratePlotRequest) -> PlotOutline:
    """基于世界观和角色生成剧情大纲。"""
    try:
        return await _service.generate_plot(
            world_setting=req.world_setting,
            characters=req.characters,
            plot_hint=req.plot_hint,
            style_profile=req.style_profile,
            target_total_chapters=req.target_total_chapters,
        )
    except GenerationServiceError as exc:
        logger.exception("剧情生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateArcsForVolumeRequest(BaseModel):
    """为指定卷生成弧线的请求体。"""

    volume: dict = Field(..., description="卷信息")
    world_setting: WorldSetting = Field(..., description="世界观")
    characters: list[Character] = Field(..., min_length=1, description="角色列表")
    target_total_chapters: int = Field(..., ge=1, description="全书预期章数")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="已完成弧线摘要")
    timeline: list[dict] = Field(default_factory=list, description="最近 timeline")
    volume_order: int = Field(default=1, ge=1, description="卷序号")
    estimated_chapters: int = Field(default=200, ge=1, description="本卷预计章数")
    start_chapter: int = Field(default=1, ge=1, description="本卷起始章节号")
    all_volumes: list[dict] = Field(default_factory=list, description="全书所有卷的摘要信息（含 order/title/summary/estimated_chapters）")


@router.post("/arcs_for_volume")
async def generate_arcs_for_volume(req: GenerateArcsForVolumeRequest) -> dict:
    """为指定卷生成弧线结构。"""
    try:
        volume = Volume(**req.volume)
        arcs = await _service.generate_arcs_for_volume(
            volume=volume,
            world_setting=req.world_setting,
            characters=req.characters,
            target_total_chapters=req.target_total_chapters,
            novel_summary=req.novel_summary,
            arc_summaries=req.arc_summaries,
            timeline=req.timeline,
            volume_order=req.volume_order,
            estimated_chapters=req.estimated_chapters,
            start_chapter=req.start_chapter,
            all_volumes=req.all_volumes,
        )
        return {"arcs": arcs}
    except GenerationServiceError as exc:
        logger.exception("卷弧线生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class ArcResolutionCheckRequest(BaseModel):
    """弧线冲突解决检查请求体。"""

    arc_core_conflict: str = Field(..., min_length=1, description="弧线核心冲突")
    arc_resolution: str = Field(..., min_length=1, description="弧线收束条件")
    timeline: list[dict] = Field(default_factory=list, description="最近的 timeline 条目")


@router.post("/arc_resolution_check")
async def check_arc_resolution(req: ArcResolutionCheckRequest) -> dict:
    """检查弧线核心冲突是否已解决。"""
    try:
        return await _service.check_arc_resolution(
            arc_core_conflict=req.arc_core_conflict,
            arc_resolution=req.arc_resolution,
            timeline=req.timeline,
        )
    except GenerationServiceError as exc:
        logger.exception("弧线冲突检查失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GeneratePhasesForArcRequest(BaseModel):
    """为单个弧线生成阶段里程碑请求体。"""

    arc: StoryArc = Field(..., description="故事弧线")
    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="角色列表")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")


@router.post("/phases_for_arc")
async def generate_phases_for_arc(req: GeneratePhasesForArcRequest) -> list[dict]:
    """为单个弧线生成阶段里程碑。"""
    try:
        phases = await _service.generate_phases_for_arc(
            arc=req.arc,
            world_setting=req.world_setting,
            characters=req.characters,
            style_profile=req.style_profile,
        )
        return phases
    except GenerationServiceError as exc:
        logger.exception("阶段里程碑生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ------------------------------------------------------------------
# 章内细纲生成（路线 B 第一步）
# ------------------------------------------------------------------


class GenerateChapterOutlineRequest(BaseModel):
    """章内细纲生成请求体。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="本章出场角色")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    previous_summary: str = Field(default="", description="前文概要（可选）")
    chapter_number: int = Field(default=1, ge=1, description="章节序号")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    timeline: list[TimelineEntry] = Field(
        default_factory=list,
        description="历史时间线（长篇连载用）",
    )
    target_total_chapters: int | None = Field(
        default=None, ge=1, description="预期完结章数（可为空，传入后触发智能完结控场）"
    )
    words_per_chapter: int = Field(
        default=3000, ge=500, le=50000, description="单章目标字数"
    )
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc: dict | None = Field(default=None, description="当前活跃弧线")


@router.post("/chapter_outline", response_model=ChapterOutline)
async def generate_chapter_outline(req: GenerateChapterOutlineRequest) -> ChapterOutline:
    """路线 B 第一步：AI 生成章内细纲（3~4 个细分情节小节），供用户干预编辑。"""
    try:
        return await _service.generate_chapter_outline(
            world_setting=req.world_setting,
            characters=req.characters,
            plot_outline=req.plot_outline,
            previous_summary=req.previous_summary,
            chapter_number=req.chapter_number,
            style_profile=req.style_profile,
            timeline=req.timeline or None,
            target_total_chapters=req.target_total_chapters,
            words_per_chapter=req.words_per_chapter,
            volume_summaries=req.volume_summaries or None,
            novel_summary=req.novel_summary,
            arc_summaries=req.arc_summaries or None,
            current_arc=req.current_arc,
        )
    except GenerationServiceError as exc:
        logger.exception("章内细纲生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ------------------------------------------------------------------
# 基于细纲扩写正文（路线 B 第二步）
# ------------------------------------------------------------------


class GenerateChapterFromOutlineRequest(BaseModel):
    """基于细纲扩写正文请求体。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="本章出场角色")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    previous_summary: str = Field(default="", description="前文概要（可选）")
    chapter_number: int = Field(default=1, ge=1, description="章节序号")
    chapter_outline: ChapterOutline = Field(..., description="用户确认/编辑后的章内细纲")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    timeline: list[TimelineEntry] = Field(
        default_factory=list,
        description="历史时间线（长篇连载用）",
    )
    target_total_chapters: int | None = Field(
        default=None, ge=1, description="预期完结章数（传入后触发智能完结控场）"
    )
    words_per_chapter: int = Field(
        default=3000, ge=500, le=50000, description="单章目标字数，AI 必须尽力达到"
    )
    temp_injection: str | None = Field(
        default=None, max_length=1000, description="【导演模式】本章临时加戏指令"
    )
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc: dict | None = Field(default=None, description="当前活跃弧线")


@router.post("/chapter_from_outline/stream")
async def generate_chapter_from_outline_stream(
    req: GenerateChapterFromOutlineRequest,
    ctx: tuple = Depends(get_optional_novel_context),
) -> StreamingResponse:
    """路线 B 第二步（流式版）：用户确认细纲后，流式扩写正文（SSE 打字机效果）。"""
    workspace, novel_title = ctx
    char_names = [c.name for c in req.characters] if req.characters else []
    outline_text = " ".join(it.description for it in req.chapter_outline.items) if req.chapter_outline else ""
    char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
        workspace, novel_title, req.chapter_number,
        character_names=char_names,
        chapter_outline_text=outline_text,
        timeline=req.timeline,
        chapter_outline=req.chapter_outline,
        world_setting=req.world_setting,
        characters=req.characters,
        plot=req.plot_outline,
    )
    _inject_market_context(workspace)

    stream = _service.generate_chapter_from_outline_stream(
        world_setting=req.world_setting,
        characters=req.characters,
        plot_outline=req.plot_outline,
        previous_summary=req.previous_summary,
        chapter_number=req.chapter_number,
        chapter_outline=req.chapter_outline,
        target_total_chapters=req.target_total_chapters,
        words_per_chapter=req.words_per_chapter,
        style_profile=req.style_profile,
        timeline=req.timeline or None,
        temp_injection=req.temp_injection,
        volume_summaries=req.volume_summaries,
        novel_summary=req.novel_summary,
        arc_summaries=req.arc_summaries,
        current_arc=req.current_arc,
        character_states_context=char_ctx,
        foreshadowing_context=fs_ctx,
        smart_context=smart_ctx,
        story_context=story_ctx,
        relationship_context=rel_ctx,
    )

    async def event_stream():
        async for event in stream:
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/chapter_from_outline", response_model=Chapter)
async def generate_chapter_from_outline(
    req: GenerateChapterFromOutlineRequest,
    ctx: tuple = Depends(get_optional_novel_context),
) -> Chapter:
    """路线 B 第二步：用户确认细纲后，AI 严格顺着各小节深度扩写，卡死字数目标。"""
    try:
        # 加载注册表上下文（如果 headers 存在）
        workspace, novel_title = ctx
        char_names = [c.name for c in req.characters] if req.characters else []
        outline_text = " ".join(it.description for it in req.chapter_outline.items) if req.chapter_outline else ""
        char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
            workspace, novel_title, req.chapter_number,
            character_names=char_names,
            chapter_outline_text=outline_text,
            timeline=req.timeline,
            chapter_outline=req.chapter_outline,
            world_setting=req.world_setting,
            characters=req.characters,
            plot=req.plot_outline,
        )
        _inject_market_context(workspace)

        return await _service.generate_chapter_from_outline(
            world_setting=req.world_setting,
            characters=req.characters,
            plot_outline=req.plot_outline,
            previous_summary=req.previous_summary,
            chapter_number=req.chapter_number,
            chapter_outline=req.chapter_outline,
            target_total_chapters=req.target_total_chapters,
            words_per_chapter=req.words_per_chapter,
            style_profile=req.style_profile,
            timeline=req.timeline or None,
            temp_injection=req.temp_injection,
            volume_summaries=req.volume_summaries or None,
            novel_summary=req.novel_summary,
            arc_summaries=req.arc_summaries or None,
            current_arc=req.current_arc,
            character_states_context=char_ctx,
            foreshadowing_context=fs_ctx,
            smart_context=smart_ctx,
            story_context=story_ctx,
        )
    except GenerationServiceError as exc:
        logger.exception("章节扩写失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ------------------------------------------------------------------
# 流式章节生成（SSE）
# ------------------------------------------------------------------


class GenerateChapterStreamRequest(BaseModel):
    """流式章节生成请求体（新增 target_total_chapters 支持）。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="本章出场角色")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    previous_summary: str = Field(default="", description="前文概要（可选）")
    chapter_number: int = Field(default=1, ge=1, description="章节序号")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    timeline: list[TimelineEntry] = Field(
        default_factory=list,
        description="历史时间线（长篇连载用）",
    )
    target_total_chapters: int | None = Field(
        default=None, ge=1, description="预期完结章数（传入后触发智能完结控场）"
    )
    words_per_chapter: int = Field(
        default=3000, ge=500, le=50000, description="每章目标字数"
    )
    temp_injection: str | None = Field(
        default=None, max_length=1000, description="【导演模式】本章临时加戏指令"
    )
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc: dict | None = Field(default=None, description="当前活跃弧线")


@router.post("/chapter/stream")
async def generate_chapter_stream(
    req: GenerateChapterStreamRequest,
    ctx: tuple = Depends(get_optional_novel_context),
) -> StreamingResponse:
    """基于世界观、角色和剧情节点流式生成章节正文（SSE 打字机效果）。"""
    # 加载注册表上下文（如果 headers 存在）
    workspace, novel_title = ctx
    char_names = [c.name for c in req.characters] if req.characters else []
    char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
        workspace, novel_title, req.chapter_number,
        character_names=char_names,
        timeline=req.timeline,
        chapter_outline=None,  # 此端点无细纲
        world_setting=req.world_setting,
        characters=req.characters,
        plot=req.plot_outline,
    )
    _inject_market_context(workspace)

    # 加载风格参考（来自拆文分析库）
    style_refs = ""
    if workspace and novel_title:
        try:
            from data.analysis_library import get_analysis_library
            library = get_analysis_library(workspace, novel_title)
            style_refs = library.build_style_references()
        except Exception as exc:
            logger.debug("加载风格参考失败: %s", exc)

    stream = _service.generate_chapter_stream(
        world_setting=req.world_setting,
        characters=req.characters,
        plot_outline=req.plot_outline,
        previous_summary=req.previous_summary,
        chapter_number=req.chapter_number,
        style_profile=req.style_profile,
        timeline=req.timeline or None,
        target_total_chapters=req.target_total_chapters,
        words_per_chapter=req.words_per_chapter,
        temp_injection=req.temp_injection,
        volume_summaries=req.volume_summaries,
        novel_summary=req.novel_summary,
        arc_summaries=req.arc_summaries,
        current_arc=req.current_arc,
        character_states_context=char_ctx,
        foreshadowing_context=fs_ctx,
        smart_context=smart_ctx,
        story_context=story_ctx,
        relationship_context=rel_ctx,
        style_references=style_refs,
    )

    async def event_stream():
        async for event in stream:
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ------------------------------------------------------------------
# 章节生成（原有 — 非流式 / 一次性返回）
# ------------------------------------------------------------------


class GenerateChapterRequest(BaseModel):
    """章节生成请求体（原有接口，新增 target_total_chapters 支持）。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="本章出场角色")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    previous_summary: str = Field(default="", description="前文概要（可选）")
    chapter_number: int = Field(default=1, ge=1, description="章节序号")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    timeline: list[TimelineEntry] = Field(
        default_factory=list,
        description="历史时间线（长篇连载用），注入 System Prompt 作为既定事实约束",
    )
    target_total_chapters: int | None = Field(
        default=None, ge=1, description="预期完结章数（传入后触发智能完结控场）"
    )
    words_per_chapter: int = Field(
        default=3000, ge=500, le=50000, description="每章目标字数"
    )
    temp_injection: str | None = Field(
        default=None, max_length=1000, description="【导演模式】本章临时加戏指令"
    )
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc: dict | None = Field(default=None, description="当前活跃弧线")


@router.post("/chapter", response_model=Chapter)
async def generate_chapter(
    req: GenerateChapterRequest,
    ctx: tuple = Depends(get_optional_novel_context),
) -> Chapter:
    """基于世界观、角色和剧情节点生成章节内容（非流式，一次性返回）。"""
    try:
        # 加载注册表上下文（如果 headers 存在）
        workspace, novel_title = ctx
        char_names = [c.name for c in req.characters] if req.characters else []
        char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
            workspace, novel_title, req.chapter_number,
            character_names=char_names,
            timeline=req.timeline,
            chapter_outline=None,  # 此端点无细纲
            world_setting=req.world_setting,
            characters=req.characters,
            plot=req.plot_outline,
        )
        _inject_market_context(workspace)

        return await _service.generate_chapter(
            world_setting=req.world_setting,
            characters=req.characters,
            plot_outline=req.plot_outline,
            previous_summary=req.previous_summary,
            chapter_number=req.chapter_number,
            style_profile=req.style_profile,
            timeline=req.timeline or None,
            target_total_chapters=req.target_total_chapters,
            words_per_chapter=req.words_per_chapter,
            temp_injection=req.temp_injection,
            volume_summaries=req.volume_summaries,
            novel_summary=req.novel_summary,
            arc_summaries=req.arc_summaries,
            current_arc=req.current_arc,
            character_states_context=char_ctx,
            foreshadowing_context=fs_ctx,
            smart_context=smart_ctx,
            story_context=story_ctx,
        )
    except GenerationServiceError as exc:
        logger.exception("章节生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateNovelTitleRequest(BaseModel):
    """书名重新生成请求体。"""

    world_setting: WorldSetting = Field(..., description="当前世界观")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    characters: list[Character] = Field(..., min_length=1, description="已生成的角色列表")
    plot_outline: PlotOutline | None = Field(default=None, description="当前剧情大纲（可选）")


@router.post("/novel_title")
async def generate_novel_title(req: GenerateNovelTitleRequest) -> dict[str, str]:
    """基于当前世界观、风格、角色和剧情大纲，AI 重新生成网文书名。"""
    try:
        title = await _service.generate_novel_title(
            world_setting=req.world_setting,
            style_profile=req.style_profile,
            characters=req.characters,
            plot_outline=req.plot_outline,
        )
        return {"title": title}
    except GenerationServiceError as exc:
        logger.exception("书名重新生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateBookDescriptionRequest(BaseModel):
    """本书简介生成请求体 — 在剧情大纲与书名之间。"""

    world_setting: WorldSetting = Field(..., description="当前世界观")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    characters: list[Character] = Field(..., min_length=1, description="已生成的角色列表")
    plot_outline: PlotOutline | None = Field(default=None, description="当前剧情大纲（可选）")


@router.post("/book_description")
async def generate_book_description(
    req: GenerateBookDescriptionRequest,
) -> dict[str, str]:
    """基于世界观、风格、角色和可选剧情大纲，AI 一键生成本书简介（150~300 字封底文案风格）。"""
    try:
        description = await _service.generate_book_description(
            world_setting=req.world_setting,
            style_profile=req.style_profile,
            characters=req.characters,
            plot_outline=req.plot_outline,
        )
        return {"description": description}
    except GenerationServiceError as exc:
        logger.exception("本书简介生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateStoryOutlineIdeaRequest(BaseModel):
    """剧情脑洞推演请求体 — 第四步：一键智能推演大纲。"""

    world_description: str = Field(..., min_length=1, description="当前世界观描述")
    characters: list[Character] = Field(..., min_length=1, description="已生成的角色卡列表")
    target_chapters: str = Field(default="300", description="目标总章数（字符串），用于控制 AI 推演的篇幅规模")


@router.post("/story_outline_idea")
async def generate_story_outline_idea(
    req: GenerateStoryOutlineIdeaRequest,
) -> dict[str, str]:
    """基于已有世界观和角色卡，推演全书弧线级架构（Volume → Arc 二层结构）。

    AI 深度结合世界观危机与核心角色性格/金手指，按 target_chapters 目标篇幅
    规划卷结构与故事弧线，输出含书籍基础属性 + 卷弧二层结构的完整大纲。
    """
    try:
        # world_description 作为伪 WorldSetting 传递给 service 的 build_world_context
        world_setting = WorldSetting(
            name="临时世界观",
            core_rules=req.world_description,
            historical_background=req.world_description,
        )
        idea = await _service.generate_story_outline_idea(
            world_setting=world_setting,
            characters=req.characters,
            target_chapters=req.target_chapters,
        )
        return {"idea": idea}
    except GenerationServiceError as exc:
        logger.exception("剧情脑洞推演失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateRandomIdeaRequest(BaseModel):
    """随机脑洞生成请求体。"""

    examples: list[str] = Field(
        ..., min_length=3, max_length=3, description="前端随机附带的 3 条本地灵感示例"
    )


@router.post("/random_idea")
async def generate_random_idea(req: GenerateRandomIdeaRequest) -> dict[str, str]:
    """基于前端提供的 3 条本地灵感示例 (Few-Shot)，AI 生成一个全新的 50 字脑洞。"""
    try:
        idea = await _service.generate_random_idea(examples=req.examples)
        return {"idea": idea}
    except GenerationServiceError as exc:
        logger.exception("随机脑洞生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateRandomIdeaFullRequest(BaseModel):
    """「爆款风格」AI 脑洞生成请求体。"""

    preset_context: str = Field(
        ..., min_length=1, description="三大爆款预设的上下文描述，供 AI 随机选择"
    )
    preferred_style: str | None = Field(
        None,
        description="指定风格 ID（tomato_爽文 / qidian_硬核玄幻 / naodong_无限流），None 表示随机",
    )


@router.post("/random_idea_full")
async def generate_random_idea_full(
    req: GenerateRandomIdeaFullRequest,
) -> dict:
    """基于三大爆款预设，让 AI 随机选择一个风格生成完整的结构化脑洞。

    返回完整的 IdeaItem JSON（含 id/name/emoji/description/targetPresetId/world_description）。
    用于前端随机脑洞按钮在超过刷新阈值后的 AI 接管模式。
    """
    try:
        idea = await _service.generate_random_idea_full(
            preset_context=req.preset_context,
            preferred_style=req.preferred_style,
        )
        return {"idea": idea}
    except GenerationServiceError as exc:
        logger.exception("爆款风格脑洞生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ------------------------------------------------------------------
# 时间线记忆更新
# ------------------------------------------------------------------


class TimelineUpdateRequest(BaseModel):
    """时间线记忆提取请求体。"""

    chapter_content: str = Field(..., min_length=1, description="刚生成的章节正文")
    chapter_number: int = Field(..., ge=1, description="刚生成的章节序号")
    world_setting: WorldSetting = Field(..., description="当前世界观")
    characters: list[Character] = Field(
        default_factory=list, description="本世界观下的所有主要角色"
    )


@router.post("/timeline_update", response_model=TimelineEntry)
async def generate_timeline_update(req: TimelineUpdateRequest) -> TimelineEntry:
    """调用大模型阅读最新章节正文，提取【本章剧情摘要】和【关键状态变更】。

    每次写完一章后调用此接口，将结果持久化到前端的 timeline 数组中，
    后续写新章节时通过 timeline 字段回传，注入 System Prompt 作为既定事实约束。
    """
    try:
        return await _service.generate_timeline_update(
            chapter_content=req.chapter_content,
            chapter_number=req.chapter_number,
            world_setting=req.world_setting,
            characters=req.characters,
        )
    except GenerationServiceError as exc:
        logger.exception("时间线记忆提取失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── 分层记忆系统 — 摘要生成 API ─────────────────────────


class VolumeSummaryRequest(BaseModel):
    """卷级摘要生成请求。"""

    volume_number: int = Field(..., ge=1, description="卷序号")
    start_chapter: int = Field(..., ge=1, description="起始章节号")
    end_chapter: int = Field(..., ge=1, description="结束章节号")
    chapter_summaries: list[dict] = Field(..., description="本卷各章摘要列表")
    world_setting: dict | None = Field(default=None, description="世界观设定（可选）")


class NovelSummaryRequest(BaseModel):
    """全书级摘要生成请求。"""

    title: str = Field(..., description="书名")
    genre: str = Field(default="通用", description="类型")
    total_chapters: int = Field(..., ge=1, description="当前总章数")
    volume_summaries: list[dict] = Field(..., description="卷级摘要列表")
    world_description: str = Field(default="", description="世界观描述")


@router.post("/volume_summary")
async def generate_volume_summary(req: VolumeSummaryRequest) -> dict:
    """将 10-20 章的详细摘要合并为卷级摘要。"""
    try:
        world = WorldSetting(**req.world_setting) if req.world_setting else None
        result = await _service.generate_volume_summary(
            volume_number=req.volume_number,
            start_chapter=req.start_chapter,
            end_chapter=req.end_chapter,
            chapter_summaries=req.chapter_summaries,
            world_setting=world,
        )
        return result
    except GenerationServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/novel_summary")
async def generate_novel_summary(req: NovelSummaryRequest) -> dict:
    """基于卷级摘要生成全书级摘要。"""
    try:
        result = await _service.generate_novel_summary(
            title=req.title,
            genre=req.genre,
            total_chapters=req.total_chapters,
            volume_summaries=req.volume_summaries,
            world_description=req.world_description,
        )
        return result
    except GenerationServiceError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── 弧线续写引擎 API ─────────────────────────────────


class ArcContinuationRequest(BaseModel):
    """弧线续写规划请求。"""

    world_setting: WorldSetting = Field(..., description="世界观设定")
    characters: list[Character] = Field(..., min_length=1, description="角色列表")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    timeline: list[TimelineEntry] = Field(default_factory=list, description="全量时间线")
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    current_arcs: list[dict] = Field(default_factory=list, description="已规划的弧线列表")
    next_arc_order: int = Field(..., ge=1, description="新弧线序号")
    next_start_chapter: int = Field(..., ge=1, description="新弧线起始章节号")
    user_direction: str = Field(default="", description="用户续写方向/要求")


class ArcSummaryRequest(BaseModel):
    """弧线级摘要生成请求。"""

    arc: dict = Field(..., description="弧线信息 {id, title, start_chapter, end_chapter}")
    chapter_summaries: list[dict] = Field(..., description="本弧线内各章摘要列表")
    planned_foreshadowing: list[str] = Field(default_factory=list, description="本弧线计划要埋下的伏笔")


@router.post("/arc_continuation")
async def generate_arc_continuation(req: ArcContinuationRequest) -> dict:
    """基于全书状态生成下一个故事弧线规划。"""
    try:
        result = await _service.generate_arc_continuation(
            world_setting=req.world_setting,
            characters=req.characters,
            plot_outline=req.plot_outline,
            timeline=req.timeline,
            volume_summaries=req.volume_summaries,
            novel_summary=req.novel_summary,
            current_arcs=req.current_arcs,
            next_arc_order=req.next_arc_order,
            next_start_chapter=req.next_start_chapter,
            user_direction=req.user_direction,
        )
        return result
    except GenerationServiceError as exc:
        logger.exception("弧线续写规划生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/arc_summary")
async def generate_arc_summary(req: ArcSummaryRequest) -> dict:
    """将一个完整弧线的剧情压缩为弧线级摘要。"""
    try:
        result = await _service.generate_arc_summary(
            arc=req.arc,
            chapter_summaries=req.chapter_summaries,
            planned_foreshadowing=req.planned_foreshadowing,
        )
        return result
    except GenerationServiceError as exc:
        logger.exception("弧线级摘要生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── 卷拆分 API ─────────────────────────────────


class SplitVolumeRequest(BaseModel):
    """卷拆分请求。"""

    title: str = Field(..., description="原卷标题")
    summary: str = Field(default="", description="原卷概要")
    estimated_chapters: int = Field(..., ge=1, description="原卷章数")
    max_chapters_per_vol: int = Field(default=200, ge=50, description="每卷章数上限")


@router.post("/split_volume")
async def split_volume(req: SplitVolumeRequest) -> dict:
    """将一个大卷拆分为 2~3 个子卷。"""
    try:
        volumes_data = [{
            "title": req.title,
            "summary": req.summary,
            "estimated_chapters": req.estimated_chapters,
            "division_criteria": "",
        }]
        result = await _service._split_oversized_volumes(
            volumes_data, req.max_chapters_per_vol,
        )
        return {"sub_volumes": result}
    except Exception as exc:
        logger.exception("卷拆分失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ------------------------------------------------------------------
# 批量细纲生成 + 批量扩写
# ------------------------------------------------------------------


class GenerateBatchOutlinesRequest(BaseModel):
    """批量细纲生成请求体。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="角色列表")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    start_chapter: int = Field(..., ge=1, description="起始章节号")
    batch_size: int = Field(default=8, ge=1, le=10, description="批量生成章节数")
    previous_summary: str = Field(default="", description="前文概要")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    timeline: list[TimelineEntry] = Field(default_factory=list, description="历史时间线")
    target_total_chapters: int | None = Field(default=None, ge=1, description="预期完结章数")
    words_per_chapter: int = Field(default=3000, ge=500, le=50000, description="单章目标字数")
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc: dict | None = Field(default=None, description="当前活跃弧线")


@router.post("/batch-outlines", response_model=list[ChapterOutline])
async def generate_batch_outlines(req: GenerateBatchOutlinesRequest) -> list[ChapterOutline]:
    """批量生成 N 章细纲（路线 B 第一步批量版）。"""
    try:
        return await _service.generate_batch_outlines(
            world_setting=req.world_setting,
            characters=req.characters,
            plot_outline=req.plot_outline,
            start_chapter=req.start_chapter,
            batch_size=req.batch_size,
            previous_summary=req.previous_summary,
            style_profile=req.style_profile,
            timeline=req.timeline or None,
            target_total_chapters=req.target_total_chapters,
            words_per_chapter=req.words_per_chapter,
            volume_summaries=req.volume_summaries or None,
            novel_summary=req.novel_summary,
            arc_summaries=req.arc_summaries or None,
            current_arc=req.current_arc,
        )
    except GenerationServiceError as exc:
        logger.exception("批量细纲生成失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class GenerateBatchExpandRequest(BaseModel):
    """批量扩写请求体（用户确认细纲后调用）。"""

    world_setting: WorldSetting = Field(..., description="前置世界观")
    characters: list[Character] = Field(..., min_length=1, description="角色列表")
    plot_outline: PlotOutline = Field(..., description="剧情大纲")
    start_chapter: int = Field(..., ge=1, description="起始章节号")
    chapter_outlines: list[ChapterOutline] = Field(..., min_length=1, max_length=10, description="用户确认的细纲列表")
    previous_summary: str = Field(default="", description="前文概要")
    style_profile: StyleProfile | None = Field(default=None, description="爆款风格配置")
    timeline: list[TimelineEntry] = Field(default_factory=list, description="历史时间线")
    target_total_chapters: int | None = Field(default=None, ge=1, description="预期完结章数")
    words_per_chapter: int = Field(default=3000, ge=500, le=50000, description="单章目标字数")
    volume_summaries: list[dict] = Field(default_factory=list, description="卷级摘要列表")
    novel_summary: dict | None = Field(default=None, description="全书摘要")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc: dict | None = Field(default=None, description="当前活跃弧线")


@router.post("/batch-expand")
async def generate_batch_expand(req: GenerateBatchExpandRequest) -> StreamingResponse:
    """流式批量扩写：逐章顺序生成，每章字级流式输出。"""
    stream = _service.generate_batch_sequential_stream(
        world_setting=req.world_setting,
        characters=req.characters,
        plot_outline=req.plot_outline,
        start_chapter=req.start_chapter,
        chapter_outlines=req.chapter_outlines,
        previous_summary=req.previous_summary,
        style_profile=req.style_profile,
        timeline=req.timeline or None,
        target_total_chapters=req.target_total_chapters,
        words_per_chapter=req.words_per_chapter,
        volume_summaries=req.volume_summaries or None,
        novel_summary=req.novel_summary,
        arc_summaries=req.arc_summaries or None,
        current_arc=req.current_arc,
    )

    async def event_stream():
        async for event in stream:
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── 章节审核 API ─────────────────────────────────────


class ReviewChapterRequest(BaseModel):
    """章节审核请求体（合并审核+一致性校验）。"""

    chapter_content: str = Field(..., min_length=1, description="待审核章节正文")
    chapter_number: int = Field(..., ge=1, description="章节序号")
    recent_summaries: str = Field(default="", description="前几章摘要（用于检查连续性）")
    arc_context: str = Field(default="", description="当前弧线/卷设定信息")
    character_states: str = Field(default="", description="角色当前状态上下文")
    world_rules: str = Field(default="", description="世界观核心规则")
    recent_timeline: str = Field(default="", description="近期时间线上下文")


@router.post("/review_chapter")
async def review_chapter(
    req: ReviewChapterRequest,
    ctx: tuple = Depends(get_optional_novel_context),
) -> dict:
    """章节审核+一致性校验（合并为单次 LLM 调用）。

    非阻塞设计，审核失败时默认通过。
    审核结果会持久化到 review_log.json。
    Returns: {"review": ReviewResult, "consistency": {"consistent": bool, "issues": [...]}}
    """
    from config.settings import settings
    from services.chapter_reviewer import ChapterReviewer, get_review_log

    # 检查审核开关
    if not settings.REVIEW_ENABLED:
        return {
            "review": ReviewResult(
                passed=True,
                total_score=100,
                summary="审核已关闭",
                chapter_number=req.chapter_number,
            ),
            "consistency": {"consistent": True, "issues": []},
        }

    reviewer = ChapterReviewer()
    result = await reviewer.review_and_validate(
        chapter_content=req.chapter_content,
        chapter_number=req.chapter_number,
        recent_summaries=req.recent_summaries,
        arc_context=req.arc_context,
        character_states=req.character_states,
        world_rules=req.world_rules,
        recent_timeline=req.recent_timeline,
    )

    # 持久化审核日志
    workspace, novel_title = ctx
    if workspace and novel_title:
        try:
            log = get_review_log(workspace, novel_title)
            log.add_result(result["review"])
        except Exception:
            logger.warning("审核日志持久化失败", exc_info=True)

    return result


# ------------------------------------------------------------------
# 伏笔系统路由 (Foreshadowing System Routes)
# ------------------------------------------------------------------


def _get_fs_service(workspace: str, novel_title: str):
    """获取伏笔服务实例。"""
    from services.foreshadowing_service import get_foreshadowing_service
    return get_foreshadowing_service(workspace, novel_title)


@router.get("/foreshadowing")
async def list_foreshadowing(ctx: tuple = Depends(get_novel_context)) -> dict:
    """获取所有伏笔列表。"""
    workspace, novel_title = ctx
    try:
        fs_service = _get_fs_service(workspace, novel_title)
        items = fs_service.get_all()
        return {"items": items, "total": len(items)}
    except Exception as exc:
        logger.exception("获取伏笔列表失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class DetectForeshadowingRequest(BaseModel):
    """伏笔检测请求体。"""

    chapter_content: str = Field(..., description="章节正文")
    chapter_number: int = Field(..., ge=1, description="章节号")
    plot_outline: dict | None = Field(default=None, description="剧情大纲（可选，传入时同时推荐回收目标）")


@router.post("/foreshadowing/detect")
async def detect_foreshadowing(
    req: DetectForeshadowingRequest,
    ctx: tuple = Depends(get_novel_context),
) -> dict:
    """从章节内容中检测伏笔并自动保存。"""
    workspace, novel_title = ctx
    logger.info("伏笔检测请求: workspace=%s, novel=%s, chapter=%d, content_len=%d",
                workspace, novel_title, req.chapter_number, len(req.chapter_content))
    try:
        fs_service = _get_fs_service(workspace, novel_title)

        # 获取 plot_outline：优先用请求体传入的，没有则从磁盘加载
        plot_outline = None
        if req.plot_outline:
            try:
                plot_outline = PlotOutline(**req.plot_outline)
            except Exception as exc:
                logger.debug("解析请求体 plot_outline 失败: %s", exc)
        if not plot_outline:
            try:
                from data import draft_manager
                draft_data = draft_manager.load(workspace=workspace, novel_title=novel_title)
                if draft_data:
                    plot_dict = draft_data.get("plot")
                    if plot_dict:
                        plot_outline = PlotOutline(**plot_dict)
            except Exception as exc:
                logger.debug("从磁盘加载 plot_outline 失败: %s", exc)

        detected = await fs_service.detect_from_chapter(
            chapter_content=req.chapter_content,
            chapter_number=req.chapter_number,
            plot=plot_outline,
        )
        # 自动保存检测到的伏笔
        saved = []
        for fs in detected:
            saved.append(fs_service.add(fs))
        logger.info("伏笔检测完成: 检测到%d条, 保存%d条", len(detected), len(saved))
        return {"foreshadowing": saved, "count": len(saved)}
    except Exception as exc:
        logger.exception("伏笔检测失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class UpdateForeshadowingRequest(BaseModel):
    """伏笔更新请求体。"""

    content: str | None = None
    scale: str | None = None
    priority: str | None = None
    status: str | None = None
    target_volume: int | None = None
    target_arc: str | None = None
    target_milestone: int | None = None
    target_chapter_hint: int | None = None
    recommend_reason: str | None = None
    related_characters: list[str] | None = None
    notes: str | None = None


@router.put("/foreshadowing/{fs_id}")
async def update_foreshadowing(
    fs_id: str,
    req: UpdateForeshadowingRequest,
    ctx: tuple = Depends(get_novel_context),
) -> dict:
    """更新伏笔。"""
    workspace, novel_title = ctx
    try:
        fs_service = _get_fs_service(workspace, novel_title)
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        result = fs_service.update(fs_id, updates)
        if not result:
            raise HTTPException(status_code=404, detail="伏笔不存在")
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("更新伏笔失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.delete("/foreshadowing/{fs_id}")
async def delete_foreshadowing(
    fs_id: str,
    ctx: tuple = Depends(get_novel_context),
) -> dict:
    """删除伏笔。"""
    workspace, novel_title = ctx
    try:
        fs_service = _get_fs_service(workspace, novel_title)
        if not fs_service.delete(fs_id):
            raise HTTPException(status_code=404, detail="伏笔不存在")
        return {"ok": True}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("删除伏笔失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class ResolveForeshadowingRequest(BaseModel):
    """伏笔回收请求体。"""

    chapter_number: int = Field(..., ge=1, description="回收章节号")


@router.post("/foreshadowing/{fs_id}/resolve")
async def resolve_foreshadowing(
    fs_id: str,
    req: ResolveForeshadowingRequest,
    ctx: tuple = Depends(get_novel_context),
) -> dict:
    """标记伏笔为已回收。"""
    workspace, novel_title = ctx
    try:
        fs_service = _get_fs_service(workspace, novel_title)
        result = fs_service.resolve(fs_id, req.chapter_number)
        if not result:
            raise HTTPException(status_code=404, detail="伏笔不存在")
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("标记伏笔回收失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class RecommendForeshadowingRequest(BaseModel):
    """伏笔回收推荐请求体。"""

    foreshadowing_content: str = Field(..., description="伏笔内容")
    foreshadowing_scale: str = Field(
        default="medium", description="伏笔规模：small/medium/large"
    )
    current_chapter: int = Field(..., ge=1, description="当前章节号")
    plot: PlotOutline = Field(..., description="剧情大纲")


@router.post("/foreshadowing/recommend")
async def recommend_foreshadowing_recovery(req: RecommendForeshadowingRequest) -> dict:
    """为伏笔推荐回收点。"""
    try:
        recommendation = await _service.recommend_foreshadowing_recovery(
            foreshadowing_content=req.foreshadowing_content,
            foreshadowing_scale=req.foreshadowing_scale,
            current_chapter=req.current_chapter,
            plot=req.plot,
        )
        return recommendation
    except GenerationServiceError as exc:
        logger.exception("伏笔回收推荐失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class ForeshadowingReminderRequest(BaseModel):
    """伏笔回收提醒请求体。"""

    current_chapter: int = Field(..., ge=1, description="当前章节号")
    plot: PlotOutline = Field(..., description="剧情大纲")


@router.post("/foreshadowing/reminder")
async def get_foreshadowing_reminder(
    req: ForeshadowingReminderRequest,
    ctx: tuple = Depends(get_novel_context),
) -> dict:
    """构建伏笔回收提醒提示块。"""
    workspace, novel_title = ctx
    try:
        fs_service = _get_fs_service(workspace, novel_title)
        reminder = fs_service.build_reminder_block(
            current_chapter=req.current_chapter,
            plot=req.plot,
        )
        return {"reminder": reminder}
    except Exception as exc:
        logger.exception("伏笔回收提醒构建失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


class ReviewChapterWithForeshadowingRequest(BaseModel):
    """带伏笔检测的章节审核请求体。"""

    chapter: Chapter = Field(..., description="章节对象")
    recent_summaries: str = Field(default="", description="前几章摘要")
    arc_context: str = Field(default="", description="当前弧线上下文")
    character_states: str = Field(default="", description="角色状态")
    world_rules: str = Field(default="", description="世界观规则")


@router.post("/review_chapter_with_foreshadowing")
async def review_chapter_with_foreshadowing(
    req: ReviewChapterWithForeshadowingRequest,
) -> dict:
    """带伏笔检测的章节审核 — 同时返回审核结果和检测到的伏笔。"""
    try:
        result = await _service.review_chapter(
            chapter=req.chapter,
            recent_summaries=req.recent_summaries,
            arc_context=req.arc_context,
            character_states=req.character_states,
            world_rules=req.world_rules,
        )
        return {
            "review": result["review"],
            "detected_foreshadowing": result["detected_foreshadowing"],
        }
    except GenerationServiceError as exc:
        logger.exception("章节审核失败")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── 市场风向数据 ──────────────────────────────────────────

@router.get("/market-trends")
async def get_market_trends(workspace: str = Depends(get_workspace)) -> dict:
    """获取本地缓存的番茄市场数据。"""
    try:
        workspace_path = str(get_storage_root() / workspace)
        data = load_trends(workspace_path)
        if data is None:
            return {"cached": False, "data": None}
        return {"cached": True, "data": data}
    except Exception as exc:
        logger.exception("获取市场数据失败")
        return {"cached": False, "data": None}


@router.post("/market-trends/refresh")
async def refresh_market_trends(workspace: str = Depends(get_workspace)) -> dict:
    """从番茄 API 拉取最新市场数据并缓存到本地。"""
    try:
        data = fetch_fanqie_trends()
    except Exception as exc:
        logger.exception("拉取番茄数据失败")
        raise HTTPException(status_code=502, detail=f"拉取失败: {exc}") from exc

    try:
        workspace_path = str(get_storage_root() / workspace)
        os.makedirs(workspace_path, exist_ok=True)
        save_trends(data, workspace_path)
    except Exception as exc:
        logger.exception("保存市场数据失败")
        raise HTTPException(status_code=500, detail=f"保存失败: {exc}") from exc

    return {"ok": True, "data": data}


class MarketTrendIdeaRequest(BaseModel):
    """番茄风向标创意生成请求体。"""
    template_id: str = Field(..., description="选中的风格模板ID")
    keywords: list[str] = Field(default_factory=list, description="选中的题材关键词")


@router.post("/market-trends/generate-idea")
async def generate_market_trend_idea(
    req: MarketTrendIdeaRequest,
    workspace: str = Depends(get_workspace),
) -> dict:
    """根据番茄热门趋势生成小说创意。"""
    workspace_path = str(get_storage_root() / workspace)
    data = load_trends(workspace_path)
    if not data:
        raise HTTPException(status_code=400, detail="请先抓取市场数据")

    prompt = build_idea_generation_prompt(req.template_id, req.keywords, data)

    try:
        from engine.llm_client import LLMClient
        llm = LLMClient()
        response_text, _ = await llm.generate(
            prompt=prompt,
            system_prompt="你是一位顶级网文策划编辑，擅长洞察市场趋势并设计爆款小说创意。请严格输出JSON。重要：世界观描述中严禁使用任何人名，只能用主角/反派/女主等通用称呼。",
        )
        # 清洗可能的 markdown 代码块标记
        cleaned = response_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        idea = json.loads(cleaned)
        # 后处理：去掉世界观中可能漏掉的人名
        if "world_description" in idea:
            import re
            wd = idea["world_description"]
            # 替换"主角XXX" → "主角"（XXX是2-4个中文字符的人名）
            wd = re.sub(r'(?<!\w)主角[一-鿿]{1,4}(?=[原是本为却在却从])', '主角', wd)
            # 替换"名叫XXX" → 删除
            wd = re.sub(r'名叫[一-鿿]{1,4}', '', wd)
            idea["world_description"] = wd
        return {"ok": True, "idea": idea}
    except Exception as exc:
        logger.exception("创意生成失败")
        raise HTTPException(status_code=500, detail=f"生成失败: {exc}") from exc
