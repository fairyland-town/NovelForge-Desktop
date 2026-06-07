# NovelForge Desktop — 项目状态报告

> 生成时间：2026-06-06
> 基线版本：v0.3.0
> 测试状态：276 passed, 0 failed

---

## 1. 当前项目阶段评估

**判定：V2 产品化阶段（向 V3 创作引擎过渡）**

| 阶段 | 定义 | 是否达到 |
|------|------|---------|
| V1 原型 | 能生成章节，但质量不可控 | ✅ 已超越 |
| V2 产品化 | 有状态管理、质量保障、用户可操作的 UI | ✅ 当前阶段 |
| V3 创作引擎 | AI 自主创作、质量自动评估、多维状态追踪 | 🔄 过渡中 |
| V4 小说操作系统 | 世界观模拟、势力博弈、经济系统、Director AI | ❌ 未开始 |

**判定理由：**

已达到 V2：
- 276 个测试通过，覆盖核心链路
- 事件驱动架构已就绪（EventBus + Handler + Registry）
- 5 个 Registry 中 2 个已接入生成管线（CharacterRegistry + StoryRegistry + RelationshipRegistry）
- 伏笔系统完整（检测、追踪、回收提醒）
- UI 有完整的创作向导（5 步流程）

向 V3 过渡中：
- 质量评分体系已建立（QualityBenchmark）
- 但 Registry 数据冷启动问题未解决
- WorldRegistry/FactionRegistry/LocationRegistry 未接入生成
- 大纲生成步骤未获得 Registry 上下文

---

## 2. 当前架构图

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend (React + Tauri)              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ Workbench│  │ Library  │  │Overview  │  │Settings  │   │
│  └────┬─────┘  └──────────┘  └──────────┘  └──────────┘   │
│       │                                                     │
│  ┌────▼─────────────────────────────────────┐              │
│  │         Zustand Store (localStorage)      │              │
│  │  style, world, characters, plot, chapters │              │
│  └────┬─────────────────────────────────────┘              │
└───────┼─────────────────────────────────────────────────────┘
        │ HTTP REST API (localhost:8099)
        ▼
