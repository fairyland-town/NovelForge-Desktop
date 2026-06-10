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

# ── 后台任务锁 — 防止并发提取导致伏笔数据丢失 ──
_extraction_lock = asyncio.Lock()
_extracting_chapters: set[int] = set()  # 正在提取的章节号，用于去重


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
    book_description: str = Field(default="", description="本书简介（封面文案）")
    volumes: list[dict] = Field(default_factory=list, description="卷结构列表")
    arcs: list[dict] = Field(default_factory=list, description="故事弧线列表")
    arc_summaries: list[dict] = Field(default_factory=list, description="弧线级摘要列表")
    current_arc_index: int = Field(default=0, ge=0, description="当前活跃弧线索引")
    foreshadowing: list[dict] = Field(default_factory=list, description="伏笔列表")
    is_completed: bool = Field(default=False, description="是否已完成")
    is_completing: bool = Field(default=False, description="是否进入完结收尾阶段")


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


@router.post("/chapter/{chapter_number}/export-txt")
async def export_chapter_txt(
    chapter_number: int, body: dict, ctx: tuple = Depends(get_novel_context)
) -> dict:
    """手动导出章节为 txt 文件（用户明确请求时调用）。"""
    workspace, novel_title = ctx
    try:
        draft_manager.export_chapter_to_txt(chapter_number, body, workspace, novel_title)
        return {"ok": True}
    except Exception as exc:
        logger.exception("章节 TXT 导出失败: 第%d章", chapter_number)
        raise HTTPException(status_code=500, detail=f"章节 TXT 导出失败: {exc}") from exc


@router.get("/chapter/{chapter_number}/metadata")
async def get_chapter_metadata(
    chapter_number: int, ctx: tuple = Depends(get_novel_context)
) -> dict:
    """获取章节元数据缓存（由后台 extract_chapter_metadata 生成）。

    前端保存章节后轮询此接口，获取时间线/衔接摘要/伏笔/角色状态，
    替代原来单独调用 generateTimelineUpdate 的 LLM 请求。
    """
    import json
    from data.local_json_driver import _novel_dir

    workspace, novel_title = ctx
    cache_file = _novel_dir(workspace, novel_title) / f"metadata_cache_{chapter_number}.json"
    if not cache_file.exists():
        raise HTTPException(status_code=202, detail="元数据正在生成中，请稍后重试")
    try:
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"读取元数据缓存失败: {exc}") from exc


def _trigger_post_save_hooks(workspace: str, novel_title: str, chapter_number: int, chapter_data: dict) -> None:
    """触发章节保存后的后台异步任务。"""
    content = chapter_data.get("content", "")
    if not content or len(content) < 100:
        logger.info("第%d章内容仅%d字，跳过元数据提取（需100字以上）", chapter_number, len(content))
        return

    # 去重：同一章正在提取中，跳过重复触发
    if chapter_number in _extracting_chapters:
        logger.info("第%d章正在提取中，跳过重复触发", chapter_number)
        return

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
    """后台任务：合并调用 extract_chapter_metadata 一次性提取全部元数据。"""
    try:
        # 等锁最多 120 秒，超时则放弃（防止全局死锁）
        await asyncio.wait_for(_extraction_lock.acquire(), timeout=120)
    except asyncio.TimeoutError:
        logger.warning("元数据提取锁等待超时，跳过第%d章提取", chapter_number)
        return
    try:
        await _do_extraction(workspace, novel_title, chapter_number, content, chapter_data)
    finally:
        _extraction_lock.release()


