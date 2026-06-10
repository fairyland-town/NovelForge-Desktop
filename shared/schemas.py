from __future__ import annotations
"""共享数据模型定义。

所有核心业务实体（WorldSetting, Character 等）在此集中定义，
供 frontend、backend、engine 各层引用，严禁重复定义。
"""

from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class WorldSetting(BaseModel):
    """世界观设定。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(..., min_length=1, max_length=100, description="世界名称")
    novel_title: str = Field(default="", max_length=200, description="AI 智能生成的网文书名")
    power_system: list[str] = Field(default_factory=list, description="力量体系")
    core_rules: str = Field(default="", description="核心规则")
    historical_background: str = Field(default="", description="历史背景")
    geography: list[str] = Field(default_factory=list, description="地理环境")
    technological_level: Optional[str] = Field(default=None, description="科技水平")
    cultural_features: list[str] = Field(default_factory=list, description="文化特征")
    world_tone: Optional[str] = Field(default=None, description="世界基调")
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, WorldSetting):
            return NotImplemented
        return self.id == other.id


class Character(BaseModel):
    """角色设定 — 标准人物卡模型。

    核心字段对照：
    - name: 姓名
    - gender: 性别
    - occupation: 职业/身份
    - personality: 性格
    - background_story: 背景故事
    - abilities: 核心能力/金手指
    """

    id: str = Field(default_factory=lambda: str(uuid4()))
    world_id: str = Field(..., description="所属世界观 ID")
    name: str = Field(..., min_length=1, max_length=50, description="姓名")
    age: Optional[int] = Field(default=None, ge=0, le=10000, description="年龄")
    gender: Optional[str] = Field(default=None, description="性别")
    personality: list[str] = Field(default_factory=list, description="性格")
    occupation: Optional[str] = Field(default=None, description="职业/身份")
    abilities: list[str] = Field(default_factory=list, description="核心能力/金手指")
    background_story: str = Field(default="", description="背景故事")
    appearance: Optional[str] = Field(default=None, description="外貌描述")
    motivation: Optional[str] = Field(default=None, description="核心动机")
    faction: Optional[str] = Field(default=None, description="所属势力")
    status: str = Field(default="存活", description="当前状态")
    first_appearance_chapter: Optional[int] = Field(
        default=None, ge=1,
        description="首次出场章节号（None 表示第 1 章即出场，设置后章节生成时在该章之前不注入此角色）"
    )
    first_appearance_reason: Optional[str] = Field(
        default=None, max_length=200,
        description="首次出场理由（AI 推断角色在该章节出场的原因）"
    )
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Character):
            return NotImplemented
        return self.id == other.id


class Act(BaseModel):
    """幕/卷 — 嵌套于 PlotOutline 中使用。"""

    title: str = Field(..., min_length=1, max_length=100, description="幕/卷标题")
    summary: str = Field(default="", description="本幕概要")
    order: int = Field(..., ge=1, description="排序序号")
    planned_chapters: Optional[int] = Field(default=None, ge=1, description="预计章节数")


class ArcPhase(BaseModel):
    """弧线内阶段里程碑 — 把弧线拆成若干叙事阶段，引导节奏但不强制锁死。"""

    phase_order: int = Field(..., ge=1, description="阶段序号")
    title: str = Field(..., min_length=1, max_length=100, description="阶段标题（如：铺垫引入）")
    start_offset: int = Field(..., ge=0, description="阶段起始偏移（相对弧线起始，从0开始）")
    end_offset: int = Field(..., ge=1, description="阶段结束偏移（相对弧线起始）")
    narrative_task: str = Field(default="", max_length=500, description="本阶段的叙事任务（该做什么）")
    forbidden_rush: str = Field(default="", max_length=500, description="节奏建议：不宜提前推进的内容（可选，非强制约束）")
    emotional_target: str = Field(default="", max_length=300, description="本阶段情绪目标（如：读者感到危机感、压抑到释放、期待感拉满）")


class StoryArc(BaseModel):
    """故事弧线 — 卷内的具体剧情线。长度由剧情复杂度决定，不做硬性限制。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(..., min_length=1, max_length=100, description="弧线标题")
    summary: str = Field(default="", max_length=2000, description="弧线概要（200-500字）")
    order: int = Field(..., ge=1, description="弧线序号（全局）")
    volume_order: int = Field(default=1, ge=1, description="所属卷序号")
    planned_chapters: int = Field(default=50, ge=3, le=300, description="预计章节数（短弧3~25，中弧25~60，长弧60~300）")
    start_chapter: int = Field(default=1, ge=1, description="起始章节号")
    end_chapter: Optional[int] = Field(default=None, description="结束章节号（完成后填充）")
    status: str = Field(default="planned", description="状态: planned/active/completed")
    core_conflict: str = Field(default="", max_length=1000, description="本弧线核心冲突")
    key_characters: list[str] = Field(default_factory=list, description="本弧线重点角色")
    resolution: str = Field(default="", max_length=1000, description="弧线收束条件/预期结局")
    phases: list[ArcPhase] = Field(default_factory=list, description="弧线内阶段里程碑（可选，0~5个阶段，短弧可省略）")
    emotional_arc: str = Field(default="", max_length=500, description="整体情绪走向（如：压抑→爆发→释放→新危机）")