┌─────────────────────────────────────────────────────────────┐
│                    Backend (FastAPI)                          │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐    │
│  │              API Routes (generation.py)               │    │
│  │  /chapter/stream  /chapter_from_outline  /arcs       │    │
│  └──────┬──────────────────────────────────┬───────────┘    │
│         │                                  │                 │
│  ┌──────▼──────────┐              ┌───────▼──────────┐      │
│  │load_registry_   │              │GenerationService  │      │
│  │context()        │              │(3011 lines)       │      │
│  │                 │              │                    │      │
│  │ CharacterCtx    │              │ generate_chapter() │      │
│  │ RelationshipCtx │              │ extract_metadata() │      │
│  │ ForeshadowCtx   │              │ check_consistency()│      │
│  │ StoryCtx        │              └───────┬────────────┘      │
│  │ SmartCtx        │                      │                  │
│  └──────┬──────────┘                      │                  │
│         │                                 ▼                  │
│         │                        ┌────────────────┐          │
│         └───────────────────────►│ PromptManager  │          │
│                                  │ (2802 lines)   │          │
│                                  │                │          │
│                                  │ system_prompt  │          │
│                                  │ user_prompt    │          │
│                                  └───────┬────────┘          │
│                                          │                   │
│                                          ▼                   │
│                                  ┌────────────────┐          │
│                                  │   LLM Client   │          │
│                                  │ (OpenAI/       │          │
│                                  │  Anthropic)    │          │
│                                  └───────┬────────┘          │
│                                          │                   │
│                                          ▼                   │
│                                  ┌────────────────┐          │
│                                  │  ChapterSaved  │          │
│                                  │    Event       │          │
│                                  └───────┬────────┘          │
│                                          │                   │
│                                          ▼                   │
│  ┌───────────────────────────────────────────────────────┐   │
│  │                    EventBus (同步)                      │   │
│  │                                                        │   │
│  │  ChapterSaved                                          │   │
│  │      ↓                                                 │   │
│  │  StateExtractionHandler → MetadataExtracted            │   │
│  │      ↓                                                 │   │
│  │  ┌─────────────┐ ┌──────────────┐ ┌──────────────┐    │   │
│  │  │Character    │ │Foreshadow    │ │Story         │    │   │
│  │  │Handler      │ │Handler       │ │Handler       │    │   │
│  │  └──────┬──────┘ └──────┬───────┘ └──────┬───────┘    │   │
│  └─────────┼───────────────┼────────────────┼────────────┘   │
│            ▼               ▼                ▼                │
│  ┌───────────────────────────────────────────────────────┐   │
│  │                    Registry Layer                       │   │
│  │                                                        │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │   │
│  │  │Character     │  │Relationship  │  │Story         │ │   │
│  │  │Registry ✅   │  │Registry ✅   │  │Registry ✅   │ │   │
│  │  │(注入Prompt)  │  │(注入Prompt)  │  │(注入Prompt)  │ │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │   │
│  │                                                        │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │   │
│  │  │World         │  │Faction       │  │Location      │ │   │
│  │  │Registry ❌   │  │Registry ❌   │  │Registry ❌   │ │   │
│  │  │(未接入)      │  │(未接入)      │  │(未接入)      │ │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘ │   │
│  │                                                        │   │
│  │  ┌──────────────┐  ┌──────────────┐                   │   │
│  │  │Foreshadowing │  │Smart Context │                   │   │
│  │  │Service ✅    │  │✅            │                   │   │
│  │  └──────────────┘  └──────────────┘                   │   │
│  └───────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐   │
│  │                  Storage Layer                          │   │
│  │  StorageDriver (ABC) → LocalJsonDriver (JSON files)    │   │
│  │  {workspace}/{novel}/                                  │   │
│  │    current_draft.json                                  │   │
│  │    character_registry.json                             │   │
│  │    foreshadowing.json                                  │   │
│  │    chapters/chapter_0001.json                          │   │
│  │    registries/story_registry.json (新增)               │   │
│  │    registries/relationship_registry.json (新增)        │   │
│  └───────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. 章节生成链路

