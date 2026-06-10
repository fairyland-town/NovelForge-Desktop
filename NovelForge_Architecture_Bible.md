# NovelForge Desktop — 架构圣经

> 本文档是 NovelForge 系统的全局架构说明。
> 目标读者：完全不了解本项目的人。
> 不涉及具体代码，只讲系统如何运转、为什么这样设计、数据如何流动。

---

## 一、系统是什么

NovelForge Desktop 是一个 **AI 驱动的长篇小说生成桌面应用**。

它的核心能力是：用户给出一个模糊的创意方向（甚至只是点一下骰子），系统就能一步步生成世界观、角色、大纲、章节，最终产出一部百万字级别的长篇小说。

**面向谁？** 网文作者、创意写手、或者任何想用 AI 辅助长篇创作的人。

**产出什么？** 完整的小说草稿——包含世界观设定、角色档案、多卷多弧的大纲结构、逐章正文内容、章节质量评审、伏笔追踪、时间线记忆。

**技术形态？** 桌面应用（Tauri 2.x 框架），前端是 React 18 + TypeScript，后端是 Python 3.11 + FastAPI，两者通过本地 HTTP 通信。

---

## 二、为什么这样设计

### 2.1 核心矛盾：百万字小说 vs LLM 上下文窗口

写一个 100 万字的小说，最大的技术难题不是"让 AI 写一章"，而是"让 AI 记住前面 500 章发生了什么"。

LLM 的上下文窗口是有限的（即使是 100 万 token 的 DeepSeek V4，也只能装下约 60 万字的内容）。而一部百万字小说可能有 500+ 章，远超任何 LLM 的上下文窗口。

**解决方案：分层记忆系统。**

系统维护了一个四层记忆结构，从高到低：

| 层级 | 内容 | 大小 | 优先级 |
|------|------|------|--------|
| 全书摘要 | 整部小说的核心梗概 | 200-400 字 | 最高，永远保留 |
| 当前弧摘要 | 当前故事弧的中期记忆 | 500-1000 字 | 高 |
| 卷摘要 | 最近 2 卷的压缩记忆 | 每卷 400-800 字 | 中 |
| 时间线条目 | 最近 10 章的精确记忆 | 每章 200-500 字 | 低，可省略 |

当 Token 预算紧张时，低优先级的记忆会被省略或截断，高优先级的记忆永远保留。这确保了即使在生成第 500 章时，AI 仍然知道主角是谁、核心冲突是什么、当前弧的进展如何。

### 2.2 核心矛盾：长篇连贯性 vs 每章独立生成

每章都是独立调用 LLM 生成的，但小说需要前后连贯——角色不能突然性格大变，伏笔不能埋了不收，剧情不能前后矛盾。

**解决方案：事件驱动的状态注册表系统。**

每当一章保存后，系统会自动触发一个事件管道：

```
章节保存 → 提取元数据（角色变化、伏笔更新、剧情状态） → 分发到各个注册表
```

六个注册表各自追踪不同维度的状态：

| 注册表 | 职责 |
|--------|------|
| 角色注册表 | 每个角色的当前等级、状态、位置、关键物品、重大事件 |
| 关系注册表 | 角色之间的关系图谱（友/敌/师徒/恋人等），带强度值 |
| 故事注册表 | 活跃冲突、已解决冲突、戏剧性问题、未来目标 |
| 世界注册表 | 世界级别的动态状态（全局标记、世界变量、世界事件） |
| 阵营注册表 | 势力/宗门的成员、盟友、敌人、影响力、资源 |
| 地点注册表 | 地点的类型、归属、人口、状态、事件 |

这些注册表只存储 **可观测的事实**（ADR-013），不存储推断。推断在每次生成时由 Prompt 实时计算。这避免了过时的推断污染注册表。

### 2.3 核心矛盾：风格多样性 vs 系统统一性

网文有多种风格——番茄爽文要"每 500 字一个爽点"，起点硬核玄幻要"延迟满足和群像刻画"，脑洞无限流要"规则卡 BUG 和系统崩溃"。

**解决方案：预设风格系统 + 可定制的风格注入。**

`style_system/presets.py` 定义了三大爆款预设（番茄爽文、起点硬核玄幻、脑洞无限流），每个预设包含约 15 条创作铁律。这些铁律会被注入到每一个生成 Prompt 中，确保 AI 的输出风格一致。

用户也可以选择标准类型（仙侠、都市重生、无限流等 7 种），或者粘贴参考文本让 AI 分析提取风格特征。

### 2.4 设计原则总结

| 原则 | 体现 |
|------|------|
| 分层记忆 | 四层记忆系统，Token 预算优先级管理 |
| 事件驱动 | 章节保存后自动触发状态提取和注册表更新 |
| 事实与推断分离 | 注册表只存事实，Prompt 实时推断 |
| 风格注入 | 预设铁律 + LLM 分析的风格特征，注入每个 Prompt |
| 渐进式生成 | 五步流水线（风格→世界观→角色→大纲→章节），每步可人工干预 |
| 双轨生成 | 路线 A（直接生成章节）和路线 B（先大纲后扩写） |
| 优雅降级 | 所有 LLM 操作失败时返回空/默认值，不阻塞系统 |

---