class Volume(BaseModel):
    """卷 — 小说的顶层结构单元，由世界观/境界/地图等叙事节点划分。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(..., min_length=1, max_length=100, description="卷标题")
    summary: str = Field(default="", max_length=2000, description="卷概要（200-500字）")
    order: int = Field(..., ge=1, description="卷序号")
    estimated_chapters: int = Field(default=200, ge=10, description="预计章节数")
    division_criteria: str = Field(default="", max_length=500, description="划分理由（世界观转换/境界突破/地图切换等）")
    arcs: list[StoryArc] = Field(default_factory=list, description="本卷内的弧线列表")
    quick_arcs: list["QuickArc"] = Field(default_factory=list, description="本卷内的短弧列表（支线/副本/过渡）")
    emotional_arc: str = Field(default="", max_length=500, description="本卷整体情绪走向")
    status: str = Field(default="planned", description="状态: planned/active/completed")


class ArcSummary(BaseModel):
    """弧线级摘要 — 50-100 章的压缩记忆。"""

    arc_id: str = Field(..., description="关联弧线 ID")
    arc_title: str = Field(default="", description="弧线标题")
    start_chapter: int = Field(..., description="起始章节号")
    end_chapter: int = Field(..., description="结束章节号")
    summary: str = Field(default="", max_length=3000, description="弧线级摘要（500-1000字）")
    key_events: list[str] = Field(default_factory=list, description="关键事件列表")
    character_arcs: list[str] = Field(default_factory=list, description="角色弧线变化")
    foreshadowing_planted: list[str] = Field(default_factory=list, description="本弧埋下的伏笔（给后续弧的）")
    foreshadowing_resolved: list[str] = Field(default_factory=list, description="本弧回收的伏笔（从前面弧来的）")


class QuickArc(BaseModel):
    """轻量级剧情弧 — 适用于支线、副本、过渡性剧情（3~15 章）。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    title: str = Field(..., min_length=1, max_length=100, description="短弧标题")
    summary: str = Field(default="", max_length=1000, description="短弧概要")
    hook: str = Field(default="", max_length=500, description="开篇钩子（吸引读者的切入点）")
    resolution: str = Field(default="", max_length=500, description="收束条件/预期结局")
    emotional_arc: str = Field(default="", max_length=300, description="情绪走向（如：紧张→释放→收获）")
    estimated_chapters: int = Field(default=5, ge=3, le=15, description="预估章节数")
    key_characters: list[str] = Field(default_factory=list, description="关键角色")
    status: str = Field(default="planned", description="状态: planned/active/completed")


