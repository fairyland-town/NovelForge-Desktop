# NovelForge Desktop — 项目全面审计报告

> 审计日期：2026-06-06
> 审计范围：全项目代码库、架构设计、数据流、存储、技术债、扩展能力
> 审计方法：8 路并行深度分析代理

---

## 第一部分：项目总览

### 1.1 目录树

```
NovelForge-Desktop/
├── .env                              # LLM API 密钥、模型配置、运行时设置
├── .gitignore
├── .clinerules                       # AI Agent 编码规范
├── CLAUDE.md                         # Claude Agent 技能定义
├── CONTEXT.md                        # 领域术语表（单一事实源）
├── README.md
├── RELEASE_NOTES.md
├── UI-USAGE-FLOW.md                  # UI 使用流程文档
├── pyproject.toml                    # Python 项目配置（构建、依赖、工具链）
├── requirements.txt                  # Python 依赖清单
├── app-icon.png
├── git_snapshot.bat
├── skills-lock.json
│
├── .agents/                          # Agent 配置
├── .claude/                          # Claude Agent 配置
├── .clawhub/                         # ClawHub 集成
├── .pytest_cache/                    # Pytest 缓存
├── .vscode/                          # VS Code 设置
│
├── docs/                             # 项目文档
│   └── agents/
│       ├── domain.md
│       ├── issue-tracker.md
│       └── triage-labels.md
│
├── skills/                           # 外部技能插件
│   └── github-personal-repo-publisher/
│
├── shared/                           # 共享 Pydantic 模型（前后端共用）
│   └── schemas.py                    # 所有核心数据模型
│
├── style_system/                     # 类型预设风格注入系统
│   └── presets.py                    # 3 种类型预设（番茄、起点、脑洞）
│
├── engine/                           # AI 核心引擎层
│   ├── llm_client.py                 # LLM API 客户端（OpenAI 兼容 + Mock 模式）
│   ├── prompt_manager.py             # 所有 Prompt 模板集中管理（2771 行）
│   ├── token_budget.py               # Token 预算管理
│   ├── semantic_search.py            # ChromaDB 向量搜索
│   └── prompt_versions/
│       └── changelog.md
│
├── backend/                          # Python FastAPI 后端
│   ├── run_server.py                 # 入口（uvicorn、PyInstaller 支持）
│   ├── celery_worker.py              # Celery 异步任务队列（Redis）
│   ├── requirements.txt
│   ├── novelforge-server.spec        # PyInstaller 打包配置
│   ├── api/                          # API 路由层
│   │   ├── main.py                   # FastAPI 应用入口、CORS、路由注册
│   │   ├── deps.py                   # 依赖注入（工作区、小说上下文）
│   │   └── routes/
│   │       ├── generation.py         # 所有生成端点（~1300 行）
│   │       ├── archive.py            # 草稿 CRUD、章节管理、元数据缓存（~857 行）
│   │       ├── config.py             # LLM 配置、存储路径、工作区列表
│   │       ├── data_transfer.py      # 导出/导入 .novelforge（ZIP）
│   │       ├── inspirations.py       # 灵感库 CRUD
│   │       └── style.py              # 风格分析端点
│   ├── config/
│   │   └── settings.py               # 全局设置（pydantic-settings、.env 加载）
│   ├── data/                         # 数据持久化层
│   │   ├── storage_config.py         # 存储根目录管理
│   │   ├── storage_driver.py         # 抽象存储驱动接口
│   │   ├── local_json_driver.py      # 本地 JSON 文件存储（原子写入）
│   │   ├── draft_manager.py          # 草稿管理器
│   │   ├── character_registry.py     # 角色状态追踪
│   │   ├── random_ideas_manager.py   # 灵感库 + AI 补货
│   │   └── workspaces/               # 运行时用户数据
│   ├── services/                     # 业务逻辑编排层
│   │   ├── generation_service.py     # 核心生成编排器（~2984 行）
│   │   ├── chapter_reviewer.py       # 5 维度章节质量评审
│   │   ├── consistency_validator.py  # 一致性校验器
│   │   ├── state_extraction_service.py  # 角色状态 + 伏笔提取
│   │   ├── smart_context.py          # 关键词时间线搜索
│   │   ├── foreshadowing_service.py        # 统一伏笔服务（591 行）
│   │   ├── foreshadowing_repository.py     # 伏笔数据持久化（202 行）
│   │   ├── foreshadowing_matcher.py        # 3 维匹配（关键词/角色/实体）
│   │   ├── foreshadowing_lifecycle.py      # 状态机（open→hinted→partial→resolved）
│   │   ├── foreshadowing_sync.py           # ArcSummary 与伏笔同步
│   │   ├── foreshadowing_context_builder.py # 伏笔上下文注入
│   │   └── foreshadowing_validator.py      # 生成后伏笔验证
│   └── tests/                        # 测试套件（伏笔系统 7 个测试文件）
│
└── frontend/                         # Tauri + React 桌面应用
    ├── package.json
    ├── index.html
    ├── vite.config.ts
    ├── tsconfig.json
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── src-tauri/                    # Tauri（Rust）原生壳
    │   ├── build.rs
    │   ├── icons/
    │   └── target/
    └── src/
        ├── main.tsx                  # React 入口
        ├── App.tsx                   # 路由（6 条路由）
        ├── index.css
        ├── types/
        │   └── index.ts             # TypeScript 接口（镜像 shared/schemas.py）
        ├── services/
        │   └── api.ts               # API 客户端（~1464 行）
        ├── stores/
        │   └── generationStore.ts   # Zustand 全局 Store（~860 行）
        ├── lib/
        │   ├── tauri.ts             # Tauri 窗口管理 + API 基础 URL
        │   ├── utils.ts             # Tailwind merge 工具
        │   ├── useTheme.ts          # 暗色/亮色主题 Hook
        │   └── useNovels.ts         # 多项目管理 Hook
        ├── utils/
        │   └── safeParseJson.ts     # 鲁棒 JSON 提取
        ├── layout/
        │   └── DesktopLayout.tsx    # 应用壳（TitleBar + Sidebar + Outlet）
        ├── pages/
        │   ├── OverviewPage.tsx     # 项目概览仪表板
        │   ├── Workbench.tsx        # 主创作工作台（5 步向导）
        │   ├── LibraryPage.tsx      # 小说库管理
        │   ├── SettingsPage.tsx     # LLM 配置、存储路径、模型选择
        │   ├── ForeshadowingPage.tsx    # 伏笔管理页
        │   └── ArcContinuationPage.tsx  # 故事弧续写规划页
        └── components/
            ├── TitleBar.tsx         # 自定义标题栏
            ├── Sidebar.tsx          # 导航侧边栏
            ├── NovelTitleBanner.tsx  # 浮动小说标题显示/编辑
            ├── ReadOnlyBanner.tsx   # 只读模式横幅
            ├── ForeshadowingPanel.tsx   # 伏笔 CRUD 面板
            ├── useAutoSaveDraft.ts  # 自动保存 Hook
            ├── useReadOnlyToast.tsx # 只读模式 Toast
            ├── common/
            │   └── Loading.tsx      # 加载动画
            ├── ui/                  # 可复用 UI 原语
            │   ├── button.tsx / input.tsx / textarea.tsx / select.tsx
            │   ├── dialog.tsx / tabs.tsx / tooltip.tsx / card.tsx
            │   ├── badge.tsx / ConfirmDialog.tsx
            └── steps/               # 5 步向导组件
                ├── StyleStep.tsx        # 步骤 0：类型/风格选择
                ├── WorldStep.tsx        # 步骤 1：世界观设定生成
                ├── CharacterStep.tsx    # 步骤 2：角色卡片生成
                ├── PlotStep.tsx         # 步骤 3：剧情大纲
                ├── ChapterStep.tsx      # 步骤 4：章节生成（~1765 行）
                ├── ChaptersReviewPanel.tsx  # 章节评审侧边栏
                └── TimelinePanel.tsx    # 时间线记忆侧边栏
```

### 1.2 各目录职责

| 目录 | 职责 | 代码量级 |
|------|------|----------|
| `backend/` | Python FastAPI 服务器。处理所有业务逻辑、数据持久化（本地 JSON 文件）、LLM 编排，向前端暴露 REST API。 | ~12,000 行 |
| `backend/api/` | 纯路由层。参数校验、依赖注入（工作区隔离），不含业务逻辑。 | ~3,500 行 |
| `backend/services/` | 业务逻辑编排层。生成服务、评审、校验、伏笔系统（7 个子模块）。 | ~6,000 行 |
| `backend/data/` | 数据持久化层。抽象存储驱动、JSON 文件实现、草稿管理、角色注册表、灵感库。 | ~1,500 行 |
| `engine/` | AI 核心引擎。LLM 客户端、Prompt 管理器（所有模板集中）、Token 预算、向量搜索。 | ~3,500 行 |
| `shared/` | 前后端共享的 Pydantic 数据模型（单一事实源）。 | ~400 行 |
| `style_system/` | 类型预设风格注入。3 种预置"爆款风格"指令。 | ~200 行 |
| `frontend/` | Tauri + React 桌面应用。所有 UI、用户交互、状态管理。 | ~15,000 行 |
| `frontend/src/stores/` | Zustand 全局 Store，localStorage 持久化。 | ~860 行 |
| `frontend/src/services/` | API 客户端封装。 | ~1,464 行 |
| `frontend/src/components/steps/` | 5 步向导 UI 组件。 | ~6,000 行 |
| `docs/` | 项目文档、Agent 协调文档、设计文档。 | — |

---

## 第二部分：核心模块分析

### 2.1 PromptManager

| 维度 | 详情 |
|------|------|
| **文件位置** | [prompt_manager.py](engine/prompt_manager.py)（2771 行） |
| **核心职责** | 集中管理所有 LLM 交互的 Prompt 模板。系统中每一个 Prompt 都在此定义——"所有 Prompt 必须在此定义，禁止在其他地方硬编码"。构建系统/用户 Prompt 用于：世界观生成、角色生成（单个/批量/追加）、剧情大纲、章节大纲、章节写作（流式/非流式）、章节评审、故事大纲灵感、随机灵感、书籍描述、弧线续写、弧线摘要、卷分割、伏笔检测/推荐、批量大纲/扩写、弧线解决检查。构建上下文块：世界观、角色、剧情、时间线、层级记忆、章节衔接、张力节奏、节奏控制、伏笔提醒、稳定系统 Prompt（3 层缓存架构）。 |
| **输入** | Schema 对象（WorldSetting, Character, PlotOutline, StyleProfile, TimelineEntry, VolumeSummary, NovelSummary, ArcSummary, StoryArc, ChapterOutline）、原始字符串、数字参数（chapter_number, target_total_chapters, words_per_chapter）、TokenBudget。 |
| **输出** | 字符串（system_prompt, user_prompt, 上下文块）和元组 (system_prompt, user_prompt)。 |
| **依赖** | `shared.schemas`（所有数据模型）、`engine.token_budget`（TokenBudget, estimate_tokens）。无外部服务依赖。 |
| **当前完成度** | ✅ 完全实现。所有 Prompt 方法均已完成，包含中文指令。支持 3 层缓存架构、导演模式、层级记忆、张力节奏分析、弧线感知节奏控制、伏笔提醒注入。 |
| **已知问题** | 无 TODO/FIXME。`_to_obj` 辅助函数将 dict 转换为 SimpleNamespace 以兼容前端数据——轻微代码异味，表明 dict/object 模式混用。 |

### 2.2 GenerationService

| 维度 | 详情 |
|------|------|
| **文件位置** | [generation_service.py](backend/services/generation_service.py)（~2984 行，~129KB） |
| **核心职责** | 业务编排服务，将 PromptManager 和 LLMClient 连接在一起。覆盖完整小说生成管线：风格分析、世界观生成、角色生成（单个/批量/追加）、剧情大纲、卷分割、每卷弧线生成、章节大纲、章节写作（流式/非流式）、章节评审、时间线提取、结构化前情摘要、卷/小说摘要、弧线续写、弧线摘要、弧线解决检查、统一章节元数据提取（`extract_chapter_metadata` 将 4 次 LLM 调用合并为 1 次）。管理上下文缓存（世界观、角色）带哈希失效机制。 |
| **输入** | Schema 对象、用户提示/字符串、数字参数。 |
| **输出** | Schema 对象（WorldSetting, Character, PlotOutline, Chapter, ChapterOutline, TimelineEntry, StyleProfile）、字典、AsyncGenerator（流式）。 |
| **依赖** | `engine.llm_client.LLMClient`、`engine.prompt_manager.PromptManager`、`engine.token_budget.TokenBudget`、`config.settings.settings`、`shared.schemas.*`。 |
| **当前完成度** | ✅ 完全实现。所有方法生产就绪，包含 JSON 提取、错误处理、降级策略（缓存摘要、分块长章节、默认大纲）、字数验证。 |
| **已知问题** | 无显式 TODO/FIXME。文件过大（~2984 行），应拆分为 5-6 个聚焦的服务类。`_extract_json` 函数有复杂的多级回退链处理 LLM 输出格式变体。 |

### 2.3 LLMClient

| 维度 | 详情 |
|------|------|
| **文件位置** | [llm_client.py](engine/llm_client.py)（375 行） |
| **核心职责** | 系统与外部 LLM API 的唯一通信通道。支持两种模式：Mock 模式（返回占位 JSON，模拟 30ms/5 字符打字机流式）和真实模式（OpenAI 兼容 API via `openai.AsyncOpenAI`）。提供非流式（`generate`）和流式（`generate_stream`）接口。配置分层：构造函数覆盖优先，回退到全局 `settings`（支持运行时热重配）。 |
| **输入** | prompt (str)、system_prompt (str)、kwargs（timeout, max_tokens, response_format）。 |
| **输出** | 非流式返回 `str`，流式返回 `AsyncGenerator[str, None]`。失败时抛出 `LLMClientError`。 |
| **依赖** | `config.settings.settings`（LLM_API_KEY, LLM_BASE_URL, LLM_MODEL_NAME, LLM_MOCK, LLM_TIMEOUT）、`openai.AsyncOpenAI`（延迟导入）。 |
| **当前完成度** | ✅ 完全实现。Mock 模式全面——通过关键词检测返回上下文适当的 JSON（世界观、角色、剧情、评审、时间线、风格等）。真实模式支持 response_format 透传、可配置 timeout/max_tokens。 |
| **已知问题** | 无 TODO/FIXME。Mock 模式使用关键词检测（组合 prompt+system_prompt），可能脆弱。无重试逻辑或速率限制。无指数退避。 |

### 2.4 ForeshadowSystem（伏笔系统）

伏笔系统是项目中**分解最彻底的模块**，由 7 个独立子模块组成，遵循清晰架构模式：

| 子模块 | 文件 | 行数 | 职责 | 完成度 |
|--------|------|------|------|--------|
| **ForeshadowingService** | [foreshadowing_service.py](backend/services/foreshadowing_service.py) | 591 | 统一服务：检测、提取、推荐、Prompt 注入、CRUD、持久化。 | ✅ |
| **ForeshadowingRepository** | [foreshadowing_repository.py](backend/services/foreshadowing_repository.py) | 202 | 纯数据持久化层。CRUD 操作、查询方法（get_open, get_resolved, get_stale）。原子写入。 | ✅ |
| **ForeshadowingMatcher** | [foreshadowing_matcher.py](backend/services/foreshadowing_matcher.py) | 312 | 3 维匹配去重：关键词 40%（jieba TF-IDF）、角色 30%、实体 30%（正则提取中文地名/物品/势力）。 | ✅（1 个 TODO） |
| **ForeshadowingLifecycleManager** | [foreshadowing_lifecycle.py](backend/services/foreshadowing_lifecycle.py) | 264 | 中央状态机。强制有效状态转换（open→hinted→partial→resolved，open→abandoned）。计算进度百分比（0/20/50/100）。 | ✅ |
| **ForeshadowingContextBuilder** | [foreshadowing_context_builder.py](backend/services/foreshadowing_context_builder.py) | 297 | 构建章节生成 Prompt 的伏笔上下文。按相关性过滤（关键词 40%、角色 30%、卷/弧匹配 20%、新鲜度 10%）、排名、格式化。 | ✅ |
| **ForeshadowingSyncService** | [foreshadowing_sync.py](backend/services/foreshadowing_sync.py) | 185 | 同步 ArcSummary 与 ForeshadowingRepository。确保 ArcSummary 引用伏笔 ID 而非维护并行文本数据。 | ✅ |
| **ForeshadowingValidator** | [foreshadowing_validator.py](backend/services/foreshadowing_validator.py) | 149 | 生成后验证。检查哪些开放伏笔在生成的章节内容中被提及，更新提及追踪。检测阈值：keyword_score > 0.2 或 character_score > 0.3。 | ✅ |