async def _do_extraction(
    workspace: str, novel_title: str, chapter_number: int, content: str, chapter_data: dict,
) -> None:
    """实际提取逻辑（在锁保护下执行）。"""
    _extracting_chapters.add(chapter_number)
    logger.info("开始提取第%d章元数据...", chapter_number)
    try:
        from services.generation_service import GenerationService
        from data.character_registry import get_character_registry
        from services.foreshadowing_service import get_foreshadowing_service

        service = GenerationService()

        # 获取已知角色名
        char_registry = get_character_registry(workspace, novel_title)
        known_names = list(char_registry.get_all().keys())

        # 获取已有伏笔描述
        fs_service = get_foreshadowing_service(workspace, novel_title)
        open_items = fs_service.get_open()
        existing_fs = [item.get("content", "") for item in open_items]

        # 从磁盘加载 plot_outline（用于伏笔回收目标推荐）
        plot_outline = None
        try:
            from data import draft_manager
            from shared.schemas import PlotOutline
            draft_data = draft_manager.load(workspace=workspace, novel_title=novel_title)
            if draft_data:
                plot_dict = draft_data.get("plot")
                if plot_dict:
                    plot_outline = PlotOutline(**plot_dict)
        except Exception as exc:
            logger.debug("加载 plot_outline 失败（跳过伏笔回收推荐）: %s", exc)

        # 合并调用：一次 LLM 提取全部元数据（world/characters 不传，由前端单独调用时提供）
        logger.debug("第%d章元数据提取: 正文长度=%d字, 已知角色=%d, 已有伏笔=%d",
                      chapter_number, len(content), len(known_names), len(existing_fs))
        metadata = await service.extract_chapter_metadata(
            chapter_content=content,
            chapter_number=chapter_number,
            character_names=known_names,
            existing_foreshadowing=existing_fs,
            plot=plot_outline,
        )
        _meta_keys = list(metadata.keys()) if isinstance(metadata, dict) else type(metadata).__name__
        logger.info("第%d章 LLM 返回 keys: %s", chapter_number, _meta_keys)
        if isinstance(metadata, dict):
            for _k, _v in metadata.items():
                if isinstance(_v, str):
                    logger.info("  %s (str, %d字): %s...", _k, len(_v), _v[:80])
                elif isinstance(_v, list):
                    logger.info("  %s (list, %d项)", _k, len(_v))
                elif isinstance(_v, dict):
                    logger.info("  %s (dict, keys=%s)", _k, list(_v.keys())[:10])

        # 类型安全辅助函数（LLM 返回的字段可能是字符串而非列表）
        def _ensure_list(v):
            if isinstance(v, list):
                return v
            if isinstance(v, str):
                return [s.strip() for s in v.split("；") if s.strip()] if "；" in v else ([v] if v else [])
            return []

        def _ensure_dict(v):
            if isinstance(v, dict):
                return v
            if isinstance(v, list):
                # LLM 有时返回 ["关系1", "关系2"] 而非 {"角色": "关系"}
                return {item: "" for item in v if isinstance(item, str)} if v else {}
            return {}

        # 更新角色注册表
        character_changes = metadata.get("character_changes", [])
        if character_changes:
            from services.state_extraction_service import CharacterStateChange
            changes = [
                CharacterStateChange(
                    name=c.get("name", ""),
                    current_level=c.get("current_level", ""),
                    status=c.get("status", ""),
                    location=c.get("location", ""),
                    key_items=_ensure_list(c.get("key_items", [])),
                    relationships=_ensure_dict(c.get("relationships", {})),
                    significant_events=_ensure_list(c.get("significant_events", [])),
                )
                for c in character_changes if c.get("name")
            ]
            if changes:
                char_registry.apply_extraction(changes, chapter_number)
                logger.info("角色状态更新: 第%d章, %d 个角色", chapter_number, len(changes))

        # 更新伏笔
        foreshadowing_updates = metadata.get("foreshadowing_updates", [])
        if foreshadowing_updates:
            from services.state_extraction_service import ForeshadowingUpdate
            updates = [
                ForeshadowingUpdate(
                    description=f.get("description", ""),
                    status=f.get("status", "planted"),
                    scale=f.get("scale", "medium"),
                    priority=f.get("priority", "medium"),
                    related_characters=_ensure_list(f.get("related_characters", [])),
                    target_volume=f.get("target_volume"),
                    target_arc=f.get("target_arc"),
                    target_milestone=f.get("target_milestone"),
                    target_chapter_hint=f.get("target_chapter_hint"),
                    recommend_reason=f.get("recommend_reason"),
                )
                for f in foreshadowing_updates if f.get("description")
            ]
            if updates:
                changes = _apply_foreshadowing_extraction(fs_service, updates, chapter_number)
                logger.info("伏笔更新: 第%d章, %d 条变更", chapter_number, changes)

        # 标准化元数据结构后保存（防止 LLM 返回格式不一致）
        normalized = _normalize_metadata(metadata)

        # 强制兜底：如果 normalization 后 summary 仍为空，直接从原始数据深度搜索填入
        if not normalized.get("summary"):
            _found = _deep_find_summary(metadata)
            if _found:
                normalized["summary"] = _found
                logger.info("第%d章 summary 通过深度搜索恢复（%d字）", chapter_number, len(_found))
        if not normalized.get("structured_prev_summary"):
            _found = _deep_find_summary(metadata)
            if _found:
                normalized["structured_prev_summary"] = _found

        # 最终校验：深度搜索也没找到 → 跳过缓存
        if not normalized.get("summary") and not normalized.get("structured_prev_summary"):
            logger.warning(
                "第%d章元数据提取结果为空，跳过缓存写入。原始数据 keys: %s",
                chapter_number, list(metadata.keys()) if isinstance(metadata, dict) else type(metadata).__name__,
            )
            return
        _save_metadata_cache(workspace, novel_title, chapter_number, normalized)
        logger.info("第%d章元数据提取完成", chapter_number)

    except Exception as exc:
        logger.warning("第%d章元数据提取失败: %s", chapter_number, exc)
    finally:
        _extracting_chapters.discard(chapter_number)