class PlotOutline(BaseModel):
    """剧情大纲。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    world_id: str = Field(..., description="关联世界观 ID")
    main_characters: list[str] = Field(default_factory=list, description="主要角色 ID 列表")
    core_conflict: str = Field(default="", description="核心冲突")
    volumes: list[Volume] = Field(default_factory=list, description="卷列表（顶层结构）")
    acts: list[Act] = Field(default_factory=list, description="分幕列表（向后兼容，弧线模式下为空）")
    arcs: list[StoryArc] = Field(default_factory=list, description="弧线列表（扁平化，供 pacing 使用）")
    quick_arcs: list[QuickArc] = Field(default_factory=list, description="短弧列表（扁平化，支线/副本/过渡）")
    current_arc_index: int = Field(default=0, ge=0, description="当前活跃弧线索引")
    theme: Optional[str] = Field(default=None, description="主题主旨")
    narrative_perspective: Optional[str] = Field(default=None, description="叙事视角")
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PlotOutline):
            return NotImplemented
        return self.id == other.id


class ChapterOutlineItem(BaseModel):
    """章节细分小节 — 章内细纲的单个情节片段。"""

    order: int = Field(..., ge=1, description="小节序号")
    title: str = Field(
        ..., min_length=1, max_length=200, description="小节标题（如：主角前往黑市）"
    )
    description: str = Field(default="", max_length=500, description="小节详细描述/预期展开")
    tension_level: int = Field(
        default=3, ge=1, le=5,
        description="小节张力等级：1=日常/氛围，2=铺垫/闲聊，3=推进/转折，4=冲突/对峙，5=高潮/生死",
    )
    event_type: str = Field(
        default="SIDE_EVENT",
        description="事件类型：MAIN_EVENT（推进剧情）/ SIDE_EVENT（辅助内容）/ DETAIL（细节描写）",
    )
    goal: str = Field(default="", max_length=300, description="本节最终达成什么目标")
    conflict: str = Field(default="", max_length=300, description="本节核心阻碍/冲突")


class ChapterOutline(BaseModel):
    """章内细纲 — 由 AI 生成的细分情节小节，用户可干预编辑后用于扩写。"""

    chapter_number: int = Field(..., ge=1, description="章节序号")
    title: str = Field(..., min_length=1, max_length=200, description="章节标题")
    items: list[ChapterOutlineItem] = Field(
        ..., min_length=1, max_length=8, description="情节小节列表（1~4 个，按张力等级动态调整）"
    )
    chapter_tension: int = Field(
        default=3, ge=1, le=5,
        description="本章整体张力等级：1=日常/氛围，2=铺垫/闲聊，3=推进/转折，4=冲突/对峙，5=高潮/生死",
    )


class ChapterMeta(BaseModel):
    """章节元数据 — 不含正文 content，用于章节列表索引和 localStorage 轻量存储。

    百万字长篇场景下，content 可达数 MB，必须按章存储在后端；
    前端 localStorage 只保存 ChapterMeta 列表（几十 KB）。
    """

    id: str = Field(default_factory=lambda: str(uuid4()))
    plot_id: str = Field(default="", description="关联大纲 ID")
    act_order: Optional[int] = Field(default=None, ge=1, description="所属幕序号（向后兼容）")
    arc_id: Optional[str] = Field(default=None, description="所属弧线 ID")
    volume_order: Optional[int] = Field(default=None, ge=1, description="所属卷序号")
    chapter_number: int = Field(..., ge=1, description="章节序号")
    title: str = Field(..., min_length=1, max_length=200, description="章节名")
    word_count: int = Field(default=0, ge=0, description="字数统计")
    summary: Optional[str] = Field(default=None, description="章节摘要")
    status: str = Field(
        default="drafting", description="状态：drafting / outline_ready / completed"
    )
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_chapter(self, content: str = "") -> "Chapter":
        """从 ChapterMeta 构建完整 Chapter 对象（注入 content）。"""
        return Chapter(
            id=self.id,
            plot_id=self.plot_id,
            act_order=self.act_order,
            arc_id=self.arc_id,
            volume_order=self.volume_order,
            chapter_number=self.chapter_number,
            title=self.title,
            content=content,
            word_count=self.word_count,
            summary=self.summary,
            status=self.status,
            version=self.version,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ChapterMeta):
            return NotImplemented
        return self.id == other.id


class Chapter(BaseModel):
    """章节内容（含正文）。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    plot_id: str = Field(default="", description="关联大纲 ID")
    act_order: Optional[int] = Field(default=None, ge=1, description="所属幕序号（向后兼容）")
    arc_id: Optional[str] = Field(default=None, description="所属弧线 ID")
    volume_order: Optional[int] = Field(default=None, ge=1, description="所属卷序号")
    chapter_number: int = Field(..., ge=1, description="章节序号")
    title: str = Field(..., min_length=1, max_length=200, description="章节名")
    content: str = Field(default="", description="正文")
    word_count: int = Field(default=0, ge=0, description="字数统计")
    summary: Optional[str] = Field(default=None, description="章节摘要")
    state_changes: Optional[str] = Field(default=None, description="关键状态变更（批量生成用）")
    review: Optional[ReviewResult] = Field(default=None, description="章节审核结果")
    status: str = Field(
        default="drafting", description="状态：drafting / outline_ready / completed"
    )
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_meta(self) -> "ChapterMeta":
        """提取不含正文的 ChapterMeta。"""
        return ChapterMeta(
            id=self.id,
            plot_id=self.plot_id,
            act_order=self.act_order,
            arc_id=self.arc_id,
            volume_order=self.volume_order,
            chapter_number=self.chapter_number,
            title=self.title,
            word_count=self.word_count,
            summary=self.summary,
            status=self.status,
            version=self.version,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Chapter):
            return NotImplemented
        return self.id == other.id