## 三、系统整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Tauri 2.x 桌面壳                         │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                  React 18 + TypeScript                    │  │
│  │                                                           │  │
│  │  ┌─────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  │  │
│  │  │  页面    │  │  步骤组件 │  │  UI 组件  │  │  Store   │  │  │
│  │  │ (7个)   │  │ (5步流水) │  │ (基础)   │  │(Zustand) │  │  │
│  │  └────┬────┘  └────┬─────┘  └──────────┘  └────┬─────┘  │  │
│  │       │            │                           │         │  │
│  │       └────────────┼───────────────────────────┘         │  │
│  │                    │                                     │  │
│  │              ┌─────▼─────┐                               │  │
│  │              │  API 客户端 │                               │  │
│  │              │(services/) │                               │  │
│  │              └─────┬─────┘                               │  │
│  └────────────────────┼─────────────────────────────────────┘  │
│                       │ HTTP (localhost:8099)                   │
│  ┌────────────────────┼─────────────────────────────────────┐  │
│  │               Python FastAPI 后端                         │  │
│  │                    │                                     │  │
│  │  ┌─────────────────▼──────────────────┐                  │  │
│  │  │         API 路由层 (8 个路由器)      │                  │  │
│  │  └─────────────────┬──────────────────┘                  │  │
│  │                    │                                     │  │
│  │  ┌─────────────────▼──────────────────┐                  │  │
│  │  │         服务层 (业务逻辑)            │                  │  │
│  │  │  ┌──────────┐ ┌──────────────────┐ │                  │  │
│  │  │  │生成服务   │ │伏笔服务(7个模块) │ │                  │  │
│  │  │  │评审服务   │ │上下文构建器      │ │                  │  │
│  │  │  │一致性验证 │ │智能上下文        │ │                  │  │
│  │  │  │分析服务   │ │容量控制          │ │                  │  │
│  │  │  └──────────┘ └──────────────────┘ │                  │  │
│  │  └─────────────────┬──────────────────┘                  │  │
│  │                    │                                     │  │
│  │  ┌─────────────────▼──────────────────┐                  │  │
│  │  │    数据层 + 状态层 + 事件层          │                  │  │
│  │  │  ┌────────┐ ┌────────┐ ┌────────┐  │                  │  │
│  │  │  │存储驱动 │ │注册表  │ │事件总线 │  │                  │  │
│  │  │  │(JSON)  │ │(6个)   │ │(同步)  │  │                  │  │
│  │  │  └────────┘ └────────┘ └────────┘  │                  │  │
│  │  └─────────────────────────────────────┘                  │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                    引擎层 (Engine)                         │  │
│  │  ┌──────────┐  ┌──────────────┐  ┌──────────────────┐    │  │
│  │  │LLM 客户端│  │Prompt 管理器 │  │Token 预算管理器   │    │  │
│  │  │(406行)   │  │(3139行)      │  │(122行)           │    │  │
│  │  └──────────┘  └──────────────┘  └──────────────────┘    │  │
│  │  ┌──────────────────┐                                    │  │
│  │  │语义搜索引擎       │                                    │  │
│  │  │(ChromaDB 可选)   │                                    │  │
│  │  └──────────────────┘                                    │  │
│  └───────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                    共享层 (Shared)                         │  │
│  │            schemas.py — Pydantic 数据模型                  │  │
│  │            (前端/后端/引擎 三方共享的契约)                   │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 四、数据如何流动

### 4.1 应用启动流程

```
用户双击图标
  → Tauri 框架启动
  → React 应用加载 (main.tsx)
  → 显示加载动画
  → 同步后端工作区列表 (/api/config/workspaces)
  → 合并到 localStorage 项目列表
  → 确保存在活跃项目
  → 挂载 <App /> 组件
  → 渲染 DesktopLayout (TitleBar + Sidebar + 当前页面)
```

### 4.2 五步创作流水线

整个创作过程分为五步，用户必须按顺序完成（可以回头查看，但不能跳步）：

```
Step 0: 风格选择
  │  用户选择类型（番茄/起点/脑洞/标准7种/自定义参考文本）
  │  产出: StyleProfile (类型 + 风格提示词 + LLM分析结果)
  │
  ▼
Step 1: 世界观生成
  │  用户输入世界观描述（可选） + 点击"生成"
  │  后端: PromptManager 构建 Prompt → LLMClient 调用 LLM → 返回 WorldSetting
  │  产出: WorldSetting (名称、力量体系、核心规则、历史背景、地理、科技水平、文化特色、基调)
  │
  ▼
Step 2: 角色生成
  │  用户点击"生成核心角色"（可选填男主/女主名字）
  │  后端: 批量生成 4-6 个核心角色，每个角色有完整的角色卡
  │  产出: Character[] (姓名、年龄、性别、性格、职业、能力、背景、外貌、动机、阵营)
  │  后续: 用户可逐个"重掷"单个角色，或追加"动态配角"
  │
  ▼
Step 3: 大纲生成
  │  用户点击"一键智能推演"
  │  后端: 生成卷级大纲 (Volume[]) + 可选的弧级大纲 (StoryArc[])
  │  产出: PlotOutline (核心冲突、主题、叙事视角 + 卷/弧结构)
  │  后续: 用户可为每卷生成弧结构、拆分大卷、生成书名/简介
  │
  ▼
Step 4: 章节生成
   用户选择生成模式：
   ├─ 单章模式: 生成大纲 → 编辑 → 扩写为正文 (SSE 流式)
   ├─ 批量模式: 批量生成大纲 → 批量扩写 (SSE 流式)
   └─ 快速模式: 跳过大纲，直接生成正文
   产出: Chapter (正文、字数、摘要、状态变化、评审结果)
   后续: 自动触发元数据提取 → 注册表更新 → 层级记忆更新 → 弧生命周期管理
```

### 4.3 章节生成的完整数据流

这是系统中最复杂的数据流，以"单章模式，从大纲扩写"为例：