def _deep_find_summary(data) -> str:
    """从 LLM 原始返回中深度搜索 summary 内容（兼容任意 key 命名）。

    递归检查：
    1. 顶层已知 key（中英文）
    2. 嵌套 dict 中的已知 key
    3. 第一个非空的长字符串值（>50 字，可能是摘要）
    """
    if not isinstance(data, dict):
        return ""

    # 已知 summary key（中英文全覆盖）
    _summary_keys = {
        "summary", "摘要", "剧情摘要", "章节摘要",
        "structured_prev_summary", "衔接摘要", "前情提要",
    }

    # 1. 顶层直接查找
    for k in _summary_keys:
        v = data.get(k)
        if isinstance(v, str) and len(v) > 20:
            return v
        if isinstance(v, dict):
            # structured_prev_summary 可能是 dict
            joined = "\n".join(str(val) for val in v.values() if val)
            if len(joined) > 20:
                return joined

    # 2. 嵌套 dict 中查找
    for k, v in data.items():
        if isinstance(v, dict):
            for sk in _summary_keys:
                sv = v.get(sk)
                if isinstance(sv, str) and len(sv) > 20:
                    return sv

    # 3. 兜底：第一个长度 > 50 的字符串值（最可能是摘要）
    for k, v in data.items():
        if isinstance(v, str) and len(v) > 50:
            return v
    for k, v in data.items():
        if isinstance(v, dict):
            for sk, sv in v.items():
                if isinstance(sv, str) and len(sv) > 50:
                    return sv

    return ""