# ------------------------------------------------------------------
# 章节生成配置
# ------------------------------------------------------------------


class GenerationConfig(BaseModel):
    """章节生成的全局配置参数。"""

    target_total_chapters: Optional[int] = Field(
        default=None, ge=1, description="预期完结章数（为空则表示未设定）"
    )
    words_per_chapter: int = Field(default=3000, ge=500, le=50000, description="单章目标字数")
    batch_size: int = Field(default=5, ge=1, le=10, description="批量生成章节数")

    # ── 导演模式参数 ─────────────────────────────────────────
    male_lead_name: Optional[str] = Field(
        default=None, max_length=50, description="【导演模式】男主自定义名字"
    )
    female_lead_name: Optional[str] = Field(
        default=None, max_length=50, description="【导演模式】女主自定义名字"
    )
    temp_injection: Optional[str] = Field(
        default=None, max_length=1000, description="【导演模式】本章临时加戏指令"
    )


# ------------------------------------------------------------------
# 风格分析
# ------------------------------------------------------------------


class StyleAnalysis(BaseModel):
    """LLM 分析爆款文段后提取的风格特征。"""

    writing_style: str = Field(
        default="", description="文风特点（如短句密集、大量心理描写、口语化等）"
    )
    pacing: str = Field(default="", description="节奏特点（如快节奏冲突推进、慢热细腻铺垫）")
    characteristics: str = Field(
        default="", description="行文特点（如大量环境描写烘托气氛、对话推进剧情等）"
    )