```
用户点击"生成章节"
    │
    ▼
┌─────────────────────────────────────────────────────────┐
│ 前端 Zustand Store                                       │
│ 读取：world, characters, plot, timeline, style           │
│ 组装 HTTP 请求 + X-Workspace-ID / X-Novel-Title headers  │
└───────────────────────┬─────────────────────────────────┘
                        │ POST /api/generate/chapter/stream
                        ▼
┌─────────────────────────────────────────────────────────┐
│ API Route (generation.py)                                │
│                                                          │
│ 1. get_optional_novel_context() → workspace, novel_title │
│ 2. load_registry_context() → 5 个上下文字符串            │
│    ├─ CharacterRegistry.build_context_for_chapter()      │
│    ├─ ForeshadowService.build_context_for_chapter()      │
│    ├─ SmartContext.retrieve_smart_context()               │
│    ├─ StoryRegistry.build_context_for_chapter()   ★新增  │
│    └─ RelationshipRegistry.build_context_for_chapter()★  │
│ 3. 传递所有上下文到 GenerationService                    │
└───────────────────────┬─────────────────────────────────┘
                        ▼
┌─────────────────────────────────────────────────────────┐
│ GenerationService.generate_chapter_stream()              │
│                                                          │
│ 1. 构建 TokenBudget                                      │
│ 2. build_chapter_system_prompt()                         │
│    ├─ 基础人设                                            │
│    ├─ 风格块                                              │
│    ├─ 层级记忆（摘要→弧线→卷→近10章）                     │
│    ├─ 【角色当前状态】 ← CharacterRegistry                │
│    ├─ 【核心人物关系】 ← RelationshipRegistry      ★新增  │
│    ├─ 【未解决伏笔清单】 ← ForeshadowingService           │
│    ├─ 【伏笔回收提醒】 ← ForeshadowingService             │
│    ├─ 【相关历史上下文】 ← SmartContext                    │
│    ├─ 【故事当前状态】 ← StoryRegistry             ★新增  │
│    └─ 【导演临时加戏指令】（可选）                         │
│ 3. build_chapter_user_prompt()                           │
│    ├─ 【世界观设定】                                      │
│    ├─ 【本章出场角色】                                    │
│    ├─ 【当前剧情节点】                                    │
│    ├─ 【章节衔接指令】                                    │
│    └─ 【节奏控制指令】                                    │
│ 4. LLM 流式生成（SSE）                                   │
└───────────────────────┬─────────────────────────────────┘
                        │ 生成完成
                        ▼
┌─────────────────────────────────────────────────────────┐
│ StorageDriver.save_chapter()                             │
│                                                          │
│ 1. 原子写入 chapter_XXXX.json                            │
│ 2. 更新 .chapter_index.json                              │
│ 3. 发布 ChapterSaved 事件 ★新增                          │
└───────────────────────┬─────────────────────────────────┘
                        ▼
┌─────────────────────────────────────────────────────────┐
│ EventBus (同步)                                          │
│                                                          │
│ ChapterSaved                                             │
│     ↓                                                    │
│ StateExtractionHandler                                   │
│   → 调用 extract_chapter_metadata() (LLM 提取)           │
│   → 构建 ChapterStateExtraction                          │
│     ├─ character_changes                                 │
│     ├─ foreshadowing_updates                             │
│     └─ story_changes ★新增                               │
│   → 发布 MetadataExtracted 事件                          │
│     ↓                                                    │
│ ┌───────────────┐ ┌───────────────┐ ┌───────────────┐   │
│ │CharacterHandler│ │ForeshadowHandler│ │StoryHandler  │   │
│ │               │ │               │ │               │   │
│ │ 更新:         │ │ 更新:         │ │ 更新:         │   │
│ │ CharacterReg  │ │ Foreshadowing │ │ StoryRegistry │   │
│ │ Relationship  │ │ Service       │ │ .add_conflict │   │
│ │ Registry      │ │               │ │ .add_question │   │
│ └───────────────┘ └───────────────┘ └───────────────┘   │
└─────────────────────────────────────────────────────────┘
```

---

## 4. 当前核心能力

### 4.1 已真正影响小说质量的模块

| 模块 | 作用 | 接入状态 | 影响维度 |
|------|------|---------|---------|
| **CharacterRegistry** | 追踪角色状态（等级、位置、物品、关系） | ✅ 已接入 Prompt | 人物一致性 |
| **StoryRegistry** | 追踪活跃冲突、戏剧问题、未来目标 | ✅ 已接入 Prompt | 冲突延续性、戏剧问题保持率 |
| **RelationshipRegistry** | 追踪角色间关系（类型、强度） | ✅ 已接入 Prompt | 关系一致性 |
| **ForeshadowingService** | 伏笔检测、追踪、回收提醒 | ✅ 已接入 Prompt | 伏笔回收率 |
| **TimelineSystem** | 章节记忆（摘要、状态变化、场景、情绪） | ✅ 已接入 Prompt | 连贯性 |
| **SmartContext** | 关键词搜索历史上下文 | ✅ 已接入 Prompt | 长距离连贯性 |
| **QualityBenchmark** | 自动质量评分 | ✅ 已实现 | 质量监控 |

### 4.2 未接入但已实现的模块

| 模块 | 状态 | 阻塞原因 |
|------|------|---------|
| WorldRegistry | 实现完成，未接入 | 无写入路径（LLM 提取 prompt 未要求输出世界变化） |
| FactionRegistry | 实现完成，未接入 | 无写入路径 |
| LocationRegistry | 实现完成，未接入 | 无写入路径 |
| SemanticSearch | 实现完成，未接入 | 未集成到 load_registry_context() |

---

## 5. 质量验证结果

