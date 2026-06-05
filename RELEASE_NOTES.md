# NovelForge Desktop — 发行记录

---

## v0.3.0

**发布日期：** 2026-06-04
**构建环境：** Windows 10 / Python 3.12 / Node.js / Rust (Tauri v2)

### 新增

- **伏笔管理系统** — 全生命周期伏笔追踪
  - 后端：`foreshadowing_service.py`（578 行），融合 CRUD、AI 检测、提取、回收推荐、prompt 注入、提醒为一体
  - 前端：`ForeshadowingPage.tsx` 专用管理页面 + `ForeshadowingPanel.tsx` 可复用面板组件
  - 数据模型：`shared/schemas.py` 新增 `Foreshadowing` Pydantic 模型（支持 open / partially_resolved / resolved / abandoned 四种状态，small / medium / large 三级规模）
  - 章节保存时自动提取伏笔（Jaccard 相似度去重）
  - 伏笔回收提醒：根据规模自动设定提醒阈值（小 30 章 / 中 50 章 / 大 100 章）
  - 章节生成 prompt 自动注入未回收伏笔列表 + 回收提醒

- **语义检索引擎** — `engine/semantic_search.py`
  - 基于 ChromaDB 的章节向量检索，支撑 500+ 章超长篇小说
  - 支持增量索引、余弦相似度查询
  - 提供 `build_smart_context_from_fragments()` 工具函数用于 prompt 上下文注入

- **状态变更单次提取** — `state_extraction_service.py`
  - 单次 LLM 调用同时提取角色状态变更和伏笔更新，避免多次调用

- **卷弧续写页面** — `ArcContinuationPage.tsx`
  - 初始大纲故事弧全部完成后，可创建新故事弧无缝衔接

- **时间线面板** — `TimelinePanel.tsx`
  - 玻璃拟态风格，水平卡片流，虚拟滚动，支持移动端

- **章节审核面板** — `ChaptersReviewPanel.tsx`
  - 横向卡片流 + 虚拟滚动的审核控制台

- **通用 UI 组件** — 新增 Dialog / Input / Select / Tabs / Textarea / Tooltip

- **侧边栏导航更新** — 新增「伏笔管理」入口（Eye 图标）

### 优化

- `generation_service.py` 集成伏笔上下文注入和语义检索
- `chapter_reviewer.py` 五维度独立审核（弧线对齐 / 连续性 / 剧情漏洞 / 角色一致性 / 过渡自然度）
- `consistency_validator.py` 异步后生成一致性校验
- `smart_context.py` 基于关键词的时间线条目检索

### 架构

- `engine/` 新增 `semantic_search.py`（ChromaDB 依赖）、`prompt_versions/` 目录
- `backend/services/` 新增 `foreshadowing_service.py`
- `backend/services/generation_service.py` 大幅重写（129K，集成伏笔注入 + 语义检索 + 卷弧管理）
- `shared/schemas.py` 新增 `Foreshadowing`、`ArcSummary`、`ArcPhase`、`Volume`、`StoryArc` 等模型
- `frontend/src/pages/` 新增 `ForeshadowingPage.tsx`、`ArcContinuationPage.tsx`
- `frontend/src/components/` 新增 `ForeshadowingPanel.tsx`、`NovelTitleBanner.tsx`
- `frontend/src/components/steps/` 大幅重写 `ChapterStep.tsx`（73K，集成时间线 + 审核面板）、`StyleStep.tsx`（60K，新增预设卡片 + 灵感骰子）、`CharacterStep.tsx`、`PlotStep.tsx`、`WorldStep.tsx`
- `frontend/src/components/steps/` 新增 `ChaptersReviewPanel.tsx`（横向卡片流审核控制台）、`TimelinePanel.tsx`（玻璃拟态时间线）
- `frontend/src/components/ui/` 新增 Dialog / Input / Select / Tabs / Textarea / Tooltip
- `backend/data/foreshadowing_registry.py` 已删除，功能合并至 `foreshadowing_service.py`
- `backend/services/auto_summary_refresh.py` 已删除
- `backend/run_celery.bat`、`backend/setup_and_run_api.bat` 已删除

---

## v0.2.0

**发布日期：** 2026-05-30
**构建环境：** Windows 10 / Python 3.12 / Node.js / Rust (Tauri v2)

### 新增
- 首次启动自动复制 `.env` 模板到 exe 目录（可写位置）
- 后端控制台窗口隐藏（`CREATE_NO_WINDOW`），不再弹出黑色窗口

### 修复
- **API Key 保存失败** — PyInstaller 打包后 `.env` 在只读临时目录，写入失败。`config.py` 和 `storage_config.py` 改为写入 exe 所在目录
- **存储路径修改失败** — 同上原因，`storage_config.py` 路径检测已修复
- **API Key 保存后不生效** — `LLMClient` 在启动时缓存 `settings.LLM_API_KEY` 到实例变量，用户保存新 Key 后不更新。改为 `@property` 实时读取
- **关于页面版本号硬编码** — `SettingsPage.tsx` 中 `v0.1.0` 已改为动态版本号
- **发行包泄露真实 API Key** — `.env` 含真实密钥被打包进 exe，已替换为空白模板