class TimelineEntry(BaseModel):
    """时间线条目 — 记录每章的关键剧情摘要与状态变更，支撑长篇连载的长时记忆。"""

    chapter_number: int = Field(..., ge=1, description="章节序号")
    summary: str = Field(default="", description="本章剧情摘要（300-800字，涵盖所有出场角色、关键转折、结局状态）")
    state_changes: str = Field(
        default="",
        description="关键状态变更（如「陈凡获得燃血剑；黑山老祖陨落；苏瑶突破金丹期」）",
    )
    # ── 章节衔接增强字段（可选，提升章节连贯性） ──
    scene_location: str = Field(
        default="",
        description="本章结尾场景地点（如「天玄宗·后山密林」「王都·皇宫御书房」）",
    )
    emotional_state: str = Field(
        default="",
        description="本章结尾情绪基调（如「紧张压抑」「悲壮决绝」「轻松愉快」「悬念迭起」）",
    )
    cliffhanger: str = Field(
        default="",
        description="本章结尾悬念/钩子（如「神秘老者突然出现，手持与主角相同的玉佩」「大战一触即发」）",
    )
    pending_actions: str = Field(
        default="",
        description="本章结束时未完成的动作/待解决事项（如「主角正要打开密室门」「两人对峙尚未分出胜负」）",
    )
    tension_level: int = Field(
        default=3, ge=1, le=5,
        description="本章整体张力等级：1=日常/氛围，2=铺垫/闲聊，3=推进/转折，4=冲突/对峙，5=高潮/生死",
    )
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VolumeSummary(BaseModel):
    """卷级摘要 — 每 10-20 章合并一次，用于长篇小说的中期记忆。

    百万字长篇场景下，单章摘要累积到 100+ 条后无法全部注入 prompt。
    卷级摘要将 10-20 章的详细摘要压缩为 400-800 字的中期记忆。
    """

    volume_number: int = Field(..., ge=1, description="卷序号")
    start_chapter: int = Field(..., ge=1, description="起始章节号")
    end_chapter: int = Field(..., ge=1, description="结束章节号")
    title: str = Field(default="", description="卷标题")
    summary: str = Field(default="", description="卷级剧情摘要（400-800字，包含角色名和关键细节）")
    key_events: list[str] = Field(default_factory=list, description="关键事件列表")
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class NovelSummary(BaseModel):
    """全书级摘要 — 核心主线 200-400 字。

    随时可供 prompt 注入，帮助 LLM 理解全书主旨和走向。
    """

    title: str = Field(default="", description="书名")
    summary: str = Field(default="", description="全书核心主线摘要（200-400字，包含主角名和关键转折）")
    genre: str = Field(default="", description="类型")
    total_chapters: int = Field(default=0, description="当前总章数")
    version: int = Field(default=1, ge=1, description="版本号")
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ------------------------------------------------------------------
# 章节审核
# ------------------------------------------------------------------


class ReviewDimension(BaseModel):
    """审核维度评分 — 单个维度的得分和具体问题。"""

    name: str = Field(..., description="维度名称：arc_alignment/continuity/plot_holes/character_consistency/transition_natural")
    score: int = Field(default=0, ge=0, le=100, description="维度得分 0-100")
    issues: list[str] = Field(default_factory=list, description="该维度发现的具体问题列表")


class ReviewResult(BaseModel):
    """章节审核结果 — 五维度评分 + 综合判定。"""

    passed: bool = Field(default=True, description="是否通过审核（总分>=70 且无高权重维度<50）")
    total_score: int = Field(default=0, ge=0, le=100, description="加权总分")
    summary: str = Field(default="", description="一句话总评")
    dimensions: list[ReviewDimension] = Field(default_factory=list, description="五个维度的评分详情")
    chapter_number: int = Field(default=0, description="审核的章节号")
    checked_at: str = Field(default="", description="审核时间 ISO8601")


# ------------------------------------------------------------------
# 伏笔追踪系统
# ------------------------------------------------------------------


