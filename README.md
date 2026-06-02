<div align="center">

# 🔥 NovelForge Desktop

**通用分层模块化 AI 长文本/小说生成平台**

基于 Tauri 2 + React + FastAPI 的本地桌面应用，通过结构化流水线引导 AI 生成百万字级长篇小说

`v0.3.0`

</div>

---

## 📖 项目简介

NovelForge 是一款**离线优先**的桌面端 AI 小说创作工具。它将长篇小说的创作过程拆解为**风格设定 → 世界观构建 → 角色创建 → 大纲规划 → 章节生成**五个结构化步骤，通过精心设计的分层记忆系统和 Token 预算管理，支持生成 **100+ 章节、30万字以上**的完整长篇小说。

与在线 AI 写作工具不同，NovelForge 完全运行在本地——数据存储在本地磁盘，后端以 sidecar 形式随桌面应用自动启停，无需手动部署任何服务。

## ✨ 核心特性

- **五步向导式创作流水线** — 从风格设定到章节生成，逐步引导完成整部小说的创作
- **分层记忆系统** — 小说级/卷级/弧级/章节级四层摘要架构，确保百万字级别的剧情连贯性
- **Token 预算管理** — 智能分配上下文窗口（默认 100万 Token），优先级动态调度，优雅降级
- **章节质量评审** — 生成后自动从弧线对齐、连贯性、情节漏洞、角色一致性、过渡自然度五个维度打分
- **导演模式** — 支持自定义主角名、临时剧情注入、按进度百分比控制节奏
- **故事弧续写引擎** — 初始大纲用完后，可无缝续写新弧线并自动追踪伏笔
- **SSE 流式生成** — 实时打字机效果，支持单章和批量连续流式生成
- **本地 JSON 存储** — 每章独立 JSON 文件 + 自动导出 TXT，工作空间按项目隔离

## 🖥️ 系统要求

| 项目 | 要求 |
|------|------|
| **操作系统** | Windows 10+ (主要支持)；macOS / Linux 理论兼容（需自行编译） |
| **Node.js** | 18+ (推荐 20+) |
| **Python** | 3.11+ |
| **Rust** | 最新稳定版（Tauri 编译需要） |
| **LLM API Key** | DeepSeek（默认）、OpenAI 或其他 OpenAI 兼容 API |

## 🚀 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/your-username/NovelForge-Desktop.git
cd NovelForge-Desktop
```

### 2. 安装后端依赖

```bash
# 推荐使用虚拟环境
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. 安装前端依赖

```bash
cd frontend
npm install
```

### 4. 配置环境变量

在项目根目录创建 `.env` 文件：

```env
LLM_API_KEY=sk-your-api-key-here
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
```

### 5. 启动开发环境

```bash
# 终端 1：启动后端
cd backend
python run_server.py

# 终端 2：启动前端
cd frontend
npm run dev
```

浏览器访问 `http://localhost:5174` 即可使用。

## 🏗️ 开发与编译

### 开发模式

```bash
# 后端（默认端口 8099）
cd backend && python run_server.py

# 前端（默认端口 5174，自动代理 API 到后端）
cd frontend && npm run dev
```

### 打包桌面应用

```bash
# 1. 先将后端编译为 sidecar 二进制
cd backend
pyinstaller novelforge-server.spec
# 生成的可执行文件会放到 frontend/src-tauri/binaries/

# 2. 编译 Tauri 桌面应用
cd frontend
npm run tauri build
# 产出位于 frontend/src-tauri/target/release/bundle/
```

> **注意**：首次编译 Tauri 会下载并编译 Rust 依赖，耗时较长（约 5-15 分钟）。后续增量编译会快很多。

### 使用 Mock 模式（无需 API Key）

开发时如无 API Key，可在设置页面启用 **Mock 模式**，引擎会返回模拟文本用于测试完整流程。

## 📁 项目架构