```
用户点击"生成大纲"
  → 前端调用 POST /api/generate/chapter_outline
  → 后端 GenerationService.generate_chapter_outline()
  → PromptManager.build_chapter_outline_system_prompt() + build_chapter_user_prompt()
  → LLMClient.generate() → 返回 ChapterOutline (3-4 个场景段)
  → 前端显示大纲，用户可编辑
  → 用户确认后点击"扩写为正文"

用户点击"扩写为正文"
  → 前端调用 POST /api/generate/chapter_from_outline/stream (SSE)
  → 后端 GenerationService.generate_chapter_from_outline_stream()
  → 构建上下文:
  │   → PromptManager._build_hierarchical_memory_block() (四层记忆)
  │   → PromptManager._build_pacing_control_block() (节奏控制)
  │   → PromptManager._build_tension_rhythm_block() (张力节奏)
  │   → PromptManager._build_chapter_bridging_block() (衔接指令)
  │   → PromptManager._build_foreshadowing_reminder_block() (伏笔回收提醒)
  │   → ContextBuilder.build_chapter_context() (角色状态、关系、故事状态)
  │   → SemanticSearchEngine.search_relevant() (语义搜索相关历史片段)
  │   → TokenBudget 管理总 Token 预算
  → LLMClient.generate_stream() → SSE 流式返回正文
  → 前端实时显示打字机效果

用户保存章节
  → 前端调用 POST /api/archive/chapter/{n}
  → StorageDriver.save_chapter() (原子写入: .json.tmp → os.replace)
  → 事件总线发布 ChapterSaved 事件
  → StateExtractionHandler 触发:
  │   → GenerationService.extract_chapter_metadata() (单次 LLM 调用提取所有元数据)
  │   → 返回: 摘要、状态变化、场景元数据、伏笔更新、角色变化、故事结构变化
  │   → 发布 MetadataExtracted 事件
  → CharacterHandler 更新角色注册表
  → RelationshipHandler 更新关系注册表
  → ForeshadowHandler 更新伏笔系统
  → StoryHandler 更新故事注册表
  → 存储驱动自动导出 TXT 副本
  → 存储驱动更新章节索引缓存

前端收到保存成功
  → 更新 timeline (时间线条目)
  → 每 10 章自动生成卷摘要
  → 每 2+ 卷自动生成全书摘要
  → 每 5 章检查弧冲突是否已解决
  → 如果弧已解决: 自动标记完成 → 生成下一卷的弧
  → 自动保存后端草稿 (useAutoSaveDraft, 2秒防抖)
```

### 4.4 章节评审数据流

```
用户点击"评审本章"
  → 前端调用 POST /api/generate/review_chapter
  → 后端 ChapterReviewer.review_and_validate()
  → 构建评审 Prompt (5 维度加权评分):
  │   弧线对齐 (1.5x) | 连续性 (1.5x) | 情节漏洞 (1.5x)
  │   角色一致性 (1.0x) | 过渡自然度 (1.0x)
  → LLM 返回评审结果
  → 判定: 总分 >= 70 且无维度 < 50 → 通过
  → 返回 ReviewResult 给前端
  → 前端显示 5 维雷达图 + 问题列表 + 通过/失败状态
```

### 4.5 伏笔系统数据流

```
[埋设伏笔]
  章节保存 → extract_chapter_metadata() 自动检测新伏笔
  → ForeshadowingService.detect() → LLM 分析章节内容
  → 识别伏笔: 内容、埋设章节、埋设文本、规模(小/中/大)
  → 自动推荐回收目标 (卷→弧→里程碑级)
  → 保存到 ForeshadowingRepository

[注入伏笔提醒]
  生成新章节时 → ForeshadowingContextBuilder.build_context()
  → 按相关度评分 (关键词40% + 角色30% + 卷/弧匹配20% + 新鲜度10%)
  → 选出 Top-K 伏笔，格式化为提醒块
  → 注入到 Prompt 中，指导 LLM 在适当位置回收伏笔

[验证回收]
  章节生成后 → ForeshadowingValidator.validate()
  → 检查已生成内容是否提到了待回收伏笔的关键词和角色
  → 更新伏笔状态: open → hinted → partial → resolved

[用户管理]
  用户在伏笔管理页面手动: 添加/编辑/删除/标记回收/搜索/筛选
```

---

## 五、每个模块负责什么

### 5.1 前端层 (`frontend/`)

#### 5.1.1 入口与路由

| 文件 | 职责 |
|------|------|
| `main.tsx` | 应用入口。显示加载动画 → 同步后端工作区 → 确保活跃项目 → 挂载 App |
| `App.tsx` | 根组件。包裹 ConfirmProvider + BrowserRouter，定义 7 条路由 |
| `layout/DesktopLayout.tsx` | 壳布局。TitleBar + Sidebar + Outlet，macOS 磨砂玻璃风格 |

#### 5.1.2 全局状态

| 文件 | 职责 |
|------|------|
| `stores/generationStore.ts` | **唯一的全局状态源**。Zustand + persist 中间件，管理整个创作流水线的所有状态。按项目 ID 隔离 localStorage。持久化时剥离大文本（章节正文、截断摘要），优化存储空间 |

这是前端最核心的文件。它存储：
- 当前步骤 (0-4)
- 五步的产出数据（style, world, characters, plot, chapter）
- 所有章节元数据（不含正文）
- 时间线、卷摘要、全书摘要（层级记忆的前端副本）
- 卷/弧结构、当前弧索引、弧摘要
- 伏笔数据
- 生成配置
- 各种缓存字段

#### 5.1.3 页面组件

| 页面 | 路由 | 职责 |
|------|------|------|
| `OverviewPage` | `/overview` | 仪表盘。显示小说标题、类型、核心规则、统计数据、5 步进度、大纲结构 |
| `Workbench` | `/workbench` | 主工作台。根据当前步骤渲染对应的步骤组件。启用自动保存。显示保存状态指示器 |
| `LibraryPage` | `/library` | 小说库。显示当前进行中的小说统计 |
| `SettingsPage` | `/settings` | 设置页。LLM 模型选择、API 配置、存储路径、章节评审开关、数据导入导出 |
| `ArcContinuationPage` | `/arc-continuation` | 弧续写页。在原始大纲之外创建新的故事弧 |
| `ForeshadowingPage` | `/foreshadowing` | 伏笔管理页。统计卡片 + 快速扫描 + 伏笔 CRUD 面板 |
| `AnalyzePage` | `/analyze` | 文本分析页。粘贴参考文本 → 8 维度拆解分析报告 |