def _normalize_metadata(raw: dict) -> dict:
    """标准化 LLM 返回的元数据，确保前端收到一致的结构。

    处理以下不一致：
    - 顶层 key: 中文 key / time_line_memory / time_line / 扁平字段
    - 嵌套字段: 中文字段名 / 英文字段名
    - structured_prev_summary: 字符串 / 对象
    - character_changes 中的列表字段可能是字符串
    """
    # 0. 兼容中文 key（LLM 常见行为：用中文做 JSON key）
    _cn_key_map = {
        "时间线记忆": "time_line_memory",
        "衔接摘要": "structured_prev_summary",
        "伏笔更新": "foreshadowing_updates",
        "角色状态变化": "character_changes",
    }
    for cn, en in _cn_key_map.items():
        if cn in raw and en not in raw:
            raw[en] = raw[cn]

    # 0b. 兼容时间线嵌套字段的中文名
    _cn_tl_map = {
        "摘要": "summary", "剧情摘要": "summary",
        "状态变更": "state_changes", "不可逆变化": "state_changes",
        "场景位置": "scene_location", "场景地点": "scene_location",
        "情绪状态": "emotional_state", "情绪基调": "emotional_state",
        "悬念": "cliffhanger", "结尾悬念": "cliffhanger",
        "待办事项": "pending_actions", "未完成动作": "pending_actions",
        "张力等级": "tension_level",
    }
    for tl_src_key in ("time_line_memory", "time_line"):
        tl_obj = raw.get(tl_src_key)
        if isinstance(tl_obj, dict):
            for cn, en in _cn_tl_map.items():
                if cn in tl_obj and en not in tl_obj:
                    tl_obj[en] = tl_obj[cn]

    # 0c. 兼容 character_changes 数组元素的中文字段名
    _cn_char_map = {
        "角色名": "name", "名称": "name",
        "实力等级": "current_level", "等级": "current_level",
        "状态": "status",
        "位置": "location", "所在位置": "location",
        "关键物品": "key_items", "持有物品": "key_items",
        "关系": "relationships", "人物关系": "relationships",
        "重大事件": "significant_events", "事件": "significant_events",
    }
    char_changes_raw = raw.get("character_changes", [])
    if isinstance(char_changes_raw, list):
        for c in char_changes_raw:
            if isinstance(c, dict):
                for cn, en in _cn_char_map.items():
                    if cn in c and en not in c:
                        c[en] = c[cn]

    # 0d. 兼容 foreshadowing_updates 数组元素的中文字段名
    _cn_fs_map = {
        "描述": "description", "伏笔描述": "description",
        "状态": "status",
        "规模": "scale",
        "优先级": "priority",
        "相关角色": "related_characters",
        "伏笔文本": "planted_text",
    }
    fs_updates_raw = raw.get("foreshadowing_updates", [])
    if isinstance(fs_updates_raw, list):
        for f in fs_updates_raw:
            if isinstance(f, dict):
                for cn, en in _cn_fs_map.items():
                    if cn in f and en not in f:
                        f[en] = f[cn]

    # 1. 提取时间线字段（兼容多种 key 名）
    tl_keys = ["summary", "state_changes", "scene_location", "emotional_state",
                "cliffhanger", "pending_actions", "tension_level"]
    tl_source = raw.get("time_line_memory") or raw.get("time_line") or raw
    if not isinstance(tl_source, dict):
        tl_source = {}

    timeline = {}
    for k in tl_keys:
        timeline[k] = tl_source.get(k, raw.get(k, "" if k != "tension_level" else 3))

    # 1b. 兜底：如果 summary 仍为空，从原始数据中深度搜索
    if not timeline.get("summary"):
        timeline["summary"] = _deep_find_summary(raw)

    # 2. 标准化 structured_prev_summary 为字符串
    prev_sum = raw.get("structured_prev_summary", "")
    if isinstance(prev_sum, dict):
        prev_sum = "\n".join(f"{k}：{v}" for k, v in prev_sum.items() if v)
    elif not isinstance(prev_sum, str):
        prev_sum = str(prev_sum) if prev_sum else timeline.get("summary", "")

    # 3. 标准化 character_changes 中的列表字段
    char_changes = raw.get("character_changes", [])
    if isinstance(char_changes, list):
        for c in char_changes:
            if isinstance(c, dict):
                for field in ("key_items", "significant_events"):
                    v = c.get(field, [])
                    if isinstance(v, str):
                        c[field] = [s.strip() for s in v.split("；") if s.strip()] if "；" in v else ([v] if v else [])
                r = c.get("relationships", {})
                if isinstance(r, str):
                    c["relationships"] = {} if r in ("无", "无变化", "") else {r: ""}

    # 4. 标准化 foreshadowing_updates 中的 related_characters
    fs_updates = raw.get("foreshadowing_updates", [])
    if isinstance(fs_updates, list):
        for f in fs_updates:
            if isinstance(f, dict):
                rc = f.get("related_characters", [])
                if isinstance(rc, str):
                    f["related_characters"] = [rc] if rc else []

    return {
        **timeline,
        "structured_prev_summary": prev_sum,
        "foreshadowing_updates": fs_updates,
        "character_changes": char_changes,
    }


def _save_metadata_cache(workspace: str, novel_title: str, chapter_number: int, metadata: dict) -> None:
    """将提取的元数据保存到文件，供前端读取。"""
    import json
    from data.local_json_driver import _novel_dir
    cache_dir = _novel_dir(workspace, novel_title)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"metadata_cache_{chapter_number}.json"
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2, default=str)
    except Exception as exc:
        logger.warning("元数据缓存保存失败: %s", exc)


