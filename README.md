# NovelForge Desktop

**AI 驱动的长篇小说生成桌面应用** — 从大纲到成书，全自动闭环。

基于 Tauri + React 前端与 Python FastAPI 后端，通过多步推理流水线实现风格分析 → 世界观生成 → 角色塑造 → 剧情构建 → 章节撰写的端到端创作流程。支持百万字级超长篇小说的一致性维护。

---

## 核心特性

- **多步推理流水线** — 5 个串联环节逐步构建，每步产物是下一步的强约束
- **人类在环（Human-in-the-Loop）** — 每步均可人工审核、编辑、确认后再进入下一步
- **长时记忆系统** — 时间线摘要 + 滑动窗口 + 卷级/弧线级压缩，支撑 10 万字级长篇一致性
- **风格驱动生成** — 爆款文段分析 → 风格特征提取 → 全链路注入，支持多流派自适应
- **导演模式** — 自定义主角名、临时加戏、章内细纲编辑，从"逐字写作"变为"编辑审批"
- **章节审核** — 五维度自动评分（弧线对齐、连续性、剧情漏洞、角色一致性、过渡自然度）
- **伏笔管理系统** — 全生命周期伏笔追踪：种植 → 检测 → 回收推荐 → 提醒 → 完结，AI 驱动自动提取与回收点推荐
- **语义检索引擎** — 基于 ChromaDB 向量数据库的章节语义搜索，支撑 500+ 章超长篇的精准上下文召回
- **卷弧续写** — 初始大纲完成后可无缝创建新故事弧，AI 辅助衔接已有剧情
- **Prompt 版本管理** — `engine/prompt_versions/` 支持 Prompt 模板的迭代追踪与版本回溯
- **桌面原生** — Tauri 封装，轻量独立，开箱即用

---

## 工作流

```
输入（风格 / 类型 / 关键词）
    ↓
① 风格分析     ← LLM 提取爆款文段的文风、节奏、行文特征
    ↓
② 世界观生成   ← 力量体系、地理、科技、文化等结构化设定
    ↓
③ 角色塑造     ← 人物卡：姓名、性格、能力、背景故事、动机
    ↓
④ 剧情构建     ← 卷 → 弧线 → 阶段里程碑，分层规划核心冲突
    ↓
⑤ 章节撰写     ← 细纲生成 → 人工编辑 → 正文扩写（3000~5000 字/章）
    ↓
⑥ 伏笔追踪     ← 自动检测伏笔 → 回收提醒 → 注入后续章节 prompt
```

每一步支持：
- **AI 生成** → 自动产出结构化结果
- **人工审核** → 在 UI 中直接编辑调整
- **确认放行** → 锁定后流入下一步

---

## 架构