#### 5.1.4 步骤组件（五步流水线的 UI）

| 组件 | 步骤 | 职责 |
|------|------|------|
| `StyleStep` | Step 0 | 风格选择。三层布局：随机灵感骰子 → 三大爆款预设卡片 → 标准类型下拉 → 高级自定义（参考文本分析） |
| `WorldStep` | Step 1 | 世界观。输入描述 → 生成 WorldSetting → 可编辑的内联编辑器。包含 NovelTitleBanner |
| `CharacterStep` | Step 2 | 角色。批量生成 → 2 列卡片网格，每张卡片可内联编辑所有字段。支持单个重掷和追加配角 |
| `PlotStep` | Step 3 | 大纲。生成卷级大纲 → 可编辑的核心冲突/主题/叙事视角 + 卷/弧树结构。支持弧生成、卷拆分、书名/简介生成 |
| `ChapterStep` | Step 4 | 章节。最复杂的组件（1766 行）。三种生成模式、富文本编辑器、导演模式、评审系统、时间线集成、层级记忆、弹性弧引擎、完结流程 |

#### 5.1.5 共享组件

| 组件 | 职责 |
|------|------|
| `TitleBar` | 自定义 Tauri 窗口标题栏（最小化/最大化/关闭），可拖拽区域 |
| `Sidebar` | 导航侧边栏。项目切换器 + 主导航 + 步骤指示器 + 主题切换 + 重置按钮 |
| `NovelTitleBanner` | 浮动书名横幅。显示/编辑书名，支持 AI 重新生成 |
| `ForeshadowingPanel` | 伏笔 CRUD 面板。搜索、筛选、排序、添加/编辑对话框、回收推荐、过期检测 |
| `ReadOnlyBanner` | 只读模式提示横幅（用户回退到已完成步骤时显示） |
| `TimelinePanel` | 时间线记忆面板。PC 端右侧折叠栏，移动端全屏模态框 + 虚拟滚动 |
| `ChaptersReviewPanel` | 章节评审面板。已生成章节的可展开卡片，按需加载内容 |
| `useAutoSaveDraft` | 自动保存钩子。2 秒防抖，增量 PATCH（小变更）或全量 POST（大变更） |
| `ConfirmDialog` | 全局异步确认对话框系统。队列 + 自定义事件模式，任何组件都可调用 |

#### 5.1.6 API 客户端

| 文件 | 职责 |
|------|------|
| `services/api.ts` | **唯一的后端通信层**（1501 行）。封装 30+ 个 API 函数。每个请求携带 `X-Workspace-ID` 和 `X-Novel-Title` 头部实现工作区隔离。处理 LLM 输出中的 Markdown 代码围栏清理 |

API 函数分组：
- **生成**: 世界观、角色（单个/批量/追加）、大纲、章节（直出/大纲扩写/批量）、书名、简介、创意点子
- **弧系统**: 弧生成、弧冲突检查、弧续写、弧摘要
- **记忆**: 时间线更新、卷摘要、全书摘要
- **评审**: 章节评审、带伏笔检测的评审
- **伏笔**: 检测、加载、更新、删除、标记回收、推荐回收点、回收提醒
- **存档**: 草稿保存/加载、章节 CRUD、导出 TXT、元数据轮询
- **配置**: 存储配置、工作区列表
- **其他**: 风格分析、文本分析、卷拆分、注册表预种子

#### 5.1.7 工具与钩子

| 文件 | 职责 |
|------|------|
| `lib/tauri.ts` | Tauri 桌面 API 封装。`getApiBase()` 返回 API 基础 URL。窗口控制函数（最小化/最大化/关闭） |
| `lib/useTheme.ts` | 暗色/亮色主题钩子。读取 localStorage 或系统偏好，切换 `<html>` 的 `dark` 类 |
| `lib/useNovels.ts` | 多项目管理钩子。管理 `NovelProject[]` 在 localStorage 中，支持创建/切换/重命名/删除项目。启动时自动同步后端工作区 |
| `lib/utils.ts` | `cn()` 工具函数，合并 Tailwind 类名 |
| `utils/safeParseJson.ts` | 从 LLM 输出中健壮提取 JSON。剥离 Markdown 代码围栏 → 正则提取最外层 `{}` 或 `[]` |

#### 5.1.8 UI 基础组件

位于 `components/ui/`，基于 CVA (class-variance-authority) 构建：

`button` / `input` / `textarea` / `select` / `card` / `badge` / `dialog` / `tabs` / `tooltip`

#### 5.1.9 TypeScript 类型

| 文件 | 职责 |
|------|------|
| `types/index.ts` | 定义所有 TypeScript 接口，镜像后端 Pydantic 模型。确保前后端类型一致 |

---

### 5.2 后端层 (`backend/`)

#### 5.2.1 入口与配置

| 文件 | 职责 |
|------|------|
| `run_server.py` | 应用入口。加载 .env（支持 PyInstaller 打包路径），启动 uvicorn 在 8099 端口 |
| `config/settings.py` | 全局配置。LLM API 密钥/基础 URL/模型名、Mock 模式、上下文窗口大小、批处理大小、评审开关 |
| `celery_worker.py` | Celery 异步任务队列实例。当前为空壳，预留未来异步任务处理 |

#### 5.2.2 API 路由层 (`api/`)