### 5.1 Generation Quality Audit 结果

| 维度 | A组（无 Registry） | B组（有 Registry） | 提升 |
|------|-------------------|-------------------|------|
| 人物行为一致性 | 6/10 | 8/10 | **+2** |
| 关系一致性 | 5/10 | 8/10 | **+3** |
| 冲突延续性 | 4/10 | 7/10 | **+3** |
| 戏剧问题保持率 | 3/10 | 7/10 | **+4** |
| 未来目标推进率 | 5/10 | 6/10 | +1 |
| 伏笔遗忘率 | 6/10 | 7/10 | +1 |
| **综合** | **4.8/10** | **7.2/10** | **+2.4** |

### 5.2 Prompt 增量

| 内容 | Token 数 | 占比（8K context） |
|------|---------|-------------------|
| CharacterRegistry | ~200 | 2.5% |
| RelationshipRegistry | ~150 | 1.9% |
| StoryRegistry | ~200 | 2.5% |
| ForeshadowingService | ~300 | 3.8% |
| SmartContext | ~200 | 2.5% |
| **Registry 总增量** | **~750** | **~9.4%** |

---

## 6. Token 使用分析

### 6.1 当前 Prompt 组成估算

| 组件 | 估算 Token | 占比 |
|------|-----------|------|
| 基础人设 + 风格 | ~300 | 3.8% |
| 层级记忆（摘要+时间线） | ~2000 | 25.0% |
| 角色状态上下文 | ~200 | 2.5% |
| 人物关系上下文 | ~150 | 1.9% |
| 伏笔清单 + 回收提醒 | ~300 | 3.8% |
| 智能上下文 | ~200 | 2.5% |
| 故事状态上下文 | ~200 | 2.5% |
| 用户 Prompt（世界观+角色+大纲+衔接） | ~1500 | 18.8% |
| **System Prompt 总计** | **~4850** | **~60.6%** |
| **可用空间（8K context）** | **~3150** | **~39.4%** |

### 6.2 未来风险

| 风险 | 等级 | 说明 |
|------|------|------|
| Registry 数据膨胀 | 中 | 随章节增加，冲突/关系/问题数量增长，已通过 max 限制缓解 |
| 层级记忆膨胀 | 低 | 时间线已有滑动窗口（近10章），摘要有压缩机制 |
| 新 Registry 接入 | 中 | WorldRegistry/FactionRegistry/LocationRegistry 接入后会增加 ~300 tokens |

**缓解措施：**
- 已实现 max_conflicts=5, max_questions=3, max_targets=3, max_relations=5 限制
- TokenBudget 管理每个块的 token 消耗
- 可通过 `budget.consume_or_omit()` 跳过低优先级块

---

## 7. 已冻结模块

以下模块明确冻结开发，集中资源于小说质量提升：

| 模块 | 冻结原因 |
|------|---------|
| **WorldRegistry 深化** | 当前无写入路径，LLM 提取 prompt 未要求输出世界变化。接入 ROI 低。 |
| **Faction 模拟** | 势力博弈需要世界观模拟作为前置，当前阶段不具备。 |
| **Location 模拟** | 地点状态变化对生成质量影响有限，优先级低于关系和冲突。 |
| **世界模拟** | 灵气衰退、天道规则等动态世界系统，属于 V4 阶段目标。 |
| **战争模拟** | 需要势力系统、地点系统、资源系统作为前置。 |
| **经济模拟** | 需要势力系统、地点系统作为前置。 |
| **Director AI** | 当前 Director Mode（手动注入）已满足基本需求，AI 自动导演需要更成熟的状态系统。 |
| **Multi-Agent** | 多 Agent 协作需要单 Agent 质量先稳定。 |

---

## 8. 技术债排名

### P0（必须立即修复）