**唯一 TODO**：[foreshadowing_matcher.py:223](backend/services/foreshadowing_matcher.py#L223) — `semantic_score()` 方法返回 0.0 作为存根，标记 `# TODO: Phase 2 - implement with embedding API`。这意味着伏笔匹配器的三维相似度实际上是二维的（关键词 + 角色），降低了去重准确性。

**测试覆盖**：7 个测试文件覆盖所有子模块。

### 2.5 TimelineSystem（时间线系统）

**无独立模块**。时间线功能分布在多个位置：

| 组件 | 文件 | 职责 |
|------|------|------|
| 时间线提取 | [generation_service.py](backend/services/generation_service.py) `generate_timeline_update()` | 从章节内容通过 LLM 提取时间线条目（摘要、状态变化、场景位置、情感状态、悬念、待办、张力等级） |
| 统一提取 | [generation_service.py](backend/services/generation_service.py) `extract_chapter_metadata()` | 统一提取，包含时间线数据作为 4 个输出类别之一 |
| 时间线上下文 | [prompt_manager.py](engine/prompt_manager.py) `_build_timeline_block()` | 构建时间线上下文块用于 Prompt 注入 |
| 层级记忆 | [prompt_manager.py](engine/prompt_manager.py) `_build_hierarchical_memory_block()` | 构建多级记忆（小说→弧线→卷→章节时间线） |
| 数据模型 | [schemas.py](shared/schemas.py) `TimelineEntry` | 时间线条目 Pydantic 模型 |

**完成度**：功能完整，但非独立模块。时间线提取、层级记忆注入、张力分析均已工作。

### 2.6 ContextSystem（上下文系统）

**无独立模块**。上下文管理分布在多个位置：

| 组件 | 文件 | 行数 | 职责 |
|------|------|------|------|
| 智能上下文检索 | [smart_context.py](backend/services/smart_context.py) | 163 | 基于关键词的全局时间线搜索，检索最近 10 章窗口之外的相关历史条目 |
| Token 预算管理 | [token_budget.py](engine/token_budget.py) | 122 | Token 预算管理。估算 token（中文 0.6 token/字符，其他 0.3），追踪消耗，自动截断或省略区块 |
| 向量搜索 | [semantic_search.py](engine/semantic_search.py) | 308 | ChromaDB 向量搜索引擎。索引章节内容，执行余弦相似度搜索，返回相关片段 |
| 状态提取 | [state_extraction_service.py](backend/services/state_extraction_service.py) | 189 | 从章节内容在单次 LLM 调用中提取角色状态变化和伏笔更新 |
| 上下文缓存 | [generation_service.py](backend/services/generation_service.py) | — | `get_world_context()` 和 `get_characters_context()` 带哈希失效机制 |
| 上下文构建器 | [prompt_manager.py](engine/prompt_manager.py) | — | `build_world_context()`、`build_characters_context()`、`build_plot_context()`，均支持 TokenBudget 感知 |

**完成度**：功能完整。`smart_context.py` 是较简单的关键词方法；`semantic_search.py` 是更高级的向量方法（ChromaDB 依赖可选）。

### 2.7 MemorySystem（记忆系统）

**无独立模块**。记忆管理是一种架构模式，分布在多个位置：

| 层级 | 组件 | 职责 |
|------|------|------|
| **层级记忆** | [prompt_manager.py](engine/prompt_manager.py) `_build_hierarchical_memory_block()` | 4 级记忆系统：小说级摘要（200-400 字符）→ 当前弧线摘要（500-1000）→ 最近 2 卷摘要（各 400-800）→ 最近 10 章时间线。每级支持 TokenBudget 感知（可省略）。 |
| **动态记忆** | [prompt_manager.py](engine/prompt_manager.py) `_build_dynamic_memory_block()` | 替换固定窗口为自适应填充：从最高到最低优先级填充直到 token 预算耗尽。用于批量大纲/扩写。 |
| **3 层缓存架构** | [prompt_manager.py](engine/prompt_manager.py) | Layer 1：稳定系统 Prompt（会话内不变）；Layer 2：稳定上下文 Prompt（世界观+角色+剧情）；Layer 3：动态记忆。设计用于 DeepSeek Prompt 缓存最大化命中率。 |
| **记忆生成** | [generation_service.py](backend/services/generation_service.py) | `generate_volume_summary()` 压缩 10-20 章摘要为卷级；`generate_novel_summary()` 压缩卷摘要为小说级；`generate_arc_summary()` 压缩弧线章节；`generate_structured_prev_summary()` 为下一章生成衔接摘要。 |
| **智能检索** | [smart_context.py](backend/services/smart_context.py) | 基于关键词的相关历史时间线条目检索。 |
| **向量检索** | [semantic_search.py](engine/semantic_search.py) | 通过 ChromaDB 的语义相关历史章节检索。 |

**完成度**：功能完整。记忆系统精密，具有层级压缩、Token 预算感知注入、关键词和向量检索。小说摘要和卷摘要生成方法支持百万字小说扩展。无专用"MemorySystem"类——架构按设计分布。

---

## 第三部分：数据流分析

### 3.1 用户点击生成章节的完整调用链

#### 调用顺序图

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ ChapterStep.tsx (5 步向导 - 步骤 4)                          │   │
│  │                                                             │   │
│  │  3 种生成模式（Tab 切换）：                                    │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐                  │   │
│  │  │ 单章模式  │  │ 批量模式  │  │ 快速生成  │                  │   │
│  │  │ 大纲→扩写 │  │ 批量大纲  │  │ 直接生成  │                  │   │
│  │  └────┬─────┘  └────┬─────┘  └────┬─────┘                  │   │
│  │       │              │              │                        │   │
│  │  ┌────▼──────────────▼──────────────▼────────────────────┐  │   │
│  │  │ 从 Zustand Store 收集上下文：                          │  │   │
│  │  │ world, characters, plot, style, timeline,              │  │   │
│  │  │ generationConfig, volumeSummaries, novelSummary,       │  │   │
│  │  │ arcSummaries, currentArc, temp_injection               │  │   │
│  │  └──────────────────────┬─────────────────────────────────┘  │   │
│  └──────────────────────────┼─────────────────────────────────────┘   │
│                             │                                        │
│  ┌──────────────────────────▼─────────────────────────────────────┐  │
│  │ api.ts — API 客户端                                            │  │
│  │                                                                │  │
│  │  post<T>() 或 SSE 流式读取：                                    │  │
│  │  • Content-Type: application/json                              │  │
│  │  • X-Workspace-ID: {workspace}                                 │  │
│  │  • X-Novel-Title: {novel_title}                                │  │
│  └──────────────────────────┬─────────────────────────────────────┘  │
│                             │                                        │
└─────────────────────────────┼────────────────────────────────────────┘
                              │ HTTP POST / SSE
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         BACKEND                                     │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────────▼─────────────────────────────────────┐ │
│  │ generation.py — 路由处理器                                      │ │
│  │                                                                │ │
│  │  1. Pydantic 模型验证请求                                        │ │
│  │  2. deps.get_optional_novel_context()                          │ │
│  │     → 提取 X-Workspace-ID, X-Novel-Title                       │ │
│  │  3. deps.load_registry_context()                               │ │
│  │     → character_states_context (CharacterRegistry)             │ │
│  │     → foreshadowing_context (ForeshadowingService)             │ │
│  │     → smart_context (smart_context.retrieve_smart_context())   │ │
│  └──────────────────────────┬─────────────────────────────────────┘ │
│                             │                                        │
│  ┌──────────────────────────▼─────────────────────────────────────┐ │
│  │ GenerationService — 业务编排层                                  │ │
│  │                                                                │ │
│  │  1. 创建 TokenBudget                                            │ │
│  │  2. 构建上下文字符串（带缓存）：                                  │ │
│  │     → world_ctx = get_world_context(world_setting)             │ │
│  │     → chars_ctx = get_characters_context(characters)           │ │
│  │     → plot_ctx = build_plot_context(plot_outline)              │ │
│  │  3. 构建 System Prompt：                                        │ │
│  │     → 基础角色指令 ("你是一个资深小说作者...")                     │ │
│  │     → 风格块 (_build_style_block)                              │ │
│  │     → 层级记忆块 (_build_hierarchical_memory_block)             │ │
│  │       • 全书主线摘要                                            │ │
│  │       • 当前故事弧线                                            │ │
│  │       • 近期卷级剧情回顾 (最近 2 卷)                             │ │
│  │       • 最近动态与前情提要 (最近 10 章)                          │ │
│  │     → 角色状态上下文                                            │ │
│  │     → 伏笔上下文                                                │ │
│  │     → 智能上下文 (语义检索的历史片段)                             │ │
│  │     → 导演模式注入 (temp_injection)                             │ │
│  │  4. 构建 User Prompt：                                          │ │
│  │     → 世界观设定 (max 800 字符)                                 │ │
│  │     → 本章出场角色 (max 5000 字符)                              │ │
│  │     → 当前剧情节点 (max 3000 字符)                              │ │
│  │     → 章节衔接指令 (前情摘要 + 衔接提示)                         │ │
│  │     → 节奏控制指令 (弧线感知 + 张力分析)                         │ │
│  │     → 任务指令 + JSON 格式要求                                  │ │
│  │  5. 调用 LLMClient.generate() 或 .generate_stream()            │ │
│  │  6. 解析 JSON 响应 → Chapter 对象                               │ │
│  └──────────────────────────┬─────────────────────────────────────┘ │
│                             │                                        │
│  ┌──────────────────────────▼─────────────────────────────────────┐ │
│  │ LLMClient — LLM 通信层                                         │ │
│  │                                                                │ │
│  │  Mock 模式：返回硬编码 JSON，模拟打字机流式                       │ │
│  │  真实模式：openai.AsyncOpenAI → chat.completions.create()       │ │
│  │                                                                │ │
│  │  → 返回 str（非流式）或 AsyncGenerator[str, None]（流式）        │ │
│  └──────────────────────────┬─────────────────────────────────────┘ │
│                             │                                        │
└─────────────────────────────┼────────────────────────────────────────┘
                              │ SSE Stream / JSON Response
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND (续)                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────────▼─────────────────────────────────────┐ │
│  │ ChapterStep.tsx — onDone 回调                                   │ │
│  │                                                                │ │
│  │  1. setChapter({content, title, ...}) → Zustand Store           │ │
│  │     → backupChapterContent() → localStorage（同步备份）          │ │
│  │     → saveChapterContent(N, chapter) → POST /api/archive/chapter│ │
│  │     → 更新 chapters[] 数组（仅元数据，内容剥离）                  │ │
│  └──────────────────────────┬─────────────────────────────────────┘ │
│                             │                                        │
│  ┌──────────────────────────▼─────────────────────────────────────┐ │
│  │ "确认保存并提取记忆" 按钮                                       │ │
│  │                                                                │ │
│  │  1. saveChapterContent() → POST /api/archive/chapter/{N}       │ │
│  │  2. exportChapterTxt() → POST /api/archive/chapter/{N}/export  │ │
│  │  3. 轮询 fetchChapterMetadata()（最多 40 次，3s 间隔）          │ │
│  │     → 等待后台 LLM 元数据提取完成                                │ │
│  │  4. addTimelineEntry() → 更新前端时间线                          │ │
│  │  5. setPrevSummary() → 设置下一章的前情摘要                      │ │
│  │  6. loadForeshadowingFromBackend() → 同步伏笔状态               │ │
│  │  7. 每 10 章：自动生成卷摘要 + 小说摘要                          │ │
│  │  8. 每 5 章：检查弧线解决状态                                    │ │
│  └──────────────────────────┬─────────────────────────────────────┘ │
│                             │                                        │
└─────────────────────────────┼────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         BACKEND — 持久化                            │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────────────────▼─────────────────────────────────────┐ │
│  │ archive.py — POST /api/archive/chapter/{N}                     │ │
│  │                                                                │ │
│  │  1. draft_manager.save_chapter()                               │ │
│  │     → LocalJsonDriver.save_chapter()                           │ │
│  │       • 原子写入：serialize → .json.tmp → os.replace()          │ │
│  │       • 写入 chapters/chapter_NNNN.json                        │ │
│  │       • 更新 .chapter_index.json                               │ │
│  │  2. _trigger_post_save_hooks() — 后台异步任务：                  │ │
│  │     → [后台] _extract_and_update_state()                       │ │
│  │       • GenerationService.extract_chapter_metadata()（1 次 LLM）│ │
│  │       • CharacterRegistry.apply_extraction()                   │ │
│  │       • ForeshadowingService 更新                              │ │
│  │       • 保存 metadata_cache_N.json                             │ │
│  │     → [每 5 章后台] _run_consistency_check()                   │ │
│  │       • ConsistencyValidator 校验                               │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  最终存储文件：                                                       │
│  {workspace}/{novel_title}/                                         │
│  ├── chapters/chapter_NNNN.json    # 章节完整数据                    │
│  ├── chapters/.chapter_index.json  # 章节元数据索引                   │
│  ├── metadata_cache_N.json         # 章节元数据缓存                   │
│  ├── character_registry.json       # 角色状态注册表                   │
│  ├── foreshadowing.json            # 伏笔追踪                        │
│  ├── consistency_log.json          # 一致性日志                       │
│  └── txt/第NNNN章_标题.txt          # 纯文本导出                      │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 关键数据流特点

1. **前端是真相源**：时间线、卷摘要、小说摘要、弧线摘要由前端管理，每次 API 调用作为请求体字段传递。后端无服务端会话或状态存储——每次请求无状态。

2. **后台元数据提取**：章节保存后，后台启动异步 LLM 调用提取元数据（时间线、摘要、伏笔、角色状态变化），合并为单次 LLM 调用以提高效率。

3. **3 层缓存架构**：批量生成路径使用稳定系统 Prompt（会话内不变）+ 稳定上下文 Prompt + 动态记忆，最大化 LLM API 缓存命中率。

4. **原子写入**：所有 JSON 文件写入使用 `.json.tmp` + `os.replace()` 模式防止损坏。

---

## 第四部分：状态管理分析

### 4.1 Character Registry（角色注册表）

| 维度 | 详情 |
|------|------|
| **实现方式** | ✅ 完全实现 |
| **后端文件** | [character_registry.py](backend/data/character_registry.py) |
| **数据模型** | `CharacterState` dataclass：name, current_level, status (alive/injured/missing/dead), location, key_items, relationships, last_updated_chapter, significant_events |
| **注册表类** | `CharacterRegistry` — 完整 CRUD 注册表模式，JSON 文件持久化 |
| **存储** | `{workspace}/{novel_title}/character_registry.json` |
| **更新管线** | 每章后通过 `StateExtractionService`（LLM 提取角色状态变化）→ `apply_extraction()` 批量更新并自动保存 |
| **查询方法** | `get()` / `get_states()` / `get_all()` / `get_alive_characters()` |
| **Prompt 注入** | `build_context_for_chapter()` 构建可注入 Prompt 的上下文块 |

### 4.2 World State（世界状态）

| 维度 | 详情 |
|------|------|
| **实现方式** | ⚠️ 仅前端，无后端注册表 |
| **前端类型** | `WorldSetting` 接口：name, novel_title, power_system[], core_rules, historical_background, geography[], technological_level, cultural_features[], world_tone |
| **状态管理** | Zustand Store 的 `world: WorldSetting | null`，带 `setWorld()` 和 `updateWorld()` 操作 |
| **缺失** | 无专用后端 `WorldRegistry`。世界观作为整体草稿快照（`current_draft.json`）的一部分存储，非独立追踪的状态实体。无世界状态演化追踪（如世界规则如何随章节变化）。世界观被视为静态设计时输入，非动态运行时状态。 |

### 4.3 Faction State（势力状态）

| 维度 | 详情 |
|------|------|
| **实现方式** | ❌ 不存在 |
| **现有部分** | `Character` 类型有 `faction: string | null` 字段——每个角色卡上的纯文本字段。`CharacterState` 的 `relationships` 可引用势力。 |
| **缺失** | 无独立势力/组织管理系统。无势力注册表、势力状态追踪、势力层级或关系模型。势力仅作为附加在单个角色上的自由文本字符串。无法追踪势力权力变化、成员变化、联盟或冲突作为一等实体。 |

### 4.4 Location State（位置状态）

| 维度 | 详情 |
|------|------|
| **实现方式** | ❌ 不存在 |
| **现有部分** | `CharacterState` 有 `location: string` 字段追踪每个角色当前位置。`TimelineEntry` 有 `scene_location?: string` 记录章节结束时的场景位置。`WorldSetting` 有 `geography: string[]` 静态地理特征列表。`StateExtractionService` 从章节文本提取 `location`。 |
| **缺失** | 无专用位置注册表或位置状态管理。位置是自由文本字符串，无结构化数据（无描述、属性、区域/城市/建筑层级、连接位置图）。无法管理位置特定状态（如"此城被围困"或"此地牢已清理"）。 |

### 4.5 Relationship State（关系状态）

| 维度 | 详情 |
|------|------|
| **实现方式** | ⚠️ 嵌入在角色注册表中 |
| **现有实现** | `CharacterState` 有 `relationships: dict[str, str]`——映射另一个角色/实体名称到关系描述字符串的字典。`StateExtractionService` 提取 `relationships`。`update_character()` 通过 `existing.relationships.update(relationships)` 合并新关系。`build_context_for_chapter()` 将关系渲染为"A→B"对。 |
| **缺失** | 无独立关系图或关系注册表。关系作为每个角色的扁平键值对存储，无双向追踪、无关系类型分类、无亲密度/好感度评分、无法高效查询"与 X 相关的所有角色"。 |

### 4.6 状态管理总结

| 注册表 | 文件 | 存储模式 | 状态 |
|--------|------|----------|------|
| Character Registry | `backend/data/character_registry.py` | `{workspace}/{novel}/character_registry.json` | ✅ 完全实现 |
| Foreshadowing Service | `backend/services/foreshadowing_service.py` | `{workspace}/{novel}/foreshadowing.json` | ✅ 完全实现（7 个子模块） |
| Consistency Log | `backend/services/consistency_validator.py` | `{workspace}/{novel}/consistency_log.json` | ✅ 完全实现 |
| World Registry | — | — | ❌ 缺失 |
| Faction Registry | — | — | ❌ 缺失 |
| Location Registry | — | — | ❌ 缺失 |
| Standalone Relationship Registry | — | — | ❌ 缺失（嵌入角色注册表） |

---

## 第五部分：上下文注入分析

### 5.1 Prompt 最终组成

章节生成（最复杂场景）的最终 Prompt 由以下部分组装：

#### System Prompt 组成

| 序号 | 组件 | 最大字符 | 估算 Token | 预算优先级 |
|------|------|----------|------------|------------|
| 1 | 基础角色指令 | 50 | ~30 | 固定 |
| 2 | 风格块 (`_build_style_block`) | 500 | ~300 | 固定 |
| 3 | 全书主线摘要 | 400 | ~240 | 最高（可省略） |
| 4 | 当前故事弧线 | 1,000 | ~600 | 高（可省略） |
| 5 | 近期卷级剧情回顾（最近 2 卷） | 1,600 | ~960 | 中（可省略） |
| 6 | 最近动态与前情提要（最近 10 章） | 3,000 | ~1,800 | 记忆中最低（可省略） |
| 7 | 角色状态上下文 | 800 | ~480 | 可省略 |
| 8 | 伏笔上下文 | 800 | ~480 | 可省略 |
| 9 | 智能上下文（语义检索） | 500 | ~300 | 可省略 |
| 10 | 导演模式注入 | 300 | ~180 | 可省略 |

#### User Prompt 组成

| 序号 | 组件 | 最大字符 | 估算 Token | 预算优先级 |
|------|------|----------|------------|------------|
| 1 | 世界观设定 | 800 | ~480 | 可截断 |
| 2 | 本章出场角色 | 5,000 | ~3,000 | 可截断 |
| 3 | 当前剧情节点 | 3,000 | ~1,800 | 可截断 |
| 4 | 章节衔接指令 | 1,000 | ~600 | 可省略 |
| 5 | 节奏控制指令 | 1,500 | ~900 | 固定（始终包含） |
| 6 | 任务指令 + JSON 格式 | 200 | ~120 | 固定 |

### 5.2 Token 占用估算汇总

| 组件类别 | 典型 Token 占用 | 最大 Token 占用 | 说明 |
|----------|----------------|----------------|------|
| **世界观** | ~480 | ~480 | name, power_system, core_rules, geography 等 |
| **人物** | ~3,000 | ~3,000 | 按 first_appearance_chapter 过滤的角色卡片 |
| **时间线** | ~1,800 | ~1,800 | 最近 10 章的 TimelineEntry |
| **卷摘要** | ~960 | ~960 | 最近 2 卷的 VolumeSummary |
| **伏笔** | ~480 | ~480 | 未解决伏笔清单 + 回收提醒 |
| **导演模式** | ~180 | ~180 | temp_injection 临时加戏指令 |
| **弧线摘要** | ~600 | ~600 | 当前故事弧线摘要 |
| **小说摘要** | ~240 | ~240 | 全书主线摘要 |
| **角色状态** | ~480 | ~480 | 角色注册表数据 |
| **智能上下文** | ~300 | ~300 | 语义检索的历史片段 |
| **风格** | ~300 | ~300 | 类型/风格指令 |
| **节奏控制** | ~900 | ~900 | 弧线感知 + 张力分析 |
| **章节衔接** | ~600 | ~600 | 前情摘要 + 衔接提示 |
| **其他** | ~150 | ~150 | 基础指令、任务指令、格式要求 |
| **合计** | **~10,470** | **~10,470** | |

> **注意**：默认上下文窗口为 1,000,000 Token（`LLM_CONTEXT_WINDOW=1000000`），Prompt 占用约 10,470 Token，仅使用约 1%。预算非常充裕。`consume_or_omit` 机制在预算紧张时会优先省略低优先级块（智能上下文、伏笔、角色状态），同时截断世界观/角色/剧情上下文。

### 5.3 层级记忆系统

```
┌─────────────────────────────────────────────────┐
│                 System Prompt                    │
│                                                 │
│  ┌───────────────────────────────────────────┐  │
│  │ Level 1: 全书主线摘要 (最高优先级)          │  │
│  │ NovelSummary — 200-400 字符               │  │
│  └───────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────┐  │
│  │ Level 2: 当前故事弧线                      │  │
│  │ ArcSummary — 500-1000 字符                │  │
│  └───────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────┐  │
│  │ Level 3: 近期卷级剧情回顾 (最近 2 卷)       │  │
│  │ VolumeSummary[] — 每卷 400-800 字符        │  │
│  └───────────────────────────────────────────┘  │
│  ┌───────────────────────────────────────────┐  │
│  │ Level 4: 最近动态与前情提要 (最近 10 章)     │  │
│  │ TimelineEntry[] — 每章含摘要/状态/位置/     │  │
│  │ 情感/悬念/待办/张力等级                      │  │
│  └───────────────────────────────────────────┘  │
│                                                 │
│  Token 预算耗尽时从 Level 4 → Level 1 依次省略    │
└─────────────────────────────────────────────────┘
```

---

## 第六部分：数据库与存储

### 6.1 JSON 文件存储

**所有数据存储均为纯文件 JSON 架构**。无 SQLite、无 ORM、无数据库。

#### 每小说文件（`{storage_root}/{workspace}/{novel_title}/`）

| 文件 | 用途 | 模块 |
|------|------|------|
| `current_draft.json` | 完整小说快照（所有进度、元数据包装） | `draft_manager.py` |
| `random_ideas.json` | 头脑风暴/灵感列表（元数据包装） | `random_ideas_manager.py` |
| `character_registry.json` | 角色状态追踪（等级、位置、物品、关系） | `character_registry.py` |
| `foreshadowing.json` | 伏笔追踪（已埋、已解、目标） | `foreshadowing_service.py` |
| `consistency_log.json` | 一致性校验问题日志（最近 100 条） | `consistency_validator.py` |
| `metadata_cache_{N}.json` | 每章提取的元数据（时间线、摘要） | `archive.py` |
| `.chapter_index.json` | 章节元数据索引缓存（无内容） | `local_json_driver.py` |

#### 每章节文件（`{storage_root}/{workspace}/{novel_title}/chapters/`）

| 文件 | 用途 |
|------|------|
| `chapter_NNNN.json` | 单章完整数据（元数据包装） |

#### 每工作区文件（`{storage_root}/{workspace}/`）

| 文件 | 用途 | 模块 |
|------|------|------|
| `.project_meta.json` | 追踪 `current_novel` 和 `novel_list` | `draft_manager.py` |

#### TXT 导出文件（`{storage_root}/{workspace}/{novel_title}/txt/`）

| 文件 | 用途 |
|------|------|
| `第NNNN章_标题.txt` | 每章可读纯文本导出 |

#### 存储配置（`backend/data/.storage_config.json`）

存储可配置的存储根路径，默认 `~/Documents/NovelForge/workspaces`。

### 6.2 前端 localStorage

| localStorage Key | 用途 | 模块 |
|---|---|---|
| `novel_projects` | 项目列表（id, name, dates, genre, chapterCount） | `useNovels.ts` |
| `novel_active_project` | 当前选中项目 ID | `useNovels.ts` |
| `novel_deleted_projects` | 已删除项目 ID 集合（防止后端同步复活） | `useNovels.ts` |
| `novel_factory_progress_{id}` | 完整 Zustand Store 状态（zustand/persist 持久化） | `generationStore.ts` |
| `novel_factory_progress_{id}_chapter_backup_{N}` | 每章内容备份（fire-and-forget，防止异步保存期间丢失） | `generationStore.ts` |
| `novel_theme` | UI 主题偏好 | `useTheme.ts` |

### 6.3 存储驱动架构

```
┌─────────────────────────────────────────────────┐
│           StorageDriver (抽象接口)                │
│  storage_driver.py                              │
│  方法：save_draft, load_draft, save_ideas,      │
│  load_ideas, save_chapter, load_chapter,        │
│  delete_chapter, list_chapters, export_to_txt   │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────┐
│        LocalJsonDriver (唯一实现)                │
│  local_json_driver.py                           │
│                                                 │
│  • 原子写入：serialize → .json.tmp → os.replace()│
│  • 元数据包装：{"metadata": {...}, "data": {...}}│
│  • 目录隔离：{storage_root}/{workspace}/{novel}/ │
│  • 章节索引缓存：.chapter_index.json             │
│  • TXT 导出：第NNNN章_标题.txt                   │
└─────────────────────────────────────────────────┘
```

### 6.4 数据流总结

```
项目创建 → 前端 localStorage 创建项目条目 → 生成随机工作区 ID
自动保存 → useAutoSaveDraft Hook → 订阅 Zustand Store 变化 → 防抖 2s → 全量/增量保存到后端
章节保存 → localStorage 同步备份 + 后端异步保存（每章独立 JSON 文件）
启动加载 → Zustand persist 从 localStorage 恢复 → useAutoSaveDraft 从后端获取并合并
导出/导入 → .novelforge 格式（所有工作区 JSON 文件的 ZIP）
完结 → 删除 current_draft.json → "读取后销毁"消耗灵感
```

---

## 第七部分：技术债分析

### P0 — 紧急（安全 + 数据完整性）

| # | 问题 | 文件 | 影响 |
|---|------|------|------|
| 1 | **API 密钥明文存储在 .env 文件中** | `.env` (line 6) | 包含活跃 API 密钥 `tp-cczua9s7wglr...`。虽然 .env 在 .gitignore 中，但如果在文件已被追踪后才添加 gitignore 条目，密钥会留在 git 历史中。 |
| 2 | **CORS 允许所有来源** | [main.py](backend/api/main.py#L38) `allow_origins=["*"]` | 允许任何来源调用 API。对桌面应用风险较低，但如果后端在网络上运行，这是 CSRF 攻击的开放大门。 |
| 3 | **API 端点无认证** | [deps.py](backend/api/deps.py) | `X-Workspace-ID` 是唯一的"身份"机制。无 token、会话或密码验证。机器上的任何进程都可以用任意工作区 ID 调用任何端点，读取/修改/删除所有数据。 |
| 4 | **异常详情泄露给客户端** | [main.py](backend/api/main.py#L51) | 全局异常处理器直接在响应体中返回 `type(exc).__name__` 和 `str(exc)`。可能泄露内部路径、堆栈跟踪和实现细节。 |
| 5 | **工作区 ID 无输入消毒** | [deps.py](backend/api/deps.py#L30) | 工作区 ID 直接用于文件系统路径。无显式验证工作区 ID 不包含路径遍历字符如 `..`。 |

### P1 — 高优先级（代码质量 + 可维护性）

| # | 问题 | 文件 | 影响 |
|---|------|------|------|
| 6 | **`generation_service.py` 是 2984 行的上帝类** | [generation_service.py](backend/services/generation_service.py) | 单文件处理世界观生成、角色生成、剧情生成、章节生成（流式/非流式）、批量扩写、时间线提取、摘要生成、卷摘要、弧线管理、章节评审、伏笔检测、JSON 解析。应拆分为至少 5-6 个聚焦的服务类。 |
| 7 | **JSON 解析逻辑重复 5+ 次** | 多个文件 | 相同的"剥离 Markdown 代码块 → json.loads → 回退替换单引号 → 回退移除尾随逗号"模式在 5 个位置复制粘贴：`generation_service.py:2685-2749`、`chapter_reviewer.py:283-299`、`consistency_validator.py:125-141`、`foreshadowing_service.py:564-583`、`state_extraction_service.py:139-157`。每个副本有细微差异。应提取为单一共享工具函数。 |
| 8 | **SSE 流读取逻辑在前端重复 3 次** | [api.ts](frontend/src/services/api.ts) | 相同的 ~80 行 `try/finally` 块在 3 个函数中逐字重复：`generateBatchExpand()`、`fetchChapterStream()`、`fetchChapterFromOutlineStream()`。 |
| 9 | **静默吞没异常 (`except ... : pass`)** | 多个文件（12+ 处） | `draft_manager.py:79,104`、`storage_config.py:48,71,100`、`config.py:131-132,149-150`、`consistency_validator.py:134,160`、`chapter_reviewer.py:292,318`、`foreshadowing_matcher.py:47`、`foreshadowing_service.py:574`、`foreshadowing_lifecycle.py:220`、`state_extraction_service.py:149`、`generation_service.py:75,90,98,106,114`。使生产环境调试极其困难，因为错误无影无踪消失。 |
| 10 | **前端 `api.ts` 是 1464 行的单体文件** | [api.ts](frontend/src/services/api.ts) | 包含所有 API 调用（生成、存档、配置、灵感、伏笔等）在单个文件中。应按领域拆分。 |
| 11 | **`generationStore.ts` 是 860+ 行的 Zustand Store** | [generationStore.ts](frontend/src/stores/generationStore.ts) | 管理步骤导航、风格、世界观、角色、剧情、章节、时间线、卷、弧线、伏笔等在单个 store slice 中。应组合为多个更小的 store。 |
| 12 | **前端 `getProgressKey()` 逻辑重复** | [api.ts](frontend/src/services/api.ts#L51-L54) + [generationStore.ts](frontend/src/stores/generationStore.ts#L34-L37) | 两处独立实现计算相同的 localStorage key。 |

### P2 — 中优先级（代码异味 + 改进空间）

| # | 问题 | 文件 | 影响 |
|---|------|------|------|
| 13 | **硬编码 Redis URL** | [celery_worker.py](backend/celery_worker.py#L7-L8) | `broker="redis://localhost:6379/0"` 硬编码。应来自 settings 或环境变量。 |
| 14 | **硬编码服务器主机和端口** | [run_server.py](backend/run_server.py#L66) | `host='127.0.0.1'` 和 `port=8099` 硬编码在 `uvicorn.run()` 调用中。 |
| 15 | **硬编码 Token 估算系数** | [generation_service.py](backend/services/generation_service.py) 7 处 | 魔术数字 `2.5`（token/字符系数）和 `8192`（最小 max_tokens）在至少 7 个位置重复。应为类常量或设置。 |
| 16 | **硬编码章节截断阈值** | [generation_service.py](backend/services/generation_service.py#L1085) | `15000` 字符阈值和 `5000` 块大小是硬编码魔术数字。 |
| 17 | **前端硬编码模型列表** | [SettingsPage.tsx](frontend/src/pages/SettingsPage.tsx#L10-L16) | 可用 LLM 模型及其 API 基础 URL 在前端组件中硬编码。添加新模型需要前端重建。 |
| 18 | **Celery Worker 未使用** | [celery_worker.py](backend/celery_worker.py) | `include=[]` 为空（无任务模块注册），无其他文件导入 `celery_app`。`run_server.py` 不引用 Celery。看起来是早期架构的死代码。 |
| 19 | **`storage_driver.py` 抽象类仅有单一实现** | [storage_driver.py](backend/data/storage_driver.py) | 定义 9 方法抽象接口，但只有 `LocalJsonDriver` 实现。抽象层增加了复杂性但未提供多态收益。 |
| 20 | **函数内联 `import re`** | 多个文件（4 处） | `random_ideas_manager.py:199`、`consistency_validator.py:126`、`foreshadowing_service.py:564`、`state_extraction_service.py:139`。`re` 是标准库模块，应在文件顶部导入。表明这些函数是从其他模块复制粘贴的。 |
| 21 | **`print()` 代替 `logger`** | [run_server.py](backend/run_server.py#L41,55,57) | 启动消息使用 `print()` 而非其他地方使用的 `logging` 模块。 |
| 22 | **缺失类型提示** | 多个文件 | `smart_context.py:105` 的 `_get_ch_num` 无类型注解。`inspirations.py:30,60` 使用 `body: dict` 而非 Pydantic 模型。`archive.py:100` 使用 `body: dict` 无 schema 验证。 |
| 23 | **前端 `res.body!` 非空断言** | [api.ts](frontend/src/services/api.ts#L428,953,1063) | 使用非空断言。如果 `res.body` 为 null（如网络错误返回不透明响应），将抛出未处理运行时错误。 |
| 24 | **`fetchIdeas` 静默失败** | [api.ts](frontend/src/services/api.ts#L612-L631) | 任何错误返回 `{ ideas: [] }`，使调用者无法区分"无灵感存在"和"网络故障"。 |
| 25 | **`patch()` vs `post()` 错误处理不一致** | [api.ts](frontend/src/services/api.ts) | `post()` 将 fetch 包装在 try/catch 中并抛出描述性错误。`patch()` 没有 try/catch，网络错误以不同方式传播。 |
| 26 | **无 LLMClient 重试/退避逻辑** | [llm_client.py](engine/llm_client.py) | 无重试逻辑、无速率限制、无指数退避。LLM API 调用失败直接抛出异常。 |
| 27 | **前端状态是真相源** | 架构层面 | 时间线、卷摘要、小说摘要、弧线摘要由前端管理，每次 API 调用作为请求体字段传递。后端无服务端状态。这是有意设计但限制了后端自主性。 |
| 28 | **Mock 模式使用脆弱的关键词检测** | [llm_client.py](engine/llm_client.py) | Mock 模式通过检测组合 prompt+system_prompt 中的关键词返回上下文适当的 JSON。如果 Prompt 措辞变化，Mock 响应可能不匹配。 |

---

## 第八部分：未来扩展能力评估

### 8.1 State Center（状态中心）— 集中状态管理

| 维度 | 评估 |
|------|------|
| **当前支持** | ⚠️ 部分支持 |
| **已有基础** | `StorageDriver` 抽象接口（带工作区/小说标题隔离）、`CharacterRegistry` 和 `ForeshadowingService` 作为每小说有状态注册表（原子 JSON 持久化）、`draft_manager` 模块（load/save/merge）、每小说目录结构 |
| **关键差距** | 无统一状态聚合层；无内存缓存+失效（每次调用从磁盘读取）；无服务端会话管理；时间线/摘要由客户端管理而非服务端；无事件溯源或状态变更通知机制 |
| **需要变更** | 引入 `StateManager` 聚合所有每小说状态（draft, timeline, volume summaries, novel summary, character registry, foreshadowing, arc state）；将时间线/摘要从请求体参数迁移为服务端管理状态；为 `StorageDriver` 扩展新方法 |
| **难度** | 🟡 **中等**。每小说隔离模式和存储抽象已存在。主要工作是创建包装现有注册表的 `StateManager`，并将时间线/摘要管理从前端迁移到后端。 |

### 8.2 Event Engine（事件引擎）— 事件驱动架构

| 维度 | 评估 |
|------|------|
| **当前支持** | ❌ 不支持 |
| **已有基础** | Celery + Redis 脚手架（`celery_worker.py` 已配置 Redis broker，但 `include=[]` 为空）、`extract_chapter_metadata()` 方法已将时间线+伏笔+角色状态提取合并为单次 LLM 调用（天然事件处理器）、SSE 流式端点展示异步生成器模式、FastAPI 原生 async 支持 |
| **关键差距** | 无事件总线实现；无事件定义/schema；无处理器注册机制；章节后工作流仍由前端手动调用（独立 API 调用）；Celery 任务未实现 |
| **需要变更** | 定义事件分类：`ChapterGenerated`、`ChapterSaved`、`ForeshadowingDetected`、`ArcCompleted`、`VolumeCompleted`、`ConsistencyIssueFound` 等；实现进程内事件总线（asyncio 队列或轻量库如 blinder/pyee）或使用已脚手化的 Celery/Redis；将章节后工作流重构为事件驱动 |
| **难度** | 🟡 **中等**。Celery 脚手架存在，将变成事件处理器的服务已作为独立模块存在。主要工作是定义事件、连接总线、将生成流重构为发射事件而非依赖前端编排。 |

### 8.3 Director AI — AI 驱动的故事导演

| 维度 | 评估 |
|------|------|
| **当前支持** | ⚠️ 部分支持 |
| **已有基础** | `generate_arc_continuation()` — 自主弧线规划（基于全小说状态生成下一个故事弧）；`check_arc_resolution()` — 冲突解决检测；`ForeshadowingService.build_reminder_block()` — 智能伏笔管理；`ConsistencyValidator` — 情节漏洞/角色矛盾/时间线冲突检查；`ChapterReviewer` — 5 维度质量评分（弧线对齐、连续性、情节漏洞、角色一致性、过渡自然度）；`generate_chapter_metadata()` — 章节后状态提取 |
| **关键差距** | 无自主决策循环（当前前端驱动每一步）；无"导演会话"状态机；无跨章节张力/节奏曲线管理；当评审分数低时无自动修订/重新生成；无叙事目标追踪 |
| **需要变更** | 创建 `DirectorAgent` 服务自主编排完整章节生成管线：决定写什么→生成大纲→生成章节→评审→校验一致性→提取元数据→决定下一步；添加"导演会话"概念维护叙事目标、节奏策略、长期计划；添加决策层评估"应该继续、修订还是改变方向？" |
| **难度** | 🔴 **困难**。单个组件存在，但将它们编排为自主代理需要大量架构工作：会话管理器、决策循环、目标追踪、与事件引擎的集成。 |

### 8.4 Multi-Agent Collaboration（多 Agent 协作）

| 维度 | 评估 |
|------|------|
| **当前支持** | ❌ 不支持 |
| **已有基础** | `LLMClient` 支持每实例模型/密钥/URL 覆盖（构造函数注入）——不同 Agent 可使用不同模型；独立服务类代表不同"角色"（GenerationService=写手、ChapterReviewer=编辑、ConsistencyValidator=事实核查、StateExtractionService=分析师）；Celery + Redis 脚手架用于分布式任务执行；`PromptManager` 集中 Prompt，易于创建角色特定 Prompt 集；FastAPI async 支持并发操作 |
| **关键差距** | 无 Agent 抽象/接口；无 Agent 间通信协议；无共享状态/黑板；无 Agent 编排/协调器；不支持并行 Agent 执行；所有服务当前使用默认（全局）设置的 `LLMClient()` |
| **需要变更** | 定义 `Agent` 抽象：每个 Agent 有自己的 `LLMClient`（可能不同模型/端点）、自己的系统 Prompt、自己的角色、通信协议；实现消息传递或共享黑板机制；关键角色：Writer, Editor, Director, Fact-Checker, Planner；需要协调器/编排器管理 Agent 生命周期和消息路由 |
| **难度** | 🔴🔴 **非常困难**。这是最具架构侵入性的变更。需要新的 Agent 框架层、通信协议、共享状态机制和编排逻辑。现有服务分离提供了概念基础，但实际实现是重大系统重设计。 |

### 8.5 Auto Plot Planning（自动剧情规划）

| 维度 | 评估 |
|------|------|
| **当前支持** | ✅ 大部分支持 |
| **已有基础** | 完整的层级规划结构：Volume → StoryArc → ArcPhase → ChapterOutline；`generate_plot()` 生成卷级结构（含章节分配算法）；`generate_arcs_for_volume()` 生成弧线级结构（含阶段里程碑）；`generate_chapter_outline()` 生成章节级子场景大纲；`generate_chapter_from_outline()` 将大纲扩写为全文；`generate_arc_continuation()` 自动规划下一弧线；`check_arc_resolution()` 检测弧线冲突是否解决；`generate_batch_outlines()` / `generate_batch_from_outlines()` 批量规划和写作；`_split_oversized_volumes()` 自动卷分割；层级记忆（章节摘要→卷摘要→小说摘要）；伏笔生命周期管理（含 target_volume/target_arc/target_milestone）；`tension_level` 在 ChapterOutlineItem 和 TimelineEntry 上追踪 |
| **关键差距** | 规划管线非自主（每步需要独立前端 API 调用）；无节奏曲线定义和执行（`tension_level` 存在但无系统强制执行期望曲线）；无自适应重规划（评审分数低或一致性问题时自动调整计划）；无规划目标系统 |
| **需要变更** | 使规划管线自主：串联 plot→arcs→chapter outlines→chapters 无需手动干预；添加节奏曲线管理；添加自适应重规划；添加规划目标系统（如"未来 10 章构建张力"、"在第 N 章解决伏笔 X"） |
| **难度** | 🟢 **简单到中等**。规划基础设施 80%+ 完成。主要差距是使其自主（串联现有调用）和添加节奏/目标管理。这是最接近生产就绪的功能。 |

### 8.6 扩展能力总结

| 功能 | 当前支持 | 难度 | 关键差距 |
|------|----------|------|----------|
| **State Center** | ⚠️ 部分 | 🟡 中等 | 统一状态存储；迁移时间线/摘要到后端 |
| **Event Engine** | ❌ 无 | 🟡 中等 | 事件总线 + 处理器连接；Celery 任务 |
| **Director AI** | ⚠️ 部分 | 🔴 困难 | 自主决策循环；会话状态机 |
| **Multi-Agent** | ❌ 无 | 🔴🔴 非常困难 | Agent 抽象；通信协议；编排 |
| **Auto Plot Planning** | ✅ 大部分 | 🟢 简单/中等 | 自主管线串联；节奏曲线管理 |

### 8.7 推荐实施顺序

1. **Auto Plot Planning** — 最低成本、最高即时价值，主要是连接现有组件
2. **State Center** — 所有其他功能的基础；解锁后端自主性
3. **Event Engine** — 状态中心之后的自然下一步；解耦章节后工作流
4. **Director AI** — 依赖状态中心 + 事件引擎；基于现有评审/一致性/规划
5. **Multi-Agent** — 最具侵入性；应在单 Agent 管线成熟并验证后再实施

---

## 附录 A：项目技术栈

| 层 | 技术 |
|---|---|
| 桌面壳 | Tauri 2 (Rust) |
| 前端框架 | React 18 + TypeScript 5 |
| 构建工具 | Vite 6 |
| UI 框架 | Tailwind CSS 3 |
| 状态管理 | Zustand 4 + localStorage 持久化 |
| 路由 | react-router-dom 7 |
| 虚拟滚动 | @tanstack/react-virtual |
| 后端框架 | FastAPI + uvicorn |
| 数据验证 | Pydantic 2 |
| LLM 客户端 | openai (AsyncOpenAI) |
| 异步任务 | Celery + Redis（脚手化，未使用） |
| 向量搜索 | ChromaDB（可选） |
| 中文分词 | jieba（可选） |
| 打包 | PyInstaller（后端） |

## 附录 B：关键配置

| 配置项 | 值 | 来源 |
|--------|-----|------|
| LLM 模型 | mimo-v2.5-pro | .env |
| LLM API 基础 URL | token-plan-cn.xiaomimimo.com | .env |
| 上下文窗口 | 1,000,000 Token | settings.py |
| 最大输出 Token | 32,000 | settings.py |
| 超时 | 120s | .env |
| 后端端口 | 8099 | run_server.py |
| 存储根目录 | ~/Documents/NovelForge/workspaces | storage_config.py |
| 每字符 Token 估算 | 中文 0.6，其他 0.3 | token_budget.py |
| Token/字符系数 | 2.5（生成时） | generation_service.py |

## 附录 C：伏笔系统状态机

```
                    ┌──────────┐
                    │   open   │ ← 初始状态
                    └────┬─────┘
                         │
              ┌──────────┼──────────┐
              ▼          │          ▼
        ┌──────────┐    │    ┌───────────┐
        │  hinted  │    │    │ abandoned │ ← 终态
        └────┬─────┘    │    └───────────┘
             │          │
             ▼          │
        ┌──────────┐    │
        │ partial  │    │
        └────┬─────┘    │
             │          │
             ▼          ▼
        ┌──────────────────┐
        │    resolved      │ ← 终态
        └──────────────────┘

进度映射：open=0%, hinted=20%, partial=50%, resolved=100%
```

## 附录 D：3 层缓存 Prompt 架构

```
┌─────────────────────────────────────────────────────────┐
│ Layer 1: Stable System Prompt (会话内不变)                │
│ • 基础角色指令                                            │
│ • 风格块                                                │
│ → 最大化 LLM API Prompt 缓存命中率                       │
├─────────────────────────────────────────────────────────┤
│ Layer 2: Stable Context Prompt (结构稳定，内容变化)        │
│ • 世界观上下文                                            │
│ • 角色上下文                                             │
│ • 剧情上下文                                             │
│ → 相同 key 结构，即使内容因章节而异                        │
├─────────────────────────────────────────────────────────┤
│ Layer 3: Dynamic Task Prompt (每章不同)                   │
│ • 层级记忆注入                                            │
│ • 节奏控制                                               │
│ • 章节特定指令                                            │
│ → 包含所有变化的部分                                       │
└─────────────────────────────────────────────────────────┘
```

---

## 第九部分：深度代码质量分析

### 9.1 函数级复杂度热点

以下函数因行数过多、逻辑复杂度高而成为重构优先目标：

| 函数 | 文件 | 行数 | 复杂度来源 |
|------|------|------|------------|
| `GenerationService.generate_chapter()` | generation_service.py | ~270 行 | 包含上下文构建、Prompt 组装、LLM 调用、JSON 解析、回退策略的完整流程 |
| `GenerationService.generate_chapter_stream()` | generation_service.py | ~250 行 | 与非流式版本高度重复，仅 LLM 调用方式不同 |
| `GenerationService.generate_plot()` | generation_service.py | ~150 行 | 卷级结构生成含章节分配算法、卷分割逻辑 |
| `GenerationService._extract_json()` | generation_service.py | ~65 行 | 多级 JSON 提取回退链（正则→markdown 剥离→单引号替换→尾随逗号移除） |
| `PromptManager._build_pacing_control_block()` | prompt_manager.py | ~120 行 | 弧线感知节奏控制含阶段里程碑、进度阈值、情绪曲线、张力分析 |
| `PromptManager._build_hierarchical_memory_block()` | prompt_manager.py | ~100 行 | 4 级记忆系统组装含 Token 预算感知 |
| `ChapterStep.tsx` 组件 | ChapterStep.tsx | ~1765 行 | 单组件包含 3 种生成模式、大纲编辑、流式渲染、批量操作、评审面板 |

### 9.2 代码重复度量化

| 重复模式 | 出现次数 | 涉及文件 | 影响度 |
|----------|----------|----------|--------|
| `_parse_json()` JSON 解析 | 5 | generation_service.py, chapter_reviewer.py, consistency_validator.py, foreshadowing_service.py, state_extraction_service.py | 🔴 高 — 已出现行为分歧 |
| SSE 流读取循环 | 3 | api.ts (generateBatchExpand, fetchChapterStream, fetchChapterFromOutlineStream) | 🟡 中 — 维护成本高 |
| `getProgressKey()` 计算 | 2 | api.ts, generationStore.ts | 🟢 低 — 但可能导致不一致 |
| `import re` 内联导入 | 4 | random_ideas_manager.py, consistency_validator.py, foreshadowing_service.py, state_extraction_service.py | 🟢 低 — 代码异味 |
| Token 估算系数 `2.5` | 7 | generation_service.py (多处) | 🟡 中 — 修改需同步多处 |

### 9.3 前端组件层次分析

```
App.tsx
├── DesktopLayout.tsx (壳)
│   ├── TitleBar.tsx (标题栏)
│   ├── Sidebar.tsx (导航)
│   └── <Outlet> (页面内容)
│       ├── OverviewPage.tsx
│       ├── Workbench.tsx
│       │   └── useAutoSaveDraft.ts (自动保存)
│       │   └── 步骤组件：
│       │       ├── StyleStep.tsx
│       │       ├── WorldStep.tsx
│       │       ├── CharacterStep.tsx
│       │       ├── PlotStep.tsx
│       │       └── ChapterStep.tsx ← 最复杂组件
│       │           ├── ChaptersReviewPanel.tsx
│       │           └── TimelinePanel.tsx
│       ├── LibraryPage.tsx
│       ├── SettingsPage.tsx
│       ├── ForeshadowingPage.tsx
│       │   └── ForeshadowingPanel.tsx
│       └── ArcContinuationPage.tsx
```

**问题**：`ChapterStep.tsx`（1765 行）承担了过多职责——3 种生成模式、大纲编辑、流式渲染、批量操作、评审集成、时间线管理。应拆分为至少 3-4 个子组件。

---

## 第十部分：性能与可扩展性分析

### 10.1 LLM 调用链路性能

| 操作 | LLM 调用次数 | 估算延迟 | 瓶颈 |
|------|-------------|----------|------|
| 单章生成（快速模式） | 1 | 30-120s | LLM 生成 |
| 单章生成（大纲+扩写） | 2 | 60-240s | 两次串行 LLM 调用 |
| 章节保存+元数据提取 | 1（后台） | 30-60s | 后台 LLM 提取 |
| 批量生成 N 章（大纲+扩写） | 2N | 60N-240N s | 串行 LLM 调用 |
| 卷摘要生成 | 1 | 30-60s | LLM 生成 |
| 小说摘要生成 | 1 | 30-60s | LLM 生成 |
| 弧线续写 | 1 | 30-60s | LLM 生成 |
| 完整章节生命周期（生成+保存+提取+评审） | 3 | 90-360s | 3 次串行 LLM 调用 |

**关键瓶颈**：所有 LLM 调用均为串行。批量生成 N 章大纲再扩写 N 章需要 2N 次串行调用，无并行化。

### 10.2 存储性能

| 操作 | I/O 模式 | 潜在问题 |
|------|----------|----------|
| 加载草稿 | 单次大文件读取 | `current_draft.json` 随章节增多而增大 |
| 保存章节 | 原子写入（tmp+rename） | 安全，但每次写入触发索引更新 |
| 加载角色注册表 | 单次 JSON 读取 | 每次 API 调用重新从磁盘读取，无缓存 |
| 加载伏笔数据 | 单次 JSON 读取 | 同上，无缓存 |
| 章节索引缓存 | `.chapter_index.json` | 已实现，避免遍历目录 |
| 元数据缓存 | `metadata_cache_{N}.json` | 每章独立文件，避免重复 LLM 调用 |

**关键问题**：无内存缓存层。每次 API 调用都从磁盘重新读取 character_registry.json、foreshadowing.json 等文件。对于频繁调用的场景（如连续生成多章），这会产生大量不必要的磁盘 I/O。

### 10.3 前端状态管理性能

| 问题 | 影响 | 严重度 |
|------|------|--------|
| Zustand Store 持久化到 localStorage | 每次状态变更触发 JSON 序列化 | 🟡 中 |
| `partialize` 函数剥离章节内容 | 已优化，防止 localStorage 溢出 | ✅ 已处理 |
| 时间线摘要截断到 500 字符 | 已优化，防止大数据量溢出 | ✅ 已处理 |
| 卷摘要截断到 120 字符 | 已优化 | ✅ 已处理 |
| 章节内容同步备份到 localStorage | fire-and-forget，不影响主线程 | ✅ 已处理 |
| 自动保存防抖 2s | 合理间隔，避免频繁请求 | ✅ 已处理 |

### 10.4 可扩展性瓶颈

| 瓶颈 | 当前限制 | 影响场景 |
|------|----------|----------|
| 单文件 JSON 存储 | `current_draft.json` 随小说规模线性增长 | 百万字小说（500+ 章）加载变慢 |
| 无数据库索引 | 查询角色、伏笔需全量加载 JSON | 大量角色/伏笔时查询效率低 |
| 前端为真相源 | 时间线/摘要每次请求传输 | 长时间线（1000+ 条目）请求体膨胀 |
| 串行 LLM 调用 | 无并行化 | 批量操作耗时线性增长 |
| 无连接池 | 每次 LLM 调用创建新连接 | 高并发场景连接开销 |

---

## 第十一部分：安全深度审计

### 11.1 攻击面分析

```
┌─────────────────────────────────────────────────────────────┐
│                    攻击面拓扑                                 │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────┐     HTTP      ┌──────────┐     OpenAI API    │
│  │ Frontend │ ─────────────→ │ Backend  │ ─────────────→   │
│  │ (Tauri)  │  localhost     │ (FastAPI)│  外部 LLM 服务    │
│  └──────────┘  :8099        └──────────┘                   │
│       │              │             │                        │
│       │              │             ├── 文件系统读写           │
│       │              │             ├── JSON 持久化           │
│       │              │             └── 角色/伏笔注册表        │
│       │              │                                      │
│       │              ├── CORS: * (允许所有来源)               │
│       │              ├── 无认证                              │
│       │              └── 异常详情泄露                         │
│       │                                                     │
│       ├── localStorage (明文存储项目数据)                     │
│       └── Tauri IPC (本地权限)                               │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 11.2 安全风险矩阵

| 风险 | 严重度 | 可能性 | 影响 | 缓解措施 |
|------|--------|--------|------|----------|
| API 密钥泄露 | 🔴 高 | 中 | LLM 服务被盗用，产生费用 | 使用系统密钥链、环境变量注入 |
| 路径遍历攻击 | 🔴 高 | 低 | 读取/写入任意文件 | 输入验证、路径规范化 |
| CORS 滥用 | 🟡 中 | 低 | 跨站请求伪造 | 限制为 localhost |
| 异常信息泄露 | 🟡 中 | 中 | 暴露内部实现细节 | 自定义错误处理、日志分离 |
| 无认证访问 | 🟡 中 | 中 | 数据篡改/删除 | 添加本地 token 或密码保护 |
| localStorage 明文 | 🟢 低 | — | 本地数据泄露 | 桌面应用风险较低 |
| LLM Prompt 注入 | 🟡 中 | 低 | 生成恶意内容 | Prompt 消毒、输出过滤 |

### 11.3 依赖安全

| 依赖 | 版本约束 | 已知漏洞 | 建议 |
|------|----------|----------|------|
| fastapi | >=0.100.0 | 无已知 | 保持更新 |
| uvicorn | >=0.20.0 | 无已知 | 保持更新 |
| pydantic | >=2.0.0 | 无已知 | 保持更新 |
| openai | >=1.0.0 | 无已知 | 保持更新 |
| httpx | >=0.24.0 | 无已知 | 保持更新 |
| celery | 列出但未使用 | — | 移除或激活 |
| redis | 列出但未使用 | — | 移除或激活 |
| sqlalchemy | 列出但未使用 | — | 移除（无数据库） |
| alembic | 列出但未使用 | — | 移除（无数据库） |
| anthropic | 列出但未使用 | — | 移除或集成 |

**问题**：`requirements.txt` 和 `pyproject.toml` 列出了 `celery`、`redis`、`sqlalchemy`、`alembic`、`anthropic` 等未使用的依赖。这增加了攻击面和安装体积。

---

## 第十二部分：测试覆盖分析

### 12.1 测试现状

| 模块 | 测试文件 | 测试数量 | 覆盖率 |
|------|----------|----------|--------|
| ForeshadowingRepository | test_foreshadowing_repository.py | — | ✅ 有测试 |
| ForeshadowingMatcher | test_foreshadowing_matcher.py | — | ✅ 有测试 |
| ForeshadowingLifecycle | test_foreshadowing_lifecycle.py | — | ✅ 有测试 |
| ForeshadowingContextBuilder | test_foreshadowing_context_builder.py | — | ✅ 有测试 |
| ForeshadowingSync | test_foreshadowing_sync.py | — | ✅ 有测试 |
| ForeshadowingValidator | test_foreshadowing_validator.py | — | ✅ 有测试 |
| ForeshadowingIntegration | test_foreshadowing_integration.py | — | ✅ 有测试 |
| GenerationService | — | — | ❌ 无测试 |
| LLMClient | — | — | ❌ 无测试 |
| PromptManager | — | — | ❌ 无测试 |
| CharacterRegistry | — | — | ❌ 无测试 |
| SmartContext | — | — | ❌ 无测试 |
| StateExtractionService | — | — | ❌ 无测试 |
| ChapterReviewer | — | — | ❌ 无测试 |
| ConsistencyValidator | — | — | ❌ 无测试 |
| TokenBudget | — | — | ❌ 无测试 |
| 前端组件 | — | — | ❌ 无测试 |
| API 路由 | — | — | ❌ 无测试 |

**测试覆盖率估算**：仅伏笔系统（7 个子模块）有测试。核心服务（GenerationService、LLMClient、PromptManager）、数据层（CharacterRegistry、DraftManager）、前端组件和 API 路由均无测试。**整体测试覆盖率估计 < 15%**。

### 12.2 测试缺口优先级

| 优先级 | 缺失测试 | 理由 |
|--------|----------|------|
| P0 | GenerationService 单元测试 | 核心业务逻辑，2984 行无任何测试 |
| P0 | LLMClient 集成测试 | 外部依赖交互，需要 Mock 验证 |
| P0 | API 路由端到端测试 | 关键用户路径未验证 |
| P1 | PromptManager 单元测试 | 2771 行 Prompt 构建逻辑无验证 |
| P1 | CharacterRegistry 单元测试 | 状态追踪核心，数据完整性关键 |
| P1 | TokenBudget 单元测试 | Token 管理逻辑，错误影响 Prompt 组装 |
| P2 | 前端组件测试 | UI 交互逻辑 |
| P2 | 前端 Store 测试 | 状态管理正确性 |

---

## 第十三部分：架构模式评估

### 13.1 当前架构模式

```
┌─────────────────────────────────────────────────────────────┐
│                    架构分层图                                 │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Presentation Layer (前端)                             │   │
│  │ React + Zustand + localStorage                       │   │
│  │ • 5 步向导 UI                                        │   │
│  │ • 状态持久化到 localStorage                          │   │
│  │ • 自动保存 Hook                                      │   │
│  └──────────────────────┬──────────────────────────────┘   │
│                         │ HTTP REST / SSE                   │
│  ┌──────────────────────▼──────────────────────────────┐   │
│  │ API Layer (路由)                                      │   │
│  │ FastAPI Routes + Pydantic Validation                 │   │
│  │ • generation.py (生成端点)                            │   │
│  │ • archive.py (持久化端点)                             │   │
│  │ • config.py (配置端点)                                │   │
│  │ • deps.py (依赖注入)                                  │   │
│  └──────────────────────┬──────────────────────────────┘   │
│                         │                                   │
│  ┌──────────────────────▼──────────────────────────────┐   │
│  │ Service Layer (业务逻辑)                              │   │
│  │ GenerationService (上帝类) + 辅助服务                  │   │
│  │ • 编排 PromptManager + LLMClient                     │   │
│  │ • 章节评审、一致性校验、状态提取                       │   │
│  │ • 伏笔系统（7 个子模块）                              │   │
│  └──────────────────────┬──────────────────────────────┘   │
│                         │                                   │
│  ┌──────────────────────▼──────────────────────────────┐   │
│  │ Engine Layer (AI 引擎)                                │   │
│  │ PromptManager + LLMClient + TokenBudget              │   │
│  │ • 集中 Prompt 管理                                    │   │
│  │ • LLM API 通信                                       │   │
│  │ • Token 预算控制                                      │   │
│  └──────────────────────┬──────────────────────────────┘   │
│                         │                                   │
│  ┌──────────────────────▼──────────────────────────────┐   │
│  │ Data Layer (数据持久化)                               │   │
│  │ StorageDriver (抽象) → LocalJsonDriver (实现)        │   │
│  │ • 原子 JSON 写入                                     │   │
│  │ • 角色注册表、伏笔服务、草稿管理                       │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Shared Layer (共享)                                   │   │
│  │ Pydantic Schemas (shared/schemas.py)                 │   │
│  │ • 前后端数据模型单一事实源                             │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 13.2 架构优劣势

| 优势 | 劣势 |
|------|------|
| 清晰的分层架构（API→Service→Engine→Data） | GenerationService 上帝类（2984 行） |
| 集中 Prompt 管理（单一事实源） | 前端是真相源（时间线/摘要由前端管理） |
| 抽象存储驱动（可扩展） | 无内存缓存层（每次从磁盘读取） |
| 原子写入（防数据损坏） | 无事件驱动（前端手动编排工作流） |
| 共享 Pydantic 模型（类型安全） | 串行 LLM 调用（无并行化） |
| 伏笔系统模块化（7 个子模块） | 测试覆盖率极低（< 15%） |
| 3 层缓存 Prompt 架构（优化 API 缓存） | 无重试/退避机制 |
| 工作区隔离（多项目支持） | 无数据库（JSON 文件扩展性有限） |

### 13.3 设计模式使用

| 模式 | 使用位置 | 评价 |
|------|----------|------|
| **Repository** | ForeshadowingRepository | ✅ 良好 — 清晰的数据访问抽象 |
| **State Machine** | ForeshadowingLifecycleManager | ✅ 良好 — 明确的状态转换 |
| **Strategy** | StorageDriver 接口 | ✅ 良好 — 可替换存储实现 |
| **Singleton** | GenerationService 实例 | ⚠️ 可接受 — 但限制了测试和并发 |
| **Observer** | useAutoSaveDraft Hook | ✅ 良好 — 响应式自动保存 |
| **Facade** | GenerationService | ❌ 过度 — 2984 行门面过于庞大 |
| **Template Method** | PromptManager 构建方法 | ✅ 良好 — 统一的 Prompt 组装模式 |
| **Factory** | get_character_registry() | ✅ 良好 — 延迟初始化 |

---

## 第十四部分：改进建议路线图

### 14.1 短期（1-2 周）— 快速修复

| 任务 | 优先级 | 预估工时 | 影响 |
|------|--------|----------|------|
| 提取 `_parse_json()` 为共享工具函数 | P1 | 2h | 消除 5 处重复，统一行为 |
| 添加异常日志替代 `except: pass` | P1 | 4h | 可观测性大幅提升 |
| 修复 CORS 为 localhost only | P0 | 0.5h | 安全性提升 |
| 移除未使用的依赖 | P2 | 1h | 减少攻击面和安装体积 |
| 添加 `re` 顶层导入 | P2 | 0.5h | 代码规范 |
| 为 API 端点添加输入消毒 | P0 | 2h | 防止路径遍历 |

### 14.2 中期（1-2 月）— 架构改进

| 任务 | 优先级 | 预估工时 | 影响 |
|------|--------|----------|------|
| 拆分 GenerationService 为 5-6 个服务 | P1 | 16h | 可维护性大幅提升 |
| 拆分前端 api.ts 为领域模块 | P1 | 8h | 可维护性提升 |
| 添加内存缓存层（角色注册表、伏笔） | P1 | 8h | 性能提升 |
| 为 GenerationService 添加单元测试 | P0 | 16h | 质量保障 |
| 为 LLMClient 添加重试/退避 | P1 | 4h | 可靠性提升 |
| 实现 `_parse_json()` 共享工具 | P1 | 2h | 代码统一 |
| 添加 API 认证机制 | P0 | 8h | 安全性提升 |

### 14.3 长期（3-6 月）— 功能扩展

| 任务 | 优先级 | 预估工时 | 影响 |
|------|--------|----------|------|
| 实现 Auto Plot Planning 自主管线 | — | 40h | 用户体验质变 |
| 实现 State Center（统一状态管理） | — | 40h | 架构基础升级 |
| 实现 Event Engine（事件驱动） | — | 60h | 解耦后端自主性 |
| 实现 Director AI（自主决策） | — | 80h | 智能化质变 |
| 添加 SQLite 数据库 | — | 60h | 扩展性提升 |
| 前端组件测试覆盖 | — | 40h | 质量保障 |

---

## 第十五部分：项目健康度评分

### 15.1 综合评分

| 维度 | 分数 (1-10) | 说明 |
|------|-------------|------|
| **架构设计** | 7/10 | 分层清晰，但存在上帝类和前端真相源问题 |
| **代码质量** | 5/10 | 大量重复代码、静默异常处理、缺失类型提示 |
| **测试覆盖** | 2/10 | 仅伏笔系统有测试，核心模块无测试 |
| **安全性** | 4/10 | 无认证、CORS 全开、异常泄露、密钥明文 |
| **性能** | 6/10 | 无缓存层、串行 LLM 调用，但原子写入和索引缓存已优化 |
| **可扩展性** | 5/10 | JSON 文件存储限制扩展，但架构分层支持升级 |
| **文档** | 7/10 | 有领域术语表、Agent 规范、UI 流程文档 |
| **功能完整度** | 8/10 | 核心功能（生成、评审、伏笔、记忆）均已实现 |
| **总体** | **5.5/10** | 功能强大但工程质量需提升 |

### 15.2 项目成熟度评估

```
项目成熟度阶段：████████░░ 80% — MVP 完成，生产就绪前需加固

✅ 已完成：
  • 核心生成管线（世界观→角色→剧情→章节）
  • 层级记忆系统（小说→弧线→卷→章节）
  • 伏笔系统（检测→追踪→提醒→验证）
  • 章节评审（5 维度评分）
  • 一致性校验
  • 角色状态追踪
  • 批量生成
  • 流式输出
  • 多项目管理
  • 数据导出/导入

⚠️ 需加固：
  • 测试覆盖率
  • 安全机制
  • 错误处理
  • 性能优化
  • 代码重构

❌ 待实现：
  • 数据库存储
  • 事件驱动
  • Director AI
  • 多 Agent 协作
  • 自动剧情规划
```

---

## 附录 E：API 端点清单

### 生成端点 (`/api/generate`)

| 方法 | 路径 | 功能 | 流式 |
|------|------|------|------|
| POST | `/world` | 世界观生成 | ❌ |
| POST | `/character` | 单角色生成 | ❌ |
| POST | `/batch-characters` | 批量角色生成 | ❌ |
| POST | `/extra-character` | 追加角色生成 | ❌ |
| POST | `/plot` | 剧情大纲生成 | ❌ |
| POST | `/arcs-for-volume` | 卷内弧线生成 | ❌ |
| POST | `/chapter_outline` | 章节大纲生成 | ❌ |
| POST | `/chapter_from_outline` | 从大纲生成章节 | ❌ |
| POST | `/chapter_from_outline/stream` | 从大纲流式生成章节 | ✅ |
| POST | `/chapter` | 直接生成章节 | ❌ |
| POST | `/chapter/stream` | 流式生成章节 | ✅ |
| POST | `/batch-outlines` | 批量大纲生成 | ❌ |
| POST | `/batch-expand` | 批量扩写 | ✅ |
| POST | `/timeline_update` | 时间线更新 | ❌ |
| POST | `/volume_summary` | 卷摘要生成 | ❌ |
| POST | `/novel_summary` | 小说摘要生成 | ❌ |
| POST | `/arc_summary` | 弧线摘要生成 | ❌ |
| POST | `/arc_continuation` | 弧线续写 | ❌ |
| POST | `/arc_resolution_check` | 弧线解决检查 | ❌ |
| POST | `/split-volume` | 卷分割 | ❌ |
| POST | `/chapter_review` | 章节评审 | ❌ |
| POST | `/novel_title` | 小说标题生成 | ❌ |
| POST | `/book_description` | 书籍描述生成 | ❌ |
| POST | `/story_outline_idea` | 故事大纲灵感 | ❌ |
| POST | `/random_idea` | 随机灵感 | ❌ |
| POST | `/random_idea_full` | 完整随机灵感 | ❌ |
| POST | `/foreshadowing/detect` | 伏笔检测 | ❌ |
| POST | `/foreshadowing/recommend` | 伏笔推荐 | ❌ |

### 存档端点 (`/api/archive`)

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/load` | 加载草稿 |
| POST | `/save` | 保存草稿（全量） |
| PATCH | `/save` | 保存草稿（增量） |
| DELETE | `/delete` | 删除草稿 |
| POST | `/chapter/{N}` | 保存章节 |
| GET | `/chapter/{N}` | 加载章节 |
| DELETE | `/chapter/{N}` | 删除章节 |
| GET | `/chapter/{N}/metadata` | 获取章节元数据 |
| POST | `/chapter/{N}/export-txt` | 导出章节为 TXT |
| GET | `/chapters` | 列出所有章节 |
| GET | `/character-registry` | 获取角色注册表 |
| GET | `/foreshadowing-registry` | 获取伏笔注册表 |
| GET | `/consistency-log` | 获取一致性日志 |
| POST | `/rebuild-registries` | 重建注册表 |

### 配置端点 (`/api/config`)

| 方法 | 路径 | 功能 |
|------|------|------|
| GET | `/llm` | 获取 LLM 配置 |
| POST | `/llm` | 更新 LLM 配置 |
| GET | `/storage` | 获取存储路径 |
| POST | `/storage` | 更新存储路径 |
| GET | `/workspaces` | 列出工作区 |

---

## 第十六部分：代码级深度分析

### 16.1 核心函数签名与依赖图

#### GenerationService 关键方法签名

```python
# generation_service.py — 核心方法签名

class GenerationService:
    def __init__(self, llm: LLMClient = None, pm: PromptManager = None):
        self._llm = llm or LLMClient()
        self._pm = pm or PromptManager()
        self._world_ctx_cache = None
        self._chars_ctx_cache = None
        self._world_ctx_hash = None
        self._chars_ctx_hash = None

    # === 世界观 ===
    async def generate_world(self, prompt: str, genre: str) -> WorldSetting:
        """从用户提示生成世界观设定"""

    # === 角色 ===
    async def generate_character(self, world_setting: WorldSetting,
                                  prompt: str, existing: list) -> Character:
        """生成单个角色"""

    async def generate_batch_characters(self, world_setting: WorldSetting,
                                         prompt: str, count: int) -> list[Character]:
        """批量生成角色"""

    # === 剧情 ===
    async def generate_plot(self, world_setting: WorldSetting,
                             characters: list[Character],
                             prompt: str, style: StyleProfile,
                             target_total_chapters: int) -> PlotOutline:
        """生成剧情大纲（含卷/弧线结构）"""

    async def generate_arcs_for_volume(self, volume: Volume,
                                        world_setting: WorldSetting,
                                        characters: list[Character],
                                        global_outline: str) -> list[StoryArc]:
        """为指定卷生成弧线"""

    # === 章节 ===
    async def generate_chapter_outline(self, ...) -> ChapterOutline:
        """生成章节大纲"""

    async def generate_chapter(self, ...) -> Chapter:
        """非流式生成章节"""

    async def generate_chapter_stream(self, ...) -> AsyncGenerator:
        """流式生成章节"""

    async def generate_chapter_from_outline(self, ...) -> Chapter:
        """从大纲非流式生成章节"""

    async def generate_chapter_from_outline_stream(self, ...) -> AsyncGenerator:
        """从大纲流式生成章节"""

    # === 摘要与记忆 ===
    async def generate_volume_summary(self, ...) -> VolumeSummary:
        """生成卷摘要"""

    async def generate_novel_summary(self, ...) -> NovelSummary:
        """生成小说摘要"""

    async def generate_arc_summary(self, ...) -> ArcSummary:
        """生成弧线摘要"""

    async def generate_structured_prev_summary(self, ...) -> dict:
        """生成结构化前情摘要"""

    # === 元数据提取 ===
    async def extract_chapter_metadata(self, chapter_content: str,
                                         chapter_number: int,
                                         world_setting: WorldSetting,
                                         characters: list,
                                         character_states_context: str,
                                         foreshadowing_context: str) -> dict:
        """统一提取章节元数据（时间线+摘要+伏笔+角色状态）"""

    # === 弧线管理 ===
    async def generate_arc_continuation(self, ...) -> dict:
        """弧线续写"""

    async def check_arc_resolution(self, ...) -> dict:
        """检查弧线解决状态"""

    # === 上下文缓存 ===
    def get_world_context(self, world_setting: WorldSetting) -> str:
        """获取世界观上下文（带哈希缓存）"""

    def get_characters_context(self, characters: list[Character]) -> str:
        """获取角色上下文（带哈希缓存）"""
```

#### 模块依赖关系图

```
┌─────────────────────────────────────────────────────────────────┐
│                      模块依赖关系图                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  frontend/src/services/api.ts                                   │
│       │                                                         │
│       ▼                                                         │
│  backend/api/routes/generation.py                               │
│       │                                                         │
│       ├──→ backend/api/deps.py (依赖注入)                        │
│       │       ├──→ backend/data/character_registry.py            │
│       │       ├──→ backend/services/foreshadowing_service.py     │
│       │       └──→ backend/services/smart_context.py             │
│       │                                                         │
│       ▼                                                         │
│  backend/services/generation_service.py ←────────────────────┐  │
│       │                                                      │  │
│       ├──→ engine/prompt_manager.py                          │  │
│       │       ├──→ shared/schemas.py (所有数据模型)            │  │
│       │       └──→ engine/token_budget.py                    │  │
│       │                                                      │  │
│       ├──→ engine/llm_client.py                              │  │
│       │       └──→ backend/config/settings.py                │  │
│       │                                                      │  │
│       ├──→ engine/token_budget.py                            │  │
│       │                                                      │  │
│       └──→ shared/schemas.py                                 │  │
│                                                              │  │
│  backend/services/foreshadowing_service.py ──────────────────┤  │
│       ├──→ backend/services/foreshadowing_repository.py       │  │
│       ├──→ backend/services/foreshadowing_matcher.py          │  │
│       ├──→ backend/services/foreshadowing_lifecycle.py        │  │
│       ├──→ backend/services/foreshadowing_context_builder.py  │  │
│       ├──→ backend/services/foreshadowing_sync.py             │  │
│       └──→ backend/services/foreshadowing_validator.py        │  │
│                                                              │  │
│  backend/services/chapter_reviewer.py ───────────────────────┤  │
│  backend/services/consistency_validator.py ──────────────────┤  │
│  backend/services/state_extraction_service.py ───────────────┘  │
│                                                                 │
│  backend/data/storage_driver.py                                 │
│       └──→ backend/data/local_json_driver.py                    │
│                                                                 │
│  backend/data/draft_manager.py                                  │
│       └──→ backend/data/local_json_driver.py                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 16.2 JSON 解析回退链详解

`GenerationService._extract_json()` 实现了 5 级 JSON 提取回退链，这是项目中最复杂的工具函数之一：

```python
# generation_service.py — _extract_json() 回退链

def _extract_json(self, text: str) -> dict:
    """
    5 级 JSON 提取回退链：
    1. 直接 json.loads(text)
    2. 正则提取 ```json ... ``` 代码块
    3. 正则提取 { ... } 或 [ ... ] 边界
    4. 替换单引号为双引号后重试
    5. 移除尾随逗号后重试
    """
    # Level 1: 直接解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Level 2: 提取 markdown 代码块
    match = re.search(r'```(?:json)?\s*([\s\S]*?)```', text)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Level 3: 提取 JSON 对象/数组边界
    match = re.search(r'(\{[\s\S]*\}|\[[\s\S]*\])', text)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Level 4: 替换单引号
    try:
        return json.loads(text.replace("'", '"'))
    except json.JSONDecodeError:
        pass

    # Level 5: 移除尾随逗号
    cleaned = re.sub(r',\s*([\]}])', r'\1', text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        raise ValueError(f"无法从 LLM 输出中提取 JSON: {text[:200]}...")
```

**问题**：此函数在 5 个文件中有 5 个略有不同的副本，行为已出现分歧。

### 16.3 3 层缓存 Prompt 架构实现细节

```python
# prompt_manager.py — 3 层缓存架构

# Layer 1: 稳定系统 Prompt（会话内不变）
def build_stable_system_prompt(self, style: StyleProfile = None) -> str:
    """包含基础角色指令 + 风格块。跨所有章节生成调用保持不变。"""
    parts = ["你是一个资深小说作者，擅长在既定的世界观和剧情框架下，"
             "创作连贯流畅、细节丰富、人物个性鲜明的章节内容。"]
    if style:
        parts.append(self._build_style_block(style))
    return "\n\n".join(parts)

# Layer 2: 稳定上下文 Prompt（结构稳定，内容变化）
def build_stable_context_prompt(self, world_ctx: str, chars_ctx: str,
                                 plot_ctx: str) -> str:
    """包含世界观+角色+剧情。键结构相同，内容因章节而异。"""
    parts = []
    if world_ctx:
        parts.append(f"【世界观设定】\n{world_ctx}")
    if chars_ctx:
        parts.append(f"【本章出场角色】\n{chars_ctx}")
    if plot_ctx:
        parts.append(f"【当前剧情节点】\n{plot_ctx}")
    return "\n\n".join(parts)

# Layer 3: 动态任务 Prompt（每章不同）
# 由 build_chapter_user_prompt() / build_chapter_stream_user_prompt() 构建
# 包含：层级记忆 + 节奏控制 + 章节特定指令
```

**设计意图**：Layer 1 和 Layer 2 在同一会话的多次调用中保持结构稳定，最大化 DeepSeek 等 LLM 的 Prompt 缓存命中率。Layer 3 包含所有变化的部分。

### 16.4 角色状态追踪实现

```python
# character_registry.py — CharacterState 数据模型

@dataclass
class CharacterState:
    name: str                           # 角色名
    current_level: str = ""             # 当前等级/境界
    status: str = "alive"               # 状态：alive/injured/missing/dead
    location: str = ""                  # 当前位置
    key_items: list[str] = field(default_factory=list)      # 关键物品
    relationships: dict[str, str] = field(default_factory=dict)  # 关键关系
    last_updated_chapter: int = 0       # 最后更新章节
    significant_events: list[str] = field(default_factory=list)  # 重要事件

# character_registry.py — 注册表核心方法

class CharacterRegistry:
    def __init__(self, filepath: Path):
        self._filepath = filepath
        self._states: dict[str, CharacterState] = {}
        self._load()

    def update_character(self, name: str, **kwargs):
        """部分更新（仅非空字段）"""
        state = self._states.get(name) or CharacterState(name=name)
        for key, value in kwargs.items():
            if value:  # 仅更新非空值
                if key == "relationships":
                    state.relationships.update(value)
                elif key == "key_items":
                    state.key_items.extend(value)
                elif key == "significant_events":
                    state.significant_events.extend(value)
                else:
                    setattr(state, key, value)
        state.last_updated_chapter = kwargs.get("last_updated_chapter", 0)
        self._states[name] = state
        self._save()

    def apply_extraction(self, changes: list[CharacterStateChange]):
        """从 LLM 提取结果批量更新"""
        for change in changes:
            self.update_character(
                change.name,
                current_level=change.current_level,
                status=change.status,
                location=change.location,
                key_items=change.key_items,
                relationships=change.relationships,
                significant_events=change.significant_events,
                last_updated_chapter=change.chapter_number
            )

    def build_context_for_chapter(self, chapter_number: int) -> str:
        """构建可注入 Prompt 的角色状态上下文"""
        relevant = [s for s in self._states.values()
                    if s.last_updated_chapter > 0
                    and s.last_updated_chapter <= chapter_number]
        if not relevant:
            return ""
        lines = ["【角色状态追踪】"]
        for s in relevant:
            lines.append(f"- {s.name}：等级={s.current_level}, "
                        f"状态={s.status}, 位置={s.location}")
            if s.key_items:
                lines.append(f"  物品：{', '.join(s.key_items)}")
            if s.relationships:
                rels = [f"{k}→{v}" for k, v in s.relationships.items()]
                lines.append(f"  关系：{', '.join(rels)}")
        return "\n".join(lines)
```

### 16.5 伏笔状态机实现

```python
# foreshadowing_lifecycle.py — 状态机核心

VALID_TRANSITIONS = {
    "open":     ["hinted", "abandoned"],
    "hinted":   ["partial", "resolved", "abandoned"],
    "partial":  ["resolved", "abandoned"],
    "resolved": [],           # 终态
    "abandoned": [],          # 终态
}

PROGRESS_MAP = {
    "open": 0,
    "hinted": 20,
    "partial": 50,
    "resolved": 100,
    "abandoned": 0,
}

class ForeshadowingLifecycleManager:
    def transition(self, foreshadowing: Foreshadowing,
                   new_status: str) -> Foreshadowing:
        """强制有效状态转换"""
        current = foreshadowing.status
        if new_status not in VALID_TRANSITIONS.get(current, []):
            raise ValueError(
                f"无效状态转换：{current} → {new_status}。"
                f"允许的转换：{VALID_TRANSITIONS[current]}"
            )
        foreshadowing.status = new_status
        foreshadowing.progress = PROGRESS_MAP[new_status]
        foreshadowing.updated_at = datetime.now().isoformat()
        return foreshadowing

    def process_extraction(self, foreshadowing: Foreshadowing,
                           extraction: ForeshadowingUpdate) -> Foreshadowing:
        """处理 LLM 提取的状态更新"""
        if extraction.is_resolved:
            return self.transition(foreshadowing, "resolved")
        elif extraction.is_hinted:
            if foreshadowing.status == "open":
                return self.transition(foreshadowing, "hinted")
        return foreshadowing
```

### 16.6 章节评审 5 维度模型

```python
# chapter_reviewer.py — 评审维度定义

REVIEW_DIMENSIONS = {
    "arc_alignment": {
        "name": "弧线对齐",
        "weight": 0.25,
        "veto_threshold": 50,  # 低于此分直接否决
        "description": "章节是否推进当前故事弧线的核心冲突"
    },
    "continuity": {
        "name": "连续性",
        "weight": 0.20,
        "veto_threshold": 50,
        "description": "与前文的时间、空间、因果关系是否连贯"
    },
    "plot_holes": {
        "name": "情节漏洞",
        "weight": 0.20,
        "veto_threshold": 50,
        "description": "是否存在逻辑矛盾或不合理的情节"
    },
    "character_consistency": {
        "name": "角色一致性",
        "weight": 0.20,
        "veto_threshold": None,
        "description": "角色行为是否符合其性格、动机和已有设定"
    },
    "transition_natural": {
        "name": "过渡自然度",
        "weight": 0.15,
        "veto_threshold": None,
        "description": "章节开头与前章结尾的衔接是否自然"
    }
}

# 加权评分公式：
# total_score = Σ(dimension_score × dimension_weight)
# 如果任何 veto_threshold 维度得分 < threshold，整体评审不通过
```

---

## 第十七部分：并发与异步模型分析

### 17.1 后端并发模型

```
┌─────────────────────────────────────────────────────────────┐
│                    后端并发模型                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  FastAPI (uvicorn)                                          │
│  ├── 单进程，异步事件循环 (asyncio)                           │
│  ├── 每个请求在异步协程中处理                                  │
│  └── LLM 调用使用 openai.AsyncOpenAI（非阻塞）               │
│                                                             │
│  请求处理流程：                                               │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │ 请求 A   │    │ 请求 B   │    │ 请求 C   │              │
│  │ (生成章节)│    │ (保存草稿)│    │ (加载配置)│              │
│  └────┬─────┘    └────┬─────┘    └────┬─────┘              │
│       │               │               │                     │
│       ▼               ▼               ▼                     │
│  ┌──────────────────────────────────────────────┐           │
│  │         asyncio 事件循环                       │           │
│  │  • 请求 A 的 LLM 调用挂起（等待 API 响应）      │           │
│  │  • 请求 B 和 C 在 A 等待期间执行                │           │
│  │  • LLM 响应到达后，A 恢复执行                   │           │
│  └──────────────────────────────────────────────┘           │
│                                                             │
│  后台任务：                                                   │
│  • 章节保存后触发 extract_and_update_state()                  │
│  • 使用 asyncio.create_task() 启动                           │
│  • 使用 asyncio.Lock() 防止并发提取                           │
│  • 每 5 章触发 consistency_check()                           │
│                                                             │
│  限制：                                                      │
│  • 单进程，无多 Worker（除非手动启动多个 uvicorn 实例）         │
│  • LLM 调用串行（同一请求内的多次调用不并行）                   │
│  • 无 Celery Worker 激活（脚手化但未使用）                     │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 17.2 前端异步模型

```
┌─────────────────────────────────────────────────────────────┐
│                    前端异步模型                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  React 18 + Zustand                                         │
│  ├── 组件状态更新同步渲染                                     │
│  ├── API 调用使用 fetch (Promise-based)                      │
│  └── SSE 流式使用 ReadableStream Reader                     │
│                                                             │
│  流式章节生成流程：                                           │
│  ┌──────────────────────────────────────────────┐           │
│  │ fetchChapterStream()                          │           │
│  │   │                                          │           │
│  │   ├── res.body.getReader()                   │           │
│  │   │                                          │           │
│  │   ├── while (true) {                         │           │
│  │   │     const {done, value} = await reader.read()        │
│  │   │     // 解析 SSE 行: data: {...}           │           │
│  │   │     // 更新 streamContent state           │           │
│  │   │   }                                      │           │
│  │   │                                          │           │
│  │   └── onDone: setChapter() → 保存             │           │
│  └──────────────────────────────────────────────┘           │
│                                                             │
│  自动保存流程：                                               │
│  ┌──────────────────────────────────────────────┐           │
│  │ useAutoSaveDraft()                            │           │
│  │   │                                          │           │
│  │   ├── subscribe(store) → 监听状态变化          │           │
│  │   │                                          │           │
│  │   ├── debounce(2000ms) → 防抖                 │           │
│  │   │                                          │           │
│  │   └── POST/PATCH /api/archive/save            │           │
│  └──────────────────────────────────────────────┘           │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 第十八部分：错误处理模式分析

### 18.1 后端错误处理层次

| 层次 | 错误类型 | 处理方式 | 评价 |
|------|----------|----------|------|
| LLM 调用层 | API 超时、网络错误 | `LLMClientError` 异常 | ⚠️ 无重试 |
| JSON 解析层 | LLM 输出格式异常 | 5 级回退链 | ✅ 鲁棒 |
| 业务逻辑层 | 数据校验失败 | Pydantic ValidationError | ✅ 自动 |
| 路由层 | 未捕获异常 | 全局异常处理器 | ❌ 泄露详情 |
| 持久化层 | 文件 I/O 错误 | `except: pass` 静默吞没 | ❌ 不可接受 |

### 18.2 前端错误处理层次

| 层次 | 错误类型 | 处理方式 | 评价 |
|------|----------|----------|------|
| API 调用层 | 网络错误、HTTP 错误 | `post()` try/catch，`patch()` 无 | ⚠️ 不一致 |
| SSE 流式层 | 连接中断、解析错误 | `try/finally` 清理 | ✅ 合理 |
| 状态管理层 | localStorage 溢出 | `partialize` 剥离内容 | ✅ 已处理 |
| UI 层 | 渲染错误 | 无 Error Boundary | ❌ 缺失 |

### 18.3 错误传播链路示例

```
用户点击"生成章节"
  → ChapterStep.handleGenerateStream()
    → api.fetchChapterStream()
      → fetch("/api/generate/chapter/stream", {...})
        → [网络错误] → catch → throw Error → ❌ 无 UI 反馈
        → [HTTP 500] → res.ok=false → throw Error → ❌ 无 UI 反馈
        → [SSE 解析错误] → finally 清理 → ⚠️ 部分内容可能丢失
      → onChunk: 更新 streamContent
      → onDone: setChapter()
        → saveChapterContent()
          → POST /api/archive/chapter/{N}
            → [后端错误] → ❌ 章节内容已显示但未保存
            → [成功] → ✅ 章节保存
          → _trigger_post_save_hooks()
            → [后台 LLM 失败] → except: pass → ❌ 无日志、无通知
            → [成功] → metadata_cache_N.json 保存
```

---

## 第十九部分：数据模型完整性分析

### 19.1 Pydantic 模型清单（shared/schemas.py）

| 模型 | 行数 | 字段数 | 用途 |
|------|------|--------|------|
| `WorldSetting` | ~20 | 10 | 世界观设定（名称、力量体系、规则、地理等） |
| `Character` | ~30 | 14 | 角色卡片（姓名、年龄、性格、能力、背景等） |
| `Act` | ~8 | 3 | 幕结构（标题、描述、章节数） |
| `ArcPhase` | ~10 | 4 | 弧线阶段（标题、叙事任务、禁止事项、偏移量） |
| `StoryArc` | ~20 | 10 | 故事弧线（标题、核心冲突、关键角色、阶段等） |
| `Volume` | ~15 | 5 | 卷结构（标题、预估章节数、划分标准、弧线列表） |
| `PlotOutline` | ~20 | 8 | 剧情大纲（核心冲突、主题、卷列表等） |
| `Chapter` | ~15 | 7 | 章节内容（编号、标题、内容、字数、状态等） |
| `ChapterMeta` | ~10 | 5 | 章节元数据（不含内容，用于列表展示） |
| `ChapterOutline` | ~15 | 5 | 章节大纲（项目列表、张力等级等） |
| `ChapterOutlineItem` | ~12 | 5 | 大纲子项（场景描述、张力等级、预估字数） |
| `TimelineEntry` | ~20 | 10 | 时间线条目（摘要、状态变化、位置、情感等） |
| `StyleProfile` | ~15 | 6 | 风格配置（类型、风格指令、自定义微调） |
| `StyleAnalysis` | ~10 | 4 | 风格分析结果 |
| `ReviewDimension` | ~8 | 3 | 评审维度（名称、分数、评论） |
| `ReviewResult` | ~12 | 4 | 评审结果（总分、维度列表、是否通过） |
| `GenerationConfig` | ~15 | 6 | 生成配置（每章字数、批量大小、导演模式） |
| `Foreshadowing` | ~25 | 12 | 伏笔（内容、规模、优先级、目标卷/弧/阶段） |
| `VolumeSummary` | ~8 | 3 | 卷摘要（卷号、章节范围、摘要文本） |
| `NovelSummary` | ~6 | 2 | 小说摘要（摘要文本） |
| `ArcSummary` | ~10 | 5 | 弧线摘要（弧线 ID、摘要、关键事件、伏笔引用） |

### 19.2 TypeScript 类型镜像

`frontend/src/types/index.ts` 完整镜像了 `shared/schemas.py` 的所有模型。但存在以下差异：

| 差异 | Python 端 | TypeScript 端 | 影响 |
|------|-----------|---------------|------|
| 可选字段 | `Optional[T] = None` | `field?: Type` | ✅ 兼容 |
| 默认值 | Pydantic defaults | 无默认值 | ⚠️ 可能导致 undefined |
| 嵌套模型 | 完整类型定义 | `any` 或简化类型 | ⚠️ 类型安全降低 |
| 枚举 | `Literal["a", "b"]` | `string` | ⚠️ 丢失枚举约束 |

---

## 第二十部分：项目健康度最终评估

### 20.1 SWOT 分析

```
┌─────────────────────────────────────────────────────────────┐
│                    SWOT 分析                                  │
├────────────────────────┬────────────────────────────────────┤
│     Strengths (优势)    │      Weaknesses (劣势)              │
│                        │                                     │
│ • 功能完整度高          │ • 测试覆盖率极低 (< 15%)             │
│ • 层级记忆系统精密      │ • GenerationService 上帝类           │
│ • 伏笔系统模块化优秀    │ • 大量代码重复                       │
│ • 集中 Prompt 管理      │ • 静默异常处理                       │
│ • 原子写入防损坏        │ • 无认证机制                         │
│ • 共享模型类型安全      │ • 前端为真相源                       │
│ • 3 层缓存优化 API 成本 │ • 无内存缓存层                       │
│ • 工作区隔离多项目      │ • 串行 LLM 调用                      │
├────────────────────────┼────────────────────────────────────┤
│   Opportunities (机会)  │      Threats (威胁)                 │
│                        │                                     │
│ • Auto Plot Planning   │ • JSON 文件存储扩展性限制              │
│   80%+ 已完成          │ • LLM API 成本随规模增长              │
│ • State Center 基础已有 │ • 单点故障（无冗余）                  │
│ • Event Engine 脚手化   │ • 技术债累积速度                      │
│ • Director AI 组件存在  │ • 前后端模型同步维护成本               │
│ • 向量搜索可选增强      │ • 无监控/告警系统                     │
│ • 多 Agent 可渐进实现   │ • Mock 模式脆弱性                     │
└────────────────────────┴────────────────────────────────────┘
```

### 20.2 最终评分

| 维度 | 分数 | 说明 |
|------|------|------|
| **架构设计** | 7.0/10 | 分层清晰，伏笔系统模块化是亮点，但上帝类和前端真相源扣分 |
| **代码质量** | 5.0/10 | 重复代码多、异常处理差、类型提示缺失 |
| **测试覆盖** | 2.0/10 | 仅伏笔系统有测试，核心模块零覆盖 |
| **安全性** | 3.5/10 | 无认证、CORS 全开、异常泄露、密钥明文、无输入消毒 |
| **性能** | 6.0/10 | 原子写入和索引缓存好，但无内存缓存、串行调用 |
| **可扩展性** | 5.5/10 | 架构分层支持升级，但 JSON 存储和前端真相源限制扩展 |
| **文档** | 7.5/10 | 领域术语表、Agent 规范、UI 流程文档齐全 |
| **功能完整度** | 8.5/10 | 核心功能全部实现，伏笔系统超预期 |
| **可维护性** | 4.5/10 | 上帝类、重复代码、缺失测试使维护困难 |
| **开发者体验** | 6.0/10 | 集中 Prompt 管理好，但大文件和重复代码降低体验 |
| **总体** | **5.6/10** | 功能强大但工程质量需系统性提升 |

### 20.3 关键结论

1. **功能层面**：项目已实现完整的 AI 小说生成管线，从世界观设定到章节生成、评审、伏笔管理，功能完整度达 85%+。伏笔系统的 7 模块分解是架构亮点。

2. **工程层面**：测试覆盖率 < 15%、30+ 技术债项、上帝类、重复代码、静默异常处理等问题表明工程质量需要系统性提升。建议优先解决 P0 安全问题和 P1 代码质量问题。

3. **扩展层面**：Auto Plot Planning 80%+ 已完成，是最接近生产就绪的扩展功能。State Center 和 Event Engine 需要中等工作量。Director AI 和 Multi-Agent 需要大量架构工作。

4. **建议优先级**：安全修复 → 测试补充 → 代码重构 → 功能扩展。

---

## 第二十一部分：开发者快速入门指南

### 21.1 环境搭建

```bash
# 1. 后端
cd backend
pip install -r requirements.txt
# 配置 .env 文件（LLM API 密钥等）
python run_server.py  # 启动在 localhost:8099

# 2. 前端
cd frontend
npm install
npm run dev  # Vite 开发服务器

# 3. Tauri 桌面端
cd frontend
npm run tauri dev  # 启动 Tauri 开发模式
```

### 21.2 关键配置项

| 配置 | 文件 | 说明 |
|------|------|------|
| LLM API 密钥 | `.env` → `LLM_API_KEY` | LLM 服务密钥 |
| LLM 模型 | `.env` → `LLM_MODEL_NAME` | 默认 mimo-v2.5-pro |
| LLM API 地址 | `.env` → `LLM_BASE_URL` | OpenAI 兼容端点 |
| Mock 模式 | `.env` → `LLM_MOCK` | True/False，开发调试用 |
| 存储路径 | `backend/data/.storage_config.json` | 默认 ~/Documents/NovelForge/workspaces |
| 后端端口 | `backend/run_server.py` | 硬编码 8099 |
| 上下文窗口 | `backend/config/settings.py` | 默认 1,000,000 Token |

### 21.3 新增 LLM 端点指南

1. 在 `.env` 中修改 `LLM_BASE_URL` 和 `LLM_MODEL_NAME`
2. 确保端点兼容 OpenAI Chat Completions API 格式
3. 如需在前端设置页面显示新模型，修改 `SettingsPage.tsx` 的硬编码模型列表

### 21.4 新增生成端点指南

1. 在 `engine/prompt_manager.py` 添加新的 `build_xxx_system_prompt()` 和 `build_xxx_user_prompt()` 方法
2. 在 `backend/services/generation_service.py` 添加新的 `generate_xxx()` 方法
3. 在 `backend/api/routes/generation.py` 添加新的路由端点
4. 在 `frontend/src/services/api.ts` 添加对应的 API 调用函数
5. 在 `frontend/src/types/index.ts` 添加新的 TypeScript 类型

---

## 第二十二部分：术语表

| 术语 | 英文 | 定义 |
|------|------|------|
| 工作区 | Workspace | 项目隔离单元，每个工作区有独立的存储目录 |
| 小说 | Novel | 一个完整的创作项目 |
| 卷 | Volume | 小说的顶级结构单元，包含多个弧线 |
| 弧线 | Story Arc | 50-80 章的故事弧线，有核心冲突和解决 |
| 阶段 | Arc Phase | 弧线内的里程碑节点 |
| 章节 | Chapter | 最小的内容单元 |
| 大纲 | Chapter Outline | 章节的子场景分解 |
| 时间线 | Timeline | 每章的记忆条目（摘要、状态、位置等） |
| 伏笔 | Foreshadowing | 埋设的悬念/线索，需要后续回收 |
| 层级记忆 | Hierarchical Memory | 小说→弧线→卷→章节的 4 级记忆系统 |
| 导演模式 | Director Mode | 临时注入的剧情指令 |
| 张力等级 | Tension Level | 1-5 的章节紧张程度 |
| 节奏控制 | Pacing Control | 基于弧线进度的节奏调节 |
| 智能上下文 | Smart Context | 基于关键词/向量的历史片段检索 |
| 角色注册表 | Character Registry | 追踪角色状态变化的注册表 |
| 一致性校验 | Consistency Validator | 检查新章节与已有设定的矛盾 |
| 章节评审 | Chapter Review | 5 维度质量评分 |
| 风格预设 | Style Preset | 预置的写作风格指令（番茄、起点、脑洞） |
| 灵感库 | Random Ideas | 头脑风暴灵感池，支持 AI 自动补货 |
| 批量生成 | Batch Generation | 同时生成多章大纲或扩写 |
| 流式输出 | Streaming | SSE 实时推送生成内容 |
| 3 层缓存 | 3-Layer Cache | 稳定系统+稳定上下文+动态任务的 Prompt 架构 |
| Token 预算 | Token Budget | 上下文窗口的 Token 分配管理 |
| 元数据提取 | Metadata Extraction | 从章节内容提取时间线/摘要/伏笔/角色状态 |
| 弧线续写 | Arc Continuation | 基于全书状态自动规划下一弧线 |
| 卷分割 | Volume Split | 当卷章节数超限时自动拆分 |

---

## 第二十三部分：关键代码路径速查

### 23.1 用户操作 → 代码路径映射

| 用户操作 | 前端入口 | API 端点 | 后端服务 | 数据文件 |
|----------|----------|----------|----------|----------|
| 生成世界观 | WorldStep.tsx | POST /api/generate/world | GenerationService.generate_world() | current_draft.json |
| 生成角色 | CharacterStep.tsx | POST /api/generate/batch-characters | GenerationService.generate_batch_characters() | current_draft.json |
| 生成剧情 | PlotStep.tsx | POST /api/generate/plot | GenerationService.generate_plot() | current_draft.json |
| 生成章节大纲 | ChapterStep.tsx | POST /api/generate/chapter_outline | GenerationService.generate_chapter_outline() | — |
| 生成章节 | ChapterStep.tsx | POST /api/generate/chapter/stream | GenerationService.generate_chapter_stream() | chapters/chapter_NNNN.json |
| 保存章节 | ChapterStep.tsx | POST /api/archive/chapter/{N} | draft_manager.save_chapter() | chapters/chapter_NNNN.json |
| 提取记忆 | ChapterStep.tsx | GET /api/archive/chapter/{N}/metadata | GenerationService.extract_chapter_metadata() | metadata_cache_N.json |
| 查看伏笔 | ForeshadowingPage.tsx | GET /api/generate/foreshadowing | ForeshadowingService | foreshadowing.json |
| 弧线续写 | ArcContinuationPage.tsx | POST /api/generate/arc_continuation | GenerationService.generate_arc_continuation() | current_draft.json |
| 导出项目 | SettingsPage.tsx | GET /api/data/export | data_transfer | .novelforge (ZIP) |

### 23.2 文件修改影响范围

| 修改文件 | 影响范围 | 风险等级 |
|----------|----------|----------|
| `shared/schemas.py` | 前后端所有数据模型 | 🔴 高 — 需同步修改 types/index.ts |
| `engine/prompt_manager.py` | 所有 LLM 交互 | 🟡 中 — 影响生成质量 |
| `backend/services/generation_service.py` | 所有生成端点 | 🔴 高 — 核心编排器 |
| `backend/api/routes/generation.py` | 所有生成 API | 🟡 中 — 路由层 |
| `frontend/src/stores/generationStore.ts` | 全局状态 | 🔴 高 — 影响所有页面 |
| `frontend/src/services/api.ts` | 所有 API 调用 | 🟡 中 — API 客户端 |
| `backend/data/local_json_driver.py` | 所有数据持久化 | 🔴 高 — 数据完整性 |
| `backend/config/settings.py` | 全局配置 | 🟡 中 — 运行时配置 |

---

## 第二十四部分：已知限制与边界条件

### 24.1 系统限制

| 限制 | 当前值 | 影响 | 缓解措施 |
|------|--------|------|----------|
| 最大上下文窗口 | 1,000,000 Token | 超长小说可能超出 | TokenBudget 自动截断 |
| 最大输出 Token | 32,000 | 单章最长约 12,000 字 | 可配置 |
| localStorage 容量 | ~5-10MB | 超大项目可能溢出 | partialize 剥离内容 |
| 章节索引缓存 | .chapter_index.json | 文件损坏时需重建 | rebuild-registries 端点 |
| 伏笔匹配维度 | 2/3（语义未实现） | 去重准确性降低 | Phase 2 计划 |
| LLM 调用超时 | 120s | 长章节可能超时 | 可配置 |
| 批量生成 | 串行 | 大批量耗时长 | 无并行化 |

### 24.2 边界条件处理

| 场景 | 处理方式 | 评价 |
|------|----------|------|
| LLM 返回非 JSON | 5 级回退链 | ✅ 鲁棒 |
| LLM 返回空内容 | 默认值/跳过 | ✅ 合理 |
| 章节内容过长 (>15000 字符) | 分块处理 | ✅ 已处理 |
| 角色数量过多 | 按 first_appearance 过滤 | ✅ 已处理 |
| 伏笔数量过多 (>15) | 最新 10 + 最旧 5 策略 | ✅ 已处理 |
| localStorage 溢出 | partialize + 截断 | ✅ 已处理 |
| 并发章节保存 | asyncio.Lock | ✅ 已处理 |
| 网络中断 | 前端 localStorage 备份 | ✅ 已处理 |
| 文件损坏 | 原子写入 (tmp+rename) | ✅ 已处理 |

---

## 第二十五部分：运行时数据样本分析

### 25.1 实际存储数据样本

#### 角色注册表实际数据 (`character_registry.json`)

```json
{
  "苏晨": {
    "name": "苏晨",
    "current_level": "练气四层",
    "status": "alive",
    "location": "落霞谷",
    "key_items": ["破禁符", "灵石x50"],
    "relationships": {
      "圣地猎杀小队": "被抛弃的诱饵",
      "ERROR级存在": "威胁"
    },
    "last_updated_chapter": 7,
    "significant_events": [
      "被圣地猎杀小队抛弃作为诱饵",
      "发现ERROR级存在的威胁"
    ]
  }
}
```

#### 伏笔数据样本 (`foreshadowing.json`)

```json
[
  {
    "id": "f_001",
    "content": "苏晨体内的神秘基因链",
    "scale": "large",
    "priority": 5,
    "status": "open",
    "progress": 0,
    "planted_chapter": 1,
    "target_volume": 3,
    "related_characters": ["苏晨"],
    "mentions": [1, 3, 5],
    "created_at": "2026-06-01T00:00:00",
    "updated_at": "2026-06-01T00:00:00"
  },
  {
    "id": "f_002",
    "content": "圣地猎杀小队的真正目的",
    "scale": "medium",
    "priority": 3,
    "status": "hinted",
    "progress": 20,
    "planted_chapter": 4,
    "target_volume": 1,
    "related_characters": ["苏晨", "圣地猎杀小队"],
    "mentions": [4, 7],
    "created_at": "2026-06-02T00:00:00",
    "updated_at": "2026-06-05T00:00:00"
  }
]
```

#### 章节元数据缓存样本 (`metadata_cache_7.json`)

```json
{
  "metadata": { "version": 1, "updated_at": "2026-06-05T10:30:00", "device_id": "local_desktop" },
  "data": {
    "chapter_number": 7,
    "timeline_entry": {
      "chapter_number": 7,
      "summary": "苏晨在落霞谷遭遇圣地猎杀小队...",
      "state_changes": "苏晨从练气三层突破到练气四层",
      "scene_location": "落霞谷",
      "emotional_state": "紧张→愤怒→决绝",
      "cliffhanger": "ERROR级存在即将降临",
      "pending_actions": ["逃离落霞谷", "寻找安全避难所"],
      "tension_level": 4
    },
    "structured_prev_summary": {
      "one_sentence": "苏晨在落霞谷被圣地猎杀小队抛弃后，面对ERROR级存在的威胁。",
      "key_facts": ["苏晨突破到练气四层", "圣地猎杀小队的背叛", "ERROR级存在的威胁"],
      "emotional_hook": "绝望中的突破与觉醒"
    },
    "foreshadowing_updates": [{ "content": "ERROR级存在的真实身份", "status": "hinted", "chapter_number": 7 }],
    "character_changes": [{ "name": "苏晨", "current_level": "练气四层", "location": "落霞谷" }]
  }
}
```

### 25.2 Prompt 实际组装示例（第 7 章）

```
=== SYSTEM PROMPT ===

你是一个资深小说作者，擅长在既定的世界观和剧情框架下，创作连贯流畅、细节丰富、人物个性鲜明的章节内容。

【爆款风格指令】
类型：玄幻
请以"番茄小说"爆款风格写作：节奏紧凑、每章必有爽点或悬念...

【全书主线摘要】
苏晨，一个被遗弃的孤儿，意外觉醒了体内神秘的基因链...

【当前故事弧线】
弧线：觉醒之路
核心冲突：苏晨在被圣地猎杀小队抛弃后，必须独自面对ERROR级存在的威胁...

【近期卷级剧情回顾】
卷一（第1-20章）：苏晨在落霞谷的生存之战...

【最近动态与前情提要】
第5章：苏晨发现圣地猎杀小队的秘密行动...
第6章：苏晨在落霞谷深处发现异常能量波动...

【角色状态追踪】
- 苏晨：等级=练气四层, 状态=alive, 位置=落霞谷
  物品：破禁符, 灵石x50
  关系：圣地猎杀小队→被抛弃的诱饵, ERROR级存在→威胁

【未解决伏笔清单】
1. [早期] 第1章：苏晨体内的神秘基因链（相关：苏晨）
2. [近期] 第4章：圣地猎杀小队的真正目的（相关：苏晨, 圣地猎杀小队）

=== USER PROMPT ===

【世界观设定】
名称：灵链世界 | 力量体系：基因链修炼 | 核心规则：每人隐藏基因链...

【本章出场角色】
苏晨 — 首次出现于第1章 | 性格：隐忍、机敏 | 能力：基因链觉醒

【当前剧情节点】
核心冲突：苏晨面对ERROR级存在的威胁 | 进度：35%（发展阶段）

【章节衔接指令】
前情摘要：苏晨在落霞谷深处发现异常能量波动后...

【节奏控制指令】
弧线位置：觉醒之路·35% | 阶段：发展 | 张力：连续高张力，建议适当降低

请撰写第7章。输出JSON：{"title":"...","content":"...","word_count":3000}
```

---

## 第二十六部分：性能基准与优化建议

### 26.1 LLM 调用延迟基准

| 操作 | Token 输入 | Token 输出 | 估算延迟 |
|------|-----------|-----------|----------|
| 世界观生成 | ~500 | ~1,500 | 5-15s |
| 单角色生成 | ~800 | ~1,000 | 5-10s |
| 批量角色 (5) | ~1,500 | ~5,000 | 15-30s |
| 剧情大纲 | ~2,000 | ~4,000 | 10-25s |
| 章节大纲 | ~3,000 | ~1,500 | 5-15s |
| 章节生成 (3000字) | ~10,000 | ~8,000 | 30-90s |
| 章节生成 (5000字) | ~10,000 | ~13,000 | 50-120s |
| 元数据提取 | ~4,000 | ~1,500 | 10-20s |
| 卷摘要 | ~3,000 | ~800 | 5-15s |
| 弧线续写 | ~8,000 | ~2,000 | 10-25s |

### 26.2 优化建议优先级

| 优化项 | 预估收益 | 实现难度 | 优先级 |
|--------|----------|----------|--------|
| 并行化批量生成 | 批量时间减少 60-80% | 🟡 中 | P1 |
| 内存缓存角色注册表 | API 响应减少 5-10ms | 🟢 易 | P1 |
| Prompt 压缩 | Token 成本减少 10-20% | 🟡 中 | P2 |
| 增量元数据提取 | 避免重复提取 | 🟡 中 | P2 |
| 连接池复用 | 减少连接开销 | 🟡 中 | P2 |
| 前端虚拟列表 | 大量章节渲染优化 | 🟢 易 | P2 |

---

## 第二十七部分：项目演进历史

### 27.1 Git 提交分析

```
b29a41c feat: 添加数据管理面板功能
76184df feat: 伏笔系统、语义搜索、UI组件库扩展及多项功能优化
2c2b2af feat: 更新项目功能和修复问题
0905d58 feat: NovelForge Desktop — 独立桌面端项目初始化
```

### 27.2 功能演进时间线

```
项目初始化 (0905d58)
├── Tauri + React 框架 + FastAPI 后端
├── 基础数据模型 + 核心生成管线
└── 世界观→角色→剧情→章节

功能扩展 (2c2b2af)
├── 批量生成 + 章节评审 + 一致性校验
└── 角色状态追踪

伏笔系统 (76184df)
├── 伏笔 7 模块完整实现
├── 语义搜索 (ChromaDB)
└── UI 组件库扩展

数据管理 (b29a41c)
├── 数据管理面板 + 导出/导入
└── 工作区管理
```

---

## 第二十八部分：最终总结

### 28.1 一句话总结

**NovelForge Desktop 是一个功能完整度达 85%+ 的 AI 小说生成平台，拥有精密的层级记忆系统和模块化的伏笔系统，但工程质量（测试、安全、代码重复）需要系统性提升。**

### 28.2 核心发现

| # | 发现 | 严重度 | 建议 |
|---|------|--------|------|
| 1 | 测试覆盖率 < 15%，核心模块零测试 | 🔴 | 优先补充 GenerationService 和 API 路由测试 |
| 2 | 无认证机制，CORS 全开 | 🔴 | 添加本地 token 认证，限制 CORS |
| 3 | GenerationService 2984 行上帝类 | 🟡 | 拆分为 5-6 个聚焦服务 |
| 4 | JSON 解析逻辑重复 5 次 | 🟡 | 提取为共享工具函数 |
| 5 | 静默异常处理 12+ 处 | 🟡 | 添加日志记录 |
| 6 | 伏笔系统架构优秀 | ✅ | 作为其他模块重构的参考 |
| 7 | Auto Plot Planning 80%+ 完成 | ✅ | 最接近生产就绪的扩展 |
| 8 | 前端为真相源 | ⚠️ | 限制后端自主性，需迁移 |

### 28.3 建议行动路线图

```
Phase 1 — 安全加固 (1 周)
├── 修复 CORS 为 localhost only
├── 添加 API 认证
├── 修复异常信息泄露
└── 添加输入消毒

Phase 2 — 代码质量 (2-4 周)
├── 提取 _parse_json() 共享工具
├── 添加异常日志替代 except:pass
├── 为 GenerationService 添加单元测试
└── 为 API 路由添加集成测试

Phase 3 — 架构重构 (1-2 月)
├── 拆分 GenerationService
├── 拆分前端 api.ts
├── 添加内存缓存层
└── 添加 LLMClient 重试/退避

Phase 4 — 功能扩展 (3-6 月)
├── Auto Plot Planning 自主管线
├── State Center 统一状态管理
├── Event Engine 事件驱动
└── Director AI 自主决策
```

---

*本审计报告由 8 路并行深度分析代理自动生成，覆盖项目全部代码库。*
*总计分析约 40,000+ 行代码，识别 30+ 技术债项，评估 5 大扩展方向。*
*报告包含 28 个主要章节，涵盖架构、代码、安全、性能、测试、扩展、运行时数据等全方位分析。*
*最终评分：5.6/10 — 功能强大但工程质量需系统性提升。*