| 文件 | 端点前缀 | 职责 |
|------|----------|------|
| `main.py` | — | FastAPI 应用工厂。配置 CORS、全局异常处理器，挂载 8 个路由器 |
| `deps.py` | — | 依赖注入。提供 `get_workspace()`、`get_novel_context()`、`get_state_manager()`、`load_registry_context()` |
| `routes/generation.py` | `/api/generate` | **核心生成 API**（1330 行）。世界观/角色/大纲/章节/弧/摘要/评审/伏笔的所有生成端点 |
| `routes/archive.py` | `/api/archive` | **草稿持久化 API**（857 行）。草稿保存/加载/合并、章节 CRUD、元数据轮询、注册表端点、保存后钩子 |
| `routes/config.py` | `/api/config` | 配置管理。LLM 设置读写、评审开关、存储路径、工作区列表 |
| `routes/data_transfer.py` | `/api/data` | 数据导入导出。`.novelforge` ZIP 格式的打包/恢复/统计 |
| `routes/inspirations.py` | `/api/inspirations` | 灵感库。创意点子的列表/消费/删除（阅后即焚） |
| `routes/registry.py` | `/api/registry` | 注册表预种子。从角色数据推断关系，从大纲提取故事结构 |
| `routes/style.py` | `/api/generate/analyze/style` | 风格分析。分析参考文本生成 StyleProfile |
| `routes/analyze.py` | `/api/analyze` | 文本分析。8 维度拆解参考文本 |

**依赖注入机制 (`deps.py`)：**

每个请求通过 HTTP 头部携带工作区信息：
- `X-Workspace-ID`: 工作区标识
- `X-Novel-Title`: 小说标题

`get_novel_context()` 提取这两个值，`get_state_manager()` 创建请求作用域的 StateManager 实例，`load_registry_context()` 加载角色状态、伏笔、智能上下文、故事状态、关系上下文——这些是章节生成所需的所有上下文。

#### 5.2.3 服务层 (`services/`)

**核心生成服务：**

| 文件 | 职责 |
|------|------|
| `generation_service.py` | **核心业务编排服务**（126KB）。封装 LLMClient + PromptManager + TokenBudget。实现所有生成方法：世界观、角色（单个/批量/追加）、大纲、章节（直出/大纲扩写/流式/批量）、弧（生成/检查/续写/摘要）、摘要（卷/全书）、元数据提取、创意点子。包含带哈希失效的上下文缓存、健壮的 JSON 提取、统一的章节截断策略 |

**伏笔子系统（7 个模块）：**

| 文件 | 职责 |
|------|------|
| `foreshadowing_service.py` | 统一伏笔服务。管理伏笔生命周期（CRUD、AI 检测、回收推荐、Prompt 注入）。使用字符级 Jaccard 相似度匹配 |
| `foreshadowing_repository.py` | 纯数据持久化层。原子写入，支持直接文件 I/O 和 StorageDriver |
| `foreshadowing_lifecycle.py` | 状态机。状态转换: open → hinted → partial → resolved / abandoned |
| `foreshadowing_matcher.py` | 三维匹配引擎。关键词 40% + 角色 30% + 实体 30%。使用 jieba 中文分词 |
| `foreshadowing_context_builder.py` | 上下文注入器。按相关度评分选出 Top-K 伏笔，格式化为提醒块 |
| `foreshadowing_sync.py` | 弧摘要同步。ArcSummary 存储伏笔 ID 引用，按弧/卷章节范围查询 |
| `foreshadowing_validator.py` | 生成后验证。检查已生成内容是否提到了待回收伏笔 |

**上下文与质量服务：**

| 文件 | 职责 |
|------|------|
| `context_builder.py` | 统一上下文构建器。5 层上下文：角色状态、关系、伏笔（Top 5）、时间线（最近 3 + 关键事件）、故事状态。声称节省 ~85% Token |
| `smart_context.py` | 智能上下文检索。从大纲提取关键词，搜索最近 10 章窗口之外的相关历史条目 |
| `chapter_reviewer.py` | 质量评审器。5 维度加权评分，高权重维度低于 50 自动失败，总分低于 70 失败 |
| `consistency_validator.py` | 一致性验证器。4 维度：角色状态、时间线、世界规则、情节逻辑。非阻塞（失败时放行） |
| `chapter_capacity.py` | 章节容量控制。事件权重（主事件 3、支线 1、细节 0.2），容量限制 = (字数/600) × 张力倍率。软审计自动修复，硬审计阻断 |
| `story_relevance.py` | 相关度评分引擎。4 维度：角色名匹配 40%、地点匹配 20%、关键词匹配 30%、时效性 10% |
| `analyze_service.py` | 文本分析服务。8 维度拆解参考文本 |
| `metrics_collector.py` | 指标收集器。记录每章生成的耗时、Token 用量、质量分数 |
| `quality_benchmark.py` | 质量基准系统。5 维度：角色一致性、关系一致性、冲突连续性、伏笔回收率、情节推进率 |
| `benchmark_runner.py` | CLI 基准运行器。支持 A/B 对比（注册表开/关） |

#### 5.2.4 数据层 (`data/`)

| 文件 | 职责 |
|------|------|
| `storage_driver.py` | 存储驱动抽象基类。定义接口：草稿 CRUD、章节 CRUD、想法 CRUD、通用键值存储 |
| `local_json_driver.py` | 默认存储驱动实现。原子写入（.tmp → os.replace）、元数据包装、章节文件按编号存储、章节索引缓存、自动 TXT 导出、发布 ChapterSaved 事件、通用键值存储（注册表用） |
| `draft_manager.py` | 草稿管理门面。封装 StorageDriver，提供：保存/加载/删除/合并、章节 CRUD、索引重建、自动迁移旧格式 |
| `storage_config.py` | 存储根目录配置。默认 `~/Documents/NovelForge/workspaces`，可通过 `.storage_config.json` 配置 |
| `character_registry.py` | 角色状态注册表。追踪每个角色的等级、状态、位置、关键物品、关系、重大事件、最后更新章节 |
| `random_ideas_manager.py` | 灵感管理器。单例模式，管理创意点子池。消费时触发异步 LLM 补充，阅后即焚 |