class Foreshadowing(BaseModel):
    """伏笔条目 — 记录埋设的伏笔及其预期回收点。"""

    id: str = Field(default_factory=lambda: str(uuid4()))
    content: str = Field(..., min_length=1, max_length=500, description="伏笔内容描述")
    planted_chapter: int = Field(..., ge=1, description="埋设章节号")
    planted_text: str = Field(default="", max_length=1000, description="原文片段（上下文）")
    status: Literal["open", "partially_resolved", "resolved", "abandoned"] = Field(
        default="open", description="状态：open=已埋下未提及，partially_resolved=部分推进/抛出线索，resolved=已回收，abandoned=已放弃"
    )
    scale: Literal["small", "medium", "large"] = Field(
        default="medium", description="伏笔规模：small=小伏笔（本卷内回收），medium=中伏笔（跨1-2卷），large=大伏笔（贯穿全书）"
    )
    # ── 回收目标（AI 推荐 + 用户可修改） ──
    target_volume: Optional[int] = Field(default=None, ge=1, description="目标回收卷序号")
    target_arc: Optional[str] = Field(default=None, description="目标回收弧线标题")
    target_milestone: Optional[int] = Field(default=None, ge=1, description="目标回收里程碑序号")
    target_chapter_hint: Optional[int] = Field(default=None, ge=1, description="具体章节建议（可选）")
    recommend_reason: str = Field(default="", max_length=500, description="AI 推荐理由")
    # ── 关联信息 ──
    related_characters: list[str] = Field(default_factory=list, description="关联角色名列表（AI自动提取+用户可修改）")
    # ── 实际回收信息 ──
    resolved_chapter: Optional[int] = Field(default=None, ge=1, description="实际回收章节号")
    # ── 元信息 ──
    priority: Literal["high", "medium", "low"] = Field(
        default="medium", description="优先级：high=核心伏笔，medium=普通伏笔，low=细节伏笔"
    )
    source: Literal["ai_detected", "manual"] = Field(
        default="ai_detected", description="来源：ai_detected=AI自动检测，manual=用户手动添加"
    )
    notes: str = Field(default="", max_length=1000, description="用户备注")
    version: int = Field(default=1, ge=1, description="版本号")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StyleProfile(BaseModel):
    """全局风格配置 — 用户选择的类型 + LLM 分析结果 + 组合的系统指令。"""

    genre: str = Field(
        default="通用", description="用户选择的类型（男频网文/女频言情/日系轻小说等）"
    )
    raw_text: str = Field(default="", description="用户粘贴的爆款参考文段原文")
    analysis: StyleAnalysis = Field(default_factory=StyleAnalysis, description="LLM 分析结果")
    style_prompt: str = Field(default="", description="组合后的系统指令，注入到后续所有生成 prompt")
    custom_style_input: str = Field(
        default="", description="自定义风格微调内容；当流派为『通用』时作为核心风格底座"
    )
    reference_text: str = Field(
        default="", description="供 AI 分析的参考文段（『通用』流派下优先级2的粘贴文本）"
    )
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ── 统一提取 Schema ──────────────────────────────────────────

class ForeshadowingExtraction(BaseModel):
    """伏笔提取结果 — 统一 schema。

    所有提取 Prompt 必须使用此字段定义，禁止使用 'content' 代替 'description'。
    """

    description: str = Field(default="", description="伏笔描述")
    status: str = Field(default="planted", description="状态：planted/partially_resolved/resolved")
    scale: str = Field(default="small", description="规模：small/medium/large")
    priority: str = Field(default="medium", description="优先级：high/medium/low")
    related_characters: list[str] = Field(default_factory=list, description="相关角色")
    planted_text: str = Field(default="", description="原文引用")
    target_volume: Optional[int] = Field(default=None, description="目标卷序号")
    target_arc: Optional[str] = Field(default=None, description="目标弧线标题")
    target_milestone: Optional[int] = Field(default=None, description="目标里程碑序号")
    target_chapter_hint: Optional[int] = Field(default=None, description="建议章节号")
    recommend_reason: Optional[str] = Field(default=None, description="推荐理由（50字以内）")


class CharacterExtraction(BaseModel):
    """角色状态提取结果 — 统一 schema。"""

    name: str = Field(default="", description="角色名")
    current_level: str = Field(default="", description="当前实力等级")
    status: str = Field(default="alive", description="状态：alive/injured/missing/dead")
    location: str = Field(default="", description="当前位置")
    key_items: list[str] = Field(default_factory=list, description="关键物品")
    relationships: dict[str, str] = Field(default_factory=dict, description="关系描述")
    significant_events: list[str] = Field(default_factory=list, description="重大事件")