### 版本号升级
- `package.json`: 0.1.0 → 0.2.0
- `Cargo.toml`: 0.1.0 → 0.2.0
- `tauri.conf.json`: 0.1.0 → 0.2.0
- `SettingsPage.tsx`: v0.1.0 → v0.2.0

---

## 构建流程（通用参考）

### 前置准备
```
项目结构：
d:\desktop\NovelForge-Desktop\
├── backend/          # Python 后端（FastAPI + PyInstaller）
├── frontend/         # React + Tauri 前端
│   └── src-tauri/    # Rust 壳 + sidecar 配置
├── engine/           # LLM 客户端、Prompt 管理、语义检索
├── releases/         # 发行文件输出目录
│   └── v{版本号}/
└── build_backup/     # 临时备份目录（构建后删除）
```

### Step 1: 版本号升级（4 个文件）
```bash
# frontend/package.json
"version": "x.y.z"

# frontend/src-tauri/Cargo.toml
version = "x.y.z"

# frontend/src-tauri/tauri.conf.json
"version": "x.y.z"

# frontend/src/pages/SettingsPage.tsx
NovelForge Desktop vx.y.z
```

### Step 2: 准备干净 .env
```bash
# 备份原始 .env
mkdir -p build_backup
cp backend/.env build_backup/.env.backup

# 写入空白模板（不含任何密钥）
cat > backend/.env << 'EOF'
LLM_API_KEY=
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL_NAME=deepseek-v4-flash
LLM_MOCK=False
LLM_TIMEOUT=60
STORAGE_MODE=local
DEVICE_ID=
EOF
```

### Step 3: 清理用户数据
```bash
# 备份
cp -r backend/data/workspaces build_backup/workspaces_backup
cp -r backend/data/_migration_backup build_backup/migration_backup

# 清空
rm -rf backend/data/workspaces/*
rm -rf backend/data/_migration_backup/*
rm -f backend/data/.storage_config.json
```

### Step 4: 构建后端
```bash
cd backend
rm -rf dist/novelforge-server build/novelforge-server
pyinstaller novelforge-server.spec --clean --noconfirm
```

### Step 5: 复制后端到 Tauri
```bash
cp backend/dist/novelforge-server.exe \
   frontend/src-tauri/binaries/novelforge-server-x86_64-pc-windows-msvc.exe
```

### Step 6: 构建 Tauri 安装包
```bash
cd frontend
npm run tauri build
```

### Step 7: 输出发行文件
```bash
mkdir -p releases/v{版本号}
cp frontend/src-tauri/target/release/bundle/nsis/*.exe releases/v{版本号}/
cp frontend/src-tauri/target/release/bundle/msi/*.msi releases/v{版本号}/
```

### Step 8: 恢复开发环境
```bash
cp build_backup/.env.backup backend/.env
rm -rf build_backup
```

---

## 已知架构要点

### PyInstaller 打包机制
- `novelforge-server.spec` 中 `datas=[('.env', '.'), ('data', 'data')]` 将 `.env` 和 `data/` 打包进 exe
- 打包后文件位于 `_MEIPASS`（只读临时目录）
- `run_server.py` 首次启动时将 `.env` 模板复制到 exe 目录（可写）
- `config.py` / `storage_config.py` 的写入操作必须指向 exe 目录，不能指向 `_MEIPASS`

### Tauri sidecar 机制
- `tauri.conf.json` 的 `bundle.externalBin` 配置 sidecar 名称
- `main.rs` 在 `setup` 中 `Command::new(&path).spawn()` 启动后端
- Windows 下用 `creation_flags(0x08000000)` 隐藏控制台窗口
- sidecar 路径查找顺序：resource_dir > binaries/ > exe 名去掉三元组后缀

### LLM 配置热更新
- `settings` 对象在模块加载时由 pydantic-settings 创建
- `config.py` 的 `POST /api/config` 更新 `settings.LLM_API_KEY` 等属性
- `LLMClient` 必须用 `@property` 实时读取 `settings`，不能缓存到实例变量
- `GenerationService` 是模块级单例（`generation.py` 第 30 行），不会重建

### 数据存储路径
- PyInstaller 模式：exe 目录/data/workspaces/{workspace}/{novel_title}/
- 开发模式：backend/data/workspaces/{workspace}/{novel_title}/
- `.storage_config.json` 可自定义存储根目录
- 伏笔数据：{workspace}/{novel_title}/foreshadowing.json

---

## 发行检查清单

- [ ] 版本号 4 处全部更新（package.json / Cargo.toml / tauri.conf.json / SettingsPage.tsx）
- [ ] `.env` 不含真实 API Key
- [ ] `backend/data/workspaces/` 不含用户数据
- [ ] `backend/data/_migration_backup/` 已清空
- [ ] `backend/data/.storage_config.json` 已删除
- [ ] 后端 exe 构建成功（无报错）
- [ ] Tauri 安装包构建成功（NSIS + MSI）
- [ ] 发行文件复制到 `releases/v{版本号}/`
- [ ] 开发环境 `.env` 已恢复
- [ ] 安装到新电脑测试通过
- [ ] API Key 保存/读取正常
- [ ] 存储路径修改正常
- [ ] 关于页面版本号正确
- [ ] 后端无控制台窗口弹出
- [ ] ChromaDB 可选依赖未打包（未安装时语义检索自动降级，不影响核心功能）