#### 5.2.5 状态层 (`state/`)

| 文件 | 职责 |
|------|------|
| `state_manager.py` | 统一入口。懒加载访问所有注册表 |
| `registries/story_registry.py` | 故事注册表。追踪活跃冲突、已解决冲突、戏剧性问题、未来目标。使用相关度引擎选择 Top N |
| `registries/relationship_registry.py` | 关系注册表。独立关系图谱，8 种关系类型，双向查询，强度值 0-100 |
| `registries/world_registry.py` | 世界注册表。全局标记、世界变量、世界事件 |
| `registries/faction_registry.py` | 阵营注册表。成员、盟友、敌人、影响力、资源、状态 |
| `registries/location_registry.py` | 地点注册表。类型（城/宗/境/墟）、归属、人口、状态、事件 |

#### 5.2.6 事件层 (`events/`)

| 文件 | 职责 |
|------|------|
| `event_bus.py` | 进程内同步事件总线。`subscribe(event_type, handler)` + `publish(event)`。每个处理器包裹在 try/except 中实现故障隔离 |
| `schemas.py` | 事件定义。`ChapterSaved`（章节保存）、`MetadataExtracted`（元数据提取完成）+ 相关数据类 |

**事件处理器链：**

```
ChapterSaved
  → StateExtractionHandler (提取元数据) → 发布 MetadataExtracted
      → CharacterHandler (更新角色注册表 + 关系注册表)
      → ForeshadowHandler (更新伏笔系统)
      → StoryHandler (更新故事注册表)
```

#### 5.2.7 工具 (`tools/`)

| 文件 | 职责 |
|------|------|
| `chapter_capacity_report.py` | CLI 诊断工具。分析节奏（张力趋势、呼吸章、高潮章）、容量异常、赶工/拖沓模式 |
| `registry_roi_report.py` | CLI ROI 工具。量化注册表系统的收益（注册表开 vs 关的质量分数对比） |

---

### 5.3 引擎层 (`engine/`)

引擎是系统的大脑——所有 LLM 交互都经过这里。

#### 5.3.1 LLM 客户端 (`llm_client.py`)

**唯一的大模型通信通道。** 整个应用中没有任何地方绕过它直接调用 LLM。

功能：
- `generate()`: 非流式生成，返回 `(内容, Token用量)` 元组
- `generate_stream()`: 流式生成，异步生成器逐块 yield 文本
- Mock 模式：通过关键词检测 Prompt 类型，返回对应的占位 JSON（世界观/角色/评审/伏笔/大纲等）
- 真实模式：使用 OpenAI SDK 的 AsyncOpenAI 客户端，兼容任何 OpenAI API 格式的端点
- 支持运行时覆盖：模型、API 密钥、基础 URL、超时、响应格式

#### 5.3.2 Prompt 管理器 (`prompt_manager.py`)

**系统中枢**（3139 行）。所有 Prompt 模板集中在此，没有任何 Prompt 在此文件之外构建。

所有方法都是 `@staticmethod`，组织为以下功能区域：

**A. 核心基础设施方法：**

| 方法 | 职责 |
|------|------|
| `_build_style_block()` | 构建风格指令块。处理三种情况：通用类型、标准类型 + 作者微调、类型专用预设 |
| `_build_timeline_block()` | 构建时间线条目块。注入摘要、状态变化、硬性约束（LLM 不得违反） |
| `_build_hierarchical_memory_block()` | **四层记忆注入系统**。全书摘要 → 弧摘要 → 卷摘要 → 时间线条目。每层使用 TokenBudget 优先级管理 |
| `_build_chapter_bridging_block()` | 构建衔接指令。提取场景位置、情绪状态、悬念、待办动作 |
| `_build_tension_rhythm_block()` | 分析最近 5 章张力，推荐当前章是"呼吸章"还是需要升级 |
| `_build_pacing_control_block()` | **节奏控制器**。三种模式：弧感知（最高优先级）、自然推进（最低 80 章保护）、进度导向（70% 设置/90% 冲刺/完结） |
| `_build_dynamic_memory_block()` | 动态记忆注入。按优先级从高到低填充 Token 预算 |

**B. 上下文压缩方法：**

| 方法 | 职责 |
|------|------|
| `build_world_context()` | 将 WorldSetting 压缩为紧凑文本块（~800 字） |
| `build_characters_context()` | 格式化角色卡（~5000 字），按 `first_appearance_chapter` 过滤防止剧透 |
| `build_plot_context()` | 压缩 PlotOutline（~3000 字），包含进度快照 |

**C. 生成 Prompt 模板（按领域）：**

| 领域 | 方法 |
|------|------|
| 世界观 | `build_world_system_prompt()` / `build_world_user_prompt()` |
| 角色 | `build_character_*` / `build_batch_characters_*` / `build_extra_character_*` (6 个变体) |
| 大纲 | `build_plot_*` / `build_volume_split_*` / `build_story_outline_idea_*` (含流式变体) |
| 随机创意 | `build_random_idea_*` / `build_random_idea_full_*` |
| 章节大纲 | `build_chapter_outline_*` (3-4 个场景段，张力级别，事件类型) |
| 章节正文 | `build_chapter_*` (5 个变体: JSON/流式/大纲扩写/大纲扩写流式/批量) |
| 批量操作 | `build_batch_outline_*` / `build_batch_expand_*` |
| 章节评审 | `build_chapter_review_prompt()` (五维度质量审计) |
| 书名/简介 | `build_book_description_prompt()` / `build_regenerate_novel_title_prompt()` |