```
NovelForge-Desktop/
├── frontend/                  # 桌面应用前端（React + Tauri）
│   ├── src/
│   │   ├── pages/             # 页面：Workbench, Overview, Library, Settings, ArcContinuation
│   │   ├── components/        # 步骤组件（Style, World, Character, Plot, Chapter）+ UI 原子组件
│   │   ├── stores/            # Zustand 全局状态（generationStore.ts）
│   │   ├── services/          # API 客户端（api.ts）
│   │   ├── types/             # TypeScript 类型定义（与 shared/schemas.py 对应）
│   │   ├── lib/               # Tauri 辅助函数、主题、项目管理
│   │   └── layout/            # 桌面布局（自定义标题栏）
│   └── src-tauri/             # Rust Tauri Shell（sidecar 生命周期管理）
│       ├── src/main.rs
│       ├── tauri.conf.json
│       └── Cargo.toml
├── backend/                   # Python FastAPI 后端
│   ├── api/                   # 路由层（仅路由 + 校验，无业务逻辑）
│   │   └── routes/            # generation, config, archive, inspirations, style
│   ├── services/              # 业务编排层
│   ├── config/                # 配置（pydantic-settings，从 .env 读取）
│   └── data/                  # 存储层（LocalJsonDriver）
├── engine/                    # AI 生成核心（所有 LLM 调用仅在此模块）
│   ├── llm_client.py          # 异步 LLM 客户端（Mock + OpenAI 兼容）
│   ├── prompt_manager.py      # 所有 Prompt 模板集中管理（~2200 行）
│   └── token_budget.py        # Token 预算分配与管理
├── shared/                    # 跨栈共享数据模型
│   └── schemas.py             # Pydantic 模型（WorldSetting, Character, PlotOutline, Chapter…）
└── style_system/              # 风格配置子系统
```

### 架构原则

| 层级 | 职责 | 禁止事项 |
|------|------|----------|
| `frontend/` | UI 渲染、用户交互、状态管理 | 不直接调用 LLM |
| `backend/api/` | 路由定义、请求校验 | 不包含任何业务逻辑 |
| `backend/services/` | 业务编排、流水线控制 | 不直接调用 LLM API |
| `engine/` | LLM 调用、Prompt 管理、Token 控制 | 不涉及存储和 API 路由 |
| `shared/` | 数据模型定义 | 不含业务逻辑 |

## 📝 使用指南

### 基本工作流

1. **新建项目** — 在工作台创建一个新的小说项目，填写项目名称
2. **风格设定** — 选择类型（玄幻/都市/科幻等），或粘贴参考文本让 AI 分析风格
3. **世界观构建** — 点击生成，AI 会创建包含地名、力量体系、核心规则等要素的完整世界观
4. **角色创建** — 批量生成主角和配角，支持自定义角色名
5. **大纲规划** — AI 生成卷弧结构和章节规划
6. **章节生成** — 逐章或批量生成，支持"先生成大纲再写正文"的两阶段模式
7. **续写故事弧** — 初始大纲完成后，可无缝续写新弧线

### 关键操作

- **修改主角名**：在角色创建步骤中，可指定男/女主角的自定义名称
- **临时剧情注入**：在章节生成时，可为单章添加临时剧情指令
- **查看导出文件**：每章生成后自动导出 TXT，存储在项目工作空间的 `chapters/` 目录下
- **切换 LLM 模型**：在设置页面可切换 DeepSeek / GPT-4o / Claude 等模型

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/amazing-feature`
3. 提交更改：`git commit -m 'feat: add amazing feature'`
4. 推送分支：`git push origin feature/amazing-feature`
5. 提交 Pull Request

### 代码规范

- 前端：TypeScript strict 模式，ESLint + Prettier
- 后端：Ruff linting + mypy 类型检查
- 单文件不超过 300 行（拆分粒度）
- 所有 LLM 调用必须在 `engine/` 模块内
- 所有 Prompt 模板集中在 `engine/prompt_manager.py`

## 📄 许可证

本项目采用 [MIT License](LICENSE) 开源协议。

---

<div align="center">

**Built with ❤️ by NovelForge Team**

*Tauri 2 · React 18 · FastAPI · DeepSeek*

</div>