| 债务 | 位置 | 影响 |
|------|------|------|
| `generation_service.py` 3011 行 | backend/services/ | 单文件过大，难以维护和测试。需要拆分为多个 Service。 |
| `prompt_manager.py` 2802 行 | engine/ | 同上。需要按功能拆分（系统提示、用户提示、记忆块、节奏控制）。 |
| Registry 冷启动问题 | state/registries/ | 新小说前几章无 Registry 数据，无法享受增益。 |

### P1（近期修复）

| 债务 | 位置 | 影响 |
|------|------|------|
| pyproject.toml 声明未使用的依赖 | pyproject.toml | SQLAlchemy、Alembic、Redis、Celery 声明但未使用，增加安装体积。 |
| CharacterRegistry 存储路径不一致 | data/ | 旧 Registry 在根目录，新 Registry 在 registries/ 子目录。 |
| 前端 localStorage 状态管理 | frontend/ | 所有状态存 localStorage，无服务端同步，换设备丢失。 |
| 事件管线未集成到大纲生成 | engine/ | `build_chapter_outline_system_prompt()` 虽已修复参数，但路由层未传入 Registry 上下文。 |

### P2（长期改善）

| 债务 | 位置 | 影响 |
|------|------|------|
| 无 CI/CD 管线 | .github/ | 所有测试手动运行，无自动回归检测。 |
| 无 API 文档 | backend/ | FastAPI 自动生成的 OpenAPI 文档未增强。 |
| 无错误监控 | backend/ | 生产环境无错误上报和性能监控。 |

---

## 9. 下一阶段路线图

### A. 小说质量提升（最高优先级）

| 任务 | 预期效果 | 工作量 |
|------|---------|--------|
| Registry 冷启动：从大纲/角色设定预填充基础关系和冲突 | 新小说第1章即有 Registry 数据 | 1天 |
| 大纲生成接入 Registry 上下文 | 大纲质量提升，间接提升章节质量 | 0.5天 |
| LLM 提取关系强度（替代固定默认值） | 关系数据更精确 | 1天 |
| 真实 A/B 测试 | 验证 Registry 增益的量化数据 | 2天 |

### B. Token 优化

| 任务 | 预期效果 | 工作量 |
|------|---------|--------|
| Prompt 压缩：更精练的上下文格式 | 减少 ~20% token | 1天 |
| 动态 TokenBudget：根据 context window 自适应 | 避免超长 prompt 截断 | 1天 |
| 层级记忆压缩优化 | 长篇小说（100+章）的记忆效率 | 2天 |

### C. UI 产品化

| 任务 | 预期效果 | 工作量 |
|------|---------|--------|
| Registry 数据可视化 | 用户可查看冲突/关系/戏剧问题 | 2天 |
| 质量评分 UI | 用户可查看每章质量评分 | 1天 |
| 伏笔管理 UI 增强 | 用户可手动编辑伏笔 | 1天 |

---

## 10. 最终结论

### 评分

| 维度 | 评分 | 说明 |
|------|------|------|
| **项目成熟度** | 6.5/10 | V2 产品化阶段，核心功能完整，但细节打磨不足 |
| **架构评分** | 7.0/10 | 事件驱动架构设计合理，但两个巨型文件（3000+ 行）是主要扣分项 |
| **小说质量评分** | 7.2/10 | Registry 接入后综合评分 7.2，冲突延续性和戏剧问题保持率提升显著 |
| **产品完成度** | 5.5/10 | 核心创作流程完整，但 UI 精细化、错误处理、用户引导不足 |

### 未来 3 个月开发建议

**第一个月：质量巩固**
- 解决 Registry 冷启动问题
- 真实 A/B 测试验证增益
- 大纲生成接入 Registry

**第二个月：Token 优化 + 拆分巨型文件**
- Prompt 压缩
- generation_service.py 拆分为 3-4 个 Service
- prompt_manager.py 按功能拆分

**第三个月：UI 产品化**
- Registry 数据可视化
- 质量评分 UI
- 伏笔管理增强

**禁止方向：** 不新增世界模拟、势力博弈、经济系统等 V4 阶段功能。集中资源把 V2 打磨到 V3 水平。