**D. 弧系统 Prompt：**

`build_arc_continuation_*` / `build_volume_arc_generation_*` / `build_arc_summary_*` / `build_arc_resolution_check_*`

**E. 伏笔系统 Prompt：**

`build_foreshadowing_detection_*` / `build_foreshadowing_recommend_*` / `build_foreshadowing_reminder_block()`

**F. 元数据提取 Prompt：**

`build_extraction_*` — 统一提取 5 类信息：摘要、状态变化、场景元数据、伏笔更新、角色变化、故事结构变化

**G. 其他：**

- `get_genre_formula()`: 7 种类型的类型公式（开场模板、节奏、情绪弧、毒点警告、推荐钩子）
- `build_hook_instruction()`: 5 级张力对应的开头/结尾钩子技巧
- 三层缓存架构：稳定系统提示（层 1）→ 稳定上下文（层 2）→ 动态记忆（层 3）

#### 5.3.3 Token 预算管理器 (`token_budget.py`)

**防止上下文窗口溢出。**

- `estimate_tokens()`: 混合估算——中文字符 0.6 token/字，其他字符 0.3 token/字
- `TokenBudget` 类：
  - 默认上下文窗口 100 万 token（DeepSeek V4 Flash），最大输出 3.2 万 token
  - `consume(text)`: 从预算中扣除 Token，不足时按比例截断
  - `consume_or_omit(text, label)`: 非关键段落，预算不足时整个省略
  - 降级策略：世界 → 角色 → 大纲 → 时间线，按优先级逐步省略

#### 5.3.4 语义搜索引擎 (`semantic_search.py`)

**为超长小说（500+ 章）提供向量检索。**

- 基于 ChromaDB（可选依赖，未安装时优雅降级）
- `index_chapter()`: 索引每章前 2000 字
- `search_relevant()`: 语义搜索返回 Top-K 最相关章节，支持排除最近章节避免重复
- `build_smart_context_from_fragments()`: 将搜索结果格式化为 Prompt 就绪的文本块
- 余弦相似度匹配

---

### 5.4 共享层 (`shared/`)

#### 5.4.1 数据模型 (`schemas.py`)

**唯一的业务实体定义源**（630 行 Pydantic v2 模型）。前端、后端、引擎三方共享。

按领域组织：

**世界观与角色：**
- `WorldSetting`: 名称、力量体系、核心规则、历史背景、地理、科技水平、文化特色、基调
- `Character`: 姓名、年龄、性别、性格、职业、能力、背景故事、外貌、动机、阵营、状态、首次出场章节

**情节结构（层级）：**
- `Volume`: 顶层结构单元。包含弧和快速弧，预估章数，划分标准，情绪弧
- `StoryArc`: 50-80 章的故事线。核心冲突、关键角色、解决方式、阶段里程碑、情绪弧、状态
- `QuickArc`: 3-15 章的轻量弧。支线、副本、过渡用
- `ArcPhase`: 弧内的里程碑阶段。叙事任务、禁匆忙标记、情绪目标
- `Act`: 遗留结构单元（保留向后兼容）
- `PlotOutline`: 总纲。链接世界观、角色、卷、幕、弧、快速弧、主题、叙事视角

**章节系统：**
- `ChapterOutline`: 每章细纲。1-8 个场景段，整体张力级别
- `ChapterOutlineItem`: 场景段。张力级别(1-5)、事件类型(MAIN_EVENT/SIDE_EVENT/DETAIL)、目标、冲突
- `Chapter`: 完整章节。正文、字数、摘要、状态变化、评审结果、状态
- `ChapterMeta`: 轻量元数据（不含正文）。用于列表显示，节省 localStorage 空间

**生成配置：**
- `GenerationConfig`: 目标总章数、每章字数、批处理大小、导演模式参数

**风格系统：**
- `StyleAnalysis`: LLM 提取的风格特征
- `StyleProfile`: 用户选择的风格配置

**长期记忆系统：**
- `TimelineEntry`: 每章记忆记录。摘要、状态变化、场景位置、情绪状态、悬念、待办动作、张力级别
- `VolumeSummary`: 中期记忆，压缩 10-20 章
- `NovelSummary`: 全书摘要
- `ArcSummary`: 弧级压缩记忆。追踪已埋设/已回收的伏笔

**评审系统：**
- `ReviewDimension`: 单维度评分 (0-100) + 问题列表
- `ReviewResult`: 五维度评审结果。通过/失败判定

**伏笔系统：**
- `Foreshadowing`: 伏笔条目。内容、埋设章节、状态(open/partially_resolved/resolved/abandoned)、规模(small/medium/large)、目标、相关角色、优先级
- `ForeshadowingExtraction`: 伏笔提取统一 schema

**提取 Schema：**
- `CharacterExtraction`: 角色状态提取
- `ConflictExtraction`: 冲突提取
- `StoryChangesExtraction`: 故事结构变化
- `ChapterExtractionResult`: 主提取结果（合并摘要 + 状态变化 + 场景元数据 + 伏笔 + 角色 + 故事变化）

**分析报告：**
- `HookTechnique`: 钩子技巧
- `EmotionalPoint`: 情绪曲线点
- `AnalysisReport`: 完整拆解分析报告

---

### 5.5 风格系统 (`style_system/`)

| 文件 | 职责 |
|------|------|
| `presets.py` | 三大爆款预设的强风格注入词库 |

三大预设：