```
NovelForge-Desktop/
├── frontend/                # Tauri + React 桌面前端
│   ├── src/
│   │   ├── pages/           # 页面：Workbench / Overview / Library / Settings /
│   │   │                    #        Foreshadowing / ArcContinuation
│   │   ├── components/
│   │   │   ├── steps/       # 向导步骤：StyleStep / WorldStep / CharacterStep /
│   │   │   │                #           PlotStep / ChapterStep / TimelinePanel /
│   │   │   │                #           ChaptersReviewPanel
│   │   │   ├── ui/          # 通用 UI 组件（Button / Card / Dialog / Tabs / ...）
│   │   │   ├── Sidebar.tsx  # 侧边栏导航（概览 / 创作台 / 伏笔管理 / 小说库 / 设置）
│   │   │   ├── ForeshadowingPanel.tsx  # 伏笔面板组件（CRUD / 筛选 / AI 推荐）
│   │   │   └── ...
│   │   ├── services/api.ts  # 后端 API 客户端
│   │   ├── stores/          # Zustand 状态管理
│   │   ├── lib/             # 工具函数 / Tauri 桥接
│   │   └── types/           # TypeScript 类型定义
│   └── src-tauri/           # Tauri Rust 壳
├── backend/                 # Python FastAPI 后端
│   ├── api/
│   │   ├── routes/          # 路由：generation / style / config / archive / inspirations
│   │   ├── deps.py          # 依赖注入
│   │   └── main.py          # FastAPI 应用入口
│   ├── services/            # 业务逻辑
│   │   ├── generation_service.py       # 生成流水线编排（集成伏笔注入 + 语义检索）
│   │   ├── chapter_reviewer.py         # 章节五维度审核
│   │   ├── state_extraction_service.py # 状态变更 + 伏笔单次提取
│   │   ├── smart_context.py            # 智能上下文组装（关键词检索）
│   │   ├── consistency_validator.py    # 一致性校验
│   │   └── foreshadowing_service.py    # 伏笔全生命周期管理（CRUD / AI 检测 / 回收推荐）
│   ├── data/                # 数据层：本地 JSON 存储 / 草稿管理
│   ├── config/settings.py   # 全局配置（pydantic-settings）
│   └── run_server.py        # 启动入口
├── engine/                  # AI 核心引擎
│   ├── llm_client.py        # LLM 统一调用（OpenAI 兼容格式）
│   ├── prompt_manager.py    # Prompt 模板集中管理（2700+ 行）
│   ├── prompt_versions/     # Prompt 版本管理与迭代追踪
│   ├── token_budget.py      # Token 预算控制
│   └── semantic_search.py   # 语义检索引擎（ChromaDB 向量数据库）
├── shared/
│   └── schemas.py           # 全栈共享 Pydantic 数据模型（含 Foreshadowing 模型）
└── requirements.txt
```

**设计原则：**
- 所有 LLM 调用集中在 `engine/llm_client.py`，支持 Mock / OpenAI 兼容 API 切换
- 所有 Prompt 模板集中在 `engine/prompt_manager.py`，禁止硬编码散落，支持版本管理（`prompt_versions/`）
- 共享数据模型定义在 `shared/schemas.py`，前后端共用同一套类型
- 本地 JSON 文件存储，开箱即用，无需数据库
- ChromaDB 为可选依赖，未安装时语义检索自动降级

---

## 快速开始

### 环境要求

- **Python** >= 3.11
- **Node.js** >= 18
- **Rust**（Tauri 构建需要）

### 1. 后端

```bash
# 安装依赖
pip install -r requirements.txt

# 配置环境变量（在项目根目录创建 .env 文件）
# 设置 LLM_API_KEY、LLM_BASE_URL 等（见下方「环境变量」章节）

# 启动后端服务
python backend/run_server.py
```

默认运行在 `http://localhost:8099`。

### 2. 前端

```bash
cd frontend

# 安装依赖
npm install

# 开发模式（Vite dev server + Tauri 窗口）
npm run tauri dev

# 构建桌面应用
npm run tauri build
```

### 3. 环境变量

在项目根目录创建 `.env` 文件：

```env
LLM_API_KEY=your-api-key
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL_NAME=deepseek-v4-flash
LLM_MOCK=true              # true=占位文本模式，false=真实 API 调用
LLM_TIMEOUT=120            # 请求超时（秒）
LLM_CONTEXT_WINDOW=1000000 # 模型上下文窗口大小（token）
LLM_MAX_OUTPUT_TOKENS=32000 # 模型最大输出 token 数
REVIEW_ENABLED=true        # 章节审核开关
```

---

## 技术栈

| 层 | 技术 |
|---|------|
| **桌面壳** | Tauri 2.x (Rust) |
| **前端** | React 18 + TypeScript + Vite + Tailwind CSS + Zustand |
| **后端** | Python 3.11 + FastAPI + Pydantic v2 |
| **LLM** | OpenAI 兼容格式（DeepSeek V4 Flash/Pro / GPT-4o / Claude Sonnet） |
| **向量检索** | ChromaDB（可选，本地轻量级向量数据库，用于语义搜索） |
| **存储** | 本地 JSON 文件（零依赖，开箱即用） |
| **数据模型** | Pydantic v2（shared/schemas.py 全栈共享） |

---

## 许可证

MIT