class ConflictExtraction(BaseModel):
    """冲突提取结果 — 结构化数据。"""

    description: str = Field(default="", description="冲突描述（必须包含相关角色名）")
    related_characters: list[str] = Field(default_factory=list, description="涉及的角色名列表")
    related_locations: list[str] = Field(default_factory=list, description="涉及的地点列表")


class StoryChangesExtraction(BaseModel):
    """故事结构变化提取结果 — 统一 schema。"""

    new_conflicts: list[ConflictExtraction] = Field(default_factory=list, description="新出现的冲突")
    resolved_conflicts: list[dict] = Field(default_factory=list, description="已解决的冲突")
    new_dramatic_questions: list[dict] = Field(default_factory=list, description="新戏剧问题")
    new_future_targets: list[dict] = Field(default_factory=list, description="新未来目标")


class ChapterExtractionResult(BaseModel):
    """章节元数据提取结果 — 统一 schema。

    所有提取 Prompt（extract_chapter_metadata、StateExtractionService 等）
    必须输出此格式。字段名和长度要求统一，禁止各系统自行定义。

    摘要长度：200-400字（统一）
    伏笔字段：11个（统一）
    字段名：description（统一，禁止使用 content）
    """

    summary: str = Field(default="", description="200-400字剧情摘要")
    state_changes: str = Field(default="", description="本章不可逆变化，用；分隔")
    scene_location: str = Field(default="", description="结尾场景具体地点")
    emotional_state: str = Field(default="", description="结尾情绪基调")
    cliffhanger: str = Field(default="", description="结尾悬念/钩子")
    pending_actions: str = Field(default="", description="未完成动作/待解决事项")
    tension_level: int = Field(default=3, ge=1, le=5, description="张力等级1-5")
    structured_prev_summary: str = Field(default="", description="结构化衔接摘要")
    foreshadowing_updates: list[ForeshadowingExtraction] = Field(default_factory=list)
    character_changes: list[CharacterExtraction] = Field(default_factory=list)
    story_changes: Optional[StoryChangesExtraction] = Field(default=None)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ------------------------------------------------------------------
# 拆文分析报告
# ------------------------------------------------------------------


class HookTechnique(BaseModel):
    """单个钩子技法。"""
    name: str = Field(..., description="技法名称（如：悬念钩、反转钩、危机钩）")
    description: str = Field(default="", description="技法说明")
    example: str = Field(default="", description="原文示例")
    hook_type: str = Field(default="chapter_end", description="类型：chapter_end / chapter_start / paragraph")


class EmotionalPoint(BaseModel):
    """情绪曲线上的一个点。"""
    chapter: int = Field(..., description="章节号")
    emotion: str = Field(default="", description="情绪标签（如：紧张、轻松、感动、愤怒）")
    score: float = Field(default=0.0, ge=-10, le=10, description="情绪值 -10(极悲) ~ +10(极喜)")
    description: str = Field(default="", description="情绪描述")


class AnalysisReport(BaseModel):
    """拆文分析报告 — 分析参考文本的结构、风格、钩子技法。"""
    id: str = Field(default_factory=lambda: str(uuid4()))
    source_title: str = Field(default="", max_length=200, description="来源标题")
    source_text_length: int = Field(default=0, description="原文字符数")
    golden_chapters: list[dict] = Field(default_factory=list, description="黄金三章分析")
    hook_techniques: list[HookTechnique] = Field(default_factory=list, description="钩子技法列表")
    emotional_curve: list[EmotionalPoint] = Field(default_factory=list, description="情绪曲线")
    pacing_analysis: dict = Field(default_factory=dict, description="节奏分析 {fast_count, slow_count, avg_tension}")
    character_arcs: list[dict] = Field(default_factory=list, description="角色弧线")
    writing_style: dict = Field(default_factory=dict, description="文风特征 {sentence_len, dialog_ratio, description_density}")
    reusable_patterns: list[str] = Field(default_factory=list, description="可复用套路/桥段")
    genre_tags: list[str] = Field(default_factory=list, description="识别出的题材标签")
    summary: str = Field(default="", max_length=1000, description="拆文总评")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