| 预设 | 风格 | 核心特征 |
|------|------|----------|
| `tomato_爽文` | 番茄无脑爽文 | 开局即巅峰、极致反差、爽点极密(每500字)、即时满足、疯狂打脸、情绪第一逻辑第二、绝对无敌、系统面板、反派降智、震惊旁白、黄金断章 |
| `qidian_硬核玄幻` | 起点硬核玄幻 | 代价守恒、信息即力量、智商博弈、碎片叙事、延迟满足、金手指本土化、鲜活群像、宿命感、规则碰撞、五感沉浸、呼吸式节奏 |
| `naodong_无限流` | 脑洞无限流 | 第四天灾、反向压榨、底层卡BUG、原创多元副本、系统受害者化、因果律道具、场外吐槽、灵活底线、逻辑闭环、手风琴节奏 |

每个预设包含约 15 条创作铁律，以约 2000 字的详细说明形式存在。这些铁律会被注入到每一个生成 Prompt 中，确保 AI 输出的风格一致性。

---

### 5.6 文档层 (`docs/`)

| 文件/目录 | 职责 |
|-----------|------|
| `docs/adr/` | 架构决策记录。3 篇已接受的 ADR |
| `docs/agents/` | AI Agent 配置文档。领域文档消费指南、Issue 追踪器规范、分类标签词汇表 |
| `CONTEXT.md` | 领域术语表。所有项目词汇的唯一权威定义 |
| `.clinerules` | AI 开发规则。架构原则、编码规范、工作流定义 |

**ADR 摘要：**

| ADR | 决策 |
|-----|------|
| 0012 | 事件驱动状态更新。章节保存 → EventBus → StateExtractionHandler → MetadataExtracted → 各处理器 |
| 0013 | 注册表只存事实。三层分离：注册表存可观测事实（层 1）、摘要存压缩叙事（层 2）、Prompt 实时推断（层 3） |
| 0014 | 注册表记录包含来源章节。所有变更必须包含 `chapter_number`、`source`、可选时间戳 |

---

## 六、关键技术决策

### 6.1 为什么用 Tauri 而不是 Electron？

Tauri 2.x 使用系统 WebView 而非捆绑 Chromium，打包体积小得多（~10MB vs ~100MB+），内存占用更低。对于桌面创作工具来说，用户可能长时间运行，内存效率很重要。

### 6.2 为什么后端是独立进程而不是内嵌？

Python 生态（FastAPI、Pydantic、OpenAI SDK、ChromaDB、jieba）比 Node.js 生态更适合 AI/NLP 任务。独立进程也便于 PyInstaller 打包为 sidecar exe，与 Tauri 原生集成。

### 6.3 为什么用 localStorage + 后端双存储？

localStorage 提供即时响应（无需网络往返），后端提供持久化保障。`useAutoSaveDraft` 钩子实现 2 秒防抖的自动同步，增量 PATCH 用于小变更，全量 POST 用于大变更。

### 6.4 为什么注册表只存事实？

如果注册表存储推断（如"角色 A 现在信任角色 B"），当后续章节推翻这个推断时，需要复杂的回滚逻辑。只存事实（如"角色 A 在第 50 章救了角色 B"）则更简单——推断在每次 Prompt 构建时实时计算，永远不会过时。

### 6.5 为什么事件总线是同步的？

这是桌面应用，不是分布式系统。同步事件总线足够简单可靠。处理器之间有依赖关系（StateExtractionHandler 必须先于 CharacterHandler 执行），同步执行天然保证顺序。

### 6.6 为什么 JSON 写入用 tmp + os.replace？

防止写入中途断电或崩溃导致文件损坏。先写 `.json.tmp`，成功后 `os.replace()` 原子替换目标文件。这是桌面应用数据安全的基本保障。

---

## 七、系统边界与约束

### 7.1 不做什么

- 不做实时协作（单用户桌面应用）
- 不做云同步（本地 JSON 存储）
- 不做微服务（单体架构，进程内调用）
- 不做数据库（文件系统 + JSON，避免 ORM 复杂度）
- 不做用户认证（单机使用，无网络暴露）

### 7.2 已知约束

- `generation_service.py` 和 `prompt_manager.py` 超过 3000 行，需要拆分
- pyproject.toml 中声明了未使用的依赖（SQLAlchemy、Alembic、Redis、Celery）
- 注册表冷启动问题：新小说没有历史数据，注册表为空
- 无 CI/CD 管道

### 7.3 多项目隔离

每个小说的数据完全隔离：
- localStorage: 按 `novel_active_project` 键隔离
- 后端文件系统: `{storage_root}/{workspace}/{novel_title}/` 目录隔离
- API 请求: 通过 `X-Workspace-ID` 和 `X-Novel-Title` 头部隔离

---

## 八、术语表

| 术语 | 含义 |
|------|------|
| 工作区 (Workspace) | 一个小说项目的后端存储空间 |
| 步骤 (Step) | 五步流水线中的一步（0-4） |
| 弧 (Story Arc) | 50-80 章的故事线，包含核心冲突和解决方式 |
| 快速弧 (Quick Arc) | 3-15 章的轻量弧，用于支线或过渡 |
| 卷 (Volume) | 顶层结构单元，包含多个弧 |
| 幕 (Act) | 遗留结构单元，保留向后兼容 |
| 阶段里程碑 (ArcPhase) | 弧内的分阶段标记 |
| 时间线 (Timeline) | 每章的记忆记录 |
| 注册表 (Registry) | 追踪特定维度状态的数据存储 |
| 事件总线 (Event Bus) | 进程内同步事件分发机制 |
| 导演模式 (Director Mode) | 用户手动注入临时场景指令 |
| Token 预算 | 上下文窗口的 Token 分配管理 |
| 语义搜索 | 基于向量相似度的历史内容检索 |
| 三层缓存 | 稳定系统提示 + 稳定上下文 + 动态记忆 |
| 阅后即焚 | 创意点子被使用后自动删除 |
| 注册表预种子 | 从角色/大纲数据推断初始注册表内容 |