def _apply_foreshadowing_extraction(
    fs_service, extraction: list, chapter_number: int,
) -> int:
    """应用伏笔提取结果到统一伏笔服务，返回变更数。"""

    def _to_list(v):
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            return [v] if v else []
        return []

    def _target_fields(update) -> dict:
        """提取伏笔回收目标字段（如有）。"""
        fields = {}
        for attr in ("target_volume", "target_arc", "target_milestone",
                      "target_chapter_hint", "recommend_reason"):
            val = getattr(update, attr, None)
            if val is not None:
                fields[attr] = val
        return fields

    count = 0
    for update in extraction:
        content = update.description.strip()
        if not content:
            continue

        # 尝试匹配已有伏笔
        matched = fs_service._find_matching_item(content)

        if update.status in ("partially_resolved", "resolved"):
            if matched:
                new_status = update.status
                existing_chars = _to_list(matched.get("related_characters", []))
                new_chars = _to_list(update.related_characters)
                fs_service.update(matched["id"], {
                    "status": new_status,
                    "related_characters": list(set(existing_chars + new_chars)),
                    **({"resolved_chapter": chapter_number} if new_status == "resolved" else {}),
                })
                count += 1
            else:
                # 没找到匹配，当作新伏笔记录
                fs_service.add({
                    "content": content,
                    "planted_chapter": chapter_number,
                    "scale": update.scale,
                    "priority": update.priority,
                    "related_characters": update.related_characters,
                    "source": "ai_detected",
                    "status": "open",
                    **_target_fields(update),
                })
                count += 1
        elif update.status == "planted":
            if not matched:
                fs_service.add({
                    "content": content,
                    "planted_chapter": chapter_number,
                    "scale": update.scale,
                    "priority": update.priority,
                    "related_characters": update.related_characters,
                    "source": "ai_detected",
                    "status": "open",
                    **_target_fields(update),
                })
                count += 1
            else:
                # 已存在，更新关联角色
                existing_chars2 = _to_list(matched.get("related_characters", []))
                new_chars2 = _to_list(update.related_characters)
                fs_service.update(matched["id"], {
                    "related_characters": list(set(existing_chars2 + new_chars2)),
                })
                count += 1
        else:
            logger.warning("未知的伏笔状态: %s, 跳过处理", update.status)

    return count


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
    """删除单章正文，并清理关联的伏笔数据。"""
    workspace, novel_title = ctx
    try:
        draft_manager.delete_chapter(chapter_number, workspace, novel_title)

        # 清理关联的伏笔数据
        try:
            from services.foreshadowing_service import get_foreshadowing_service
            fs_service = get_foreshadowing_service(workspace, novel_title)
            deleted_count = fs_service.delete_by_chapter(chapter_number)
            if deleted_count > 0:
                logger.info("删除章节 %d 时清理了 %d 条伏笔", chapter_number, deleted_count)
        except Exception as fs_exc:
            logger.warning("清理伏笔失败（不影响主流程）: %s", fs_exc)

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
    """获取伏笔注册表（兼容旧接口，实际读取统一伏笔数据）。"""
    workspace, novel_title = ctx
    try:
        from services.foreshadowing_service import get_foreshadowing_service
        fs_service = get_foreshadowing_service(workspace, novel_title)
        open_items = fs_service.get_open()
        resolved_items = fs_service.get_resolved()
        return {
            "planted": open_items,
            "resolved": resolved_items,
            "planted_count": len(open_items),
            "resolved_count": len(resolved_items),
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
        from services.foreshadowing_service import get_foreshadowing_service
        from services.state_extraction_service import StateExtractionService

        chapters = draft_manager.list_chapters(workspace, novel_title)
        if not chapters:
            return {"ok": True, "processed": 0, "message": "没有已保存的章节"}

        char_registry = get_character_registry(workspace, novel_title)
        fs_service = get_foreshadowing_service(workspace, novel_title)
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
            open_items = fs_service.get_open()
            existing_fs = [item.get("content", "") for item in open_items]

            result = await extractor.extract(
                chapter_content=ch_data["content"],
                chapter_number=ch_num,
                character_names=known_names,
                existing_foreshadowing=existing_fs,
            )

            if result.character_changes:
                char_registry.apply_extraction(result.character_changes, ch_num)
            if result.foreshadowing_updates:
                _apply_foreshadowing_extraction(
                    fs_service, result.foreshadowing_updates, ch_num,
                )
            processed += 1

        return {
            "ok": True,
            "processed": processed,
            "characters": len(char_registry.get_all()),
            "foreshadowing_open": len(fs_service.get_open()),
        }
    except Exception as exc:
        logger.exception("重建注册表失败")
        raise HTTPException(status_code=500, detail=f"重建注册表失败: {exc}") from exc
