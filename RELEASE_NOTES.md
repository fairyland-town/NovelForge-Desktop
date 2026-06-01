# NovelForge v0.2.0 发行总结

**发布日期：** 2026-05-30
**构建环境：** Windows 10 / Python 3.12 / Node.js / Rust (Tauri v2)

---

## 发行文件

| 文件 | 大小 | 说明 |
|------|------|------|
| `NovelForge_0.2.0_x64-setup.exe` | 299 MB | NSIS 安装包（推荐） |
| `NovelForge_0.2.0_x64_en-US.msi` | 300 MB | MSI 安装包 |
| `novelforge-server-x86_64-pc-windows-msvc.exe` | 298 MB | 独立后端（备用） |

---

## 版本变更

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

## 构建流程（下次发行参考）

### 前置准备
```
项目结构：
d:\desktop\version\
├── backend/          # Python 后端（FastAPI + PyInstaller）
├── frontend/         # React + Tauri 前端
│   └── src-tauri/    # Rust 壳 + sidecar 配置
├── engine/           # LLM 客户端、Prompt 管理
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

---

## 发行检查清单

- [ ] 版本号 4 处全部更新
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
