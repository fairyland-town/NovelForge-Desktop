# Registry 使用率审计报告

> 审计时间：2026-06-06
> 审计范围：5 个 Registry（StoryRegistry、RelationshipRegistry、WorldRegistry、FactionRegistry、LocationRegistry）
> 审计目标：确认 Registry 是否真正参与小说生成，而非仅存储数据

---

## 1. 完整链路图

### 1.1 写入链路（Write Path）

```
ChapterSaved (StorageDriver.save_chapter)
    ↓
StateExtractionHandler
    ↓
MetadataExtracted
    ↓
    ├── CharacterHandler ──→ CharacterRegistry ✅
    │                   ──→ RelationshipRegistry ✅
    ├── ForeshadowHandler ─→ ForeshadowingService ✅
    └── StoryHandler ──────→ StoryRegistry ✅

WorldRegistry   ──→ 无写入路径 ❌
FactionRegistry ──→ 无写入路径 ❌
LocationRegistry ─→ 无写入路径 ❌
```

### 1.2 读取链路（Read Path）

```
CharacterRegistry
    ↓ build_context_for_chapter()
load_registry_context() (deps.py)
    ↓
PromptManager.build_chapter_system_prompt()
    ↓
【角色当前状态】 注入 Prompt ✅

ForeshadowingService
    ↓ build_context_for_chapter()
load_registry_context() (deps.py)
    ↓
PromptManager.build_chapter_system_prompt()
    ↓
【未解决伏笔清单】+【伏笔回收提醒】 注入 Prompt ✅

StoryRegistry         ──→ 无读取路径 ❌
RelationshipRegistry  ──→ 无读取路径 ❌
WorldRegistry         ──→ 无读取路径 ❌
FactionRegistry       ──→ 无读取路径 ❌
LocationRegistry      ──→ 无读取路径 ❌
```

---

## 2. Context 注入分析

| Registry | 注入 Prompt? | 注入位置 | 使用方式 |
|----------|-------------|---------|---------|
| CharacterRegistry | ✅ 是 | `load_registry_context()` → `build_chapter_system_prompt()` | `build_context_for_chapter()` 生成【角色当前状态】块 |
| ForeshadowingService | ✅ 是 | `load_registry_context()` → `build_chapter_system_prompt()` | `build_context_for_chapter()` 生成【未解决伏笔清单】+【伏笔回收提醒】 |
| StoryRegistry | ❌ 否 | 无 | 数据积累但从未被读取 |
| RelationshipRegistry | ❌ 否 | 无 | 数据积累但从未被读取 |
| WorldRegistry | ❌ 否 | 无 | 无写入、无读取 |
| FactionRegistry | ❌ 否 | 无 | 无写入、无读取 |
| LocationRegistry | ❌ 否 | 无 | 无写入、无读取 |

**当前 Prompt 注入来源（已有系统）：**

| 数据来源 | 注入位置 | 内容 |
|---------|---------|------|
| `draft_manager` → `WorldSetting` | `build_chapter_user_prompt()` | 【世界观设定】 |
| `draft_manager` → `Character[]` | `build_chapter_user_prompt()` | 【本章出场角色】 |
| `draft_manager` → `PlotOutline` | `build_chapter_user_prompt()` | 【当前剧情节点】 |
| `draft_manager` → `TimelineEntry[]` | `build_chapter_system_prompt()` | 层级记忆（小说摘要→弧线摘要→卷摘要→近10章） |
| `draft_manager` → `ArcSummary[]` | `build_chapter_system_prompt()` | 弧线级别记忆 |
| `CharacterRegistry` | `build_chapter_system_prompt()` | 【角色当前状态】 |
| `ForeshadowingService` | `build_chapter_system_prompt()` | 【未解决伏笔清单】+【伏笔回收提醒】 |
| `smart_context.py` | `build_chapter_system_prompt()` | 【相关历史上下文】 |

---

## 3. 无效 Registry 识别

### StoryRegistry
```
写入：✅  StoryHandler → add_conflict / add_dramatic_question / add_future_target
读取：❌  无生产代码调用 get_active_conflicts / get_dramatic_questions / get_future_targets
参与生成：❌  Prompt 中无冲突/戏剧问题/未来目标上下文
```
**原因分析：** 写入链路完整（ChapterSaved → StateExtractionHandler → MetadataExtracted → StoryHandler），但 `load_registry_context()` 未接入 StoryRegistry，PromptManager 无对应上下文块。

### RelationshipRegistry
```
写入：✅  CharacterHandler → create_relation
读取：❌  无生产代码调用 get_relations_for / get_relation / get_relations_by_type
参与生成：❌  Prompt 中无关系图上下文
```
**原因分析：** 写入链路完整，但关系数据从未被注入 Prompt。现有的 `CharacterState.relationships` 字段已经通过 CharacterRegistry 注入（作为角色状态的一部分），但 RelationshipRegistry 的增强数据（类型、数值、双向查询）未被利用。

### WorldRegistry
```
写入：❌  无生产代码写入（仅测试）
读取：❌  无生产代码读取（仅测试）
参与生成：❌  完全未接入
```
**原因分析：** P1 预留模块，无事件处理器写入，无上下文构建器读取。世界状态变化（如"灵气衰退"、"魔道入侵"）无法影响生成。

### FactionRegistry
```
写入：❌  无生产代码写入（仅测试）
读取：❌  无生产代码读取（仅测试）
参与生成：❌  完全未接入
```
**原因分析：** P1 预留模块。势力关系（联盟、敌对、成员归属）无法影响角色行为或剧情规划。

### LocationRegistry
```
写入：❌  无生产代码写入（仅测试）
读取：❌  无生产代码读取（仅测试）
参与生成：❌  完全未接入
```
**原因分析：** P1 预留模块。地点状态（归属、人口、事件）无法影响场景设定或剧情发展。

---

## 4. 生成影响分析

| Registry | 影响章节生成 | 影响人物行为 | 影响剧情规划 | 影响伏笔回收 | 评分 (0-5) |
|----------|------------|------------|------------|------------|-----------|
| CharacterRegistry | ✅ | ✅ | ❌ | ❌ | **4** |
| ForeshadowingService | ✅ | ❌ | ✅ | ✅ | **4** |
| StoryRegistry | ❌ | ❌ | ❌ | ❌ | **1** |
| RelationshipRegistry | ❌ | ❌ | ❌ | ❌ | **1** |
| WorldRegistry | ❌ | ❌ | ❌ | ❌ | **0** |
| FactionRegistry | ❌ | ❌ | ❌ | ❌ | **0** |
| LocationRegistry | ❌ | ❌ | ❌ | ❌ | **0** |

**评分标准：**
- 5 = 直接影响生成输出，是核心上下文
- 4 = 注入 Prompt，直接影响生成
- 3 = 间接影响（通过其他系统传递）
- 2 = 数据存在但影响微弱
- 1 = 仅写入，无读取
- 0 = 完全未接入

---

## 5. 状态利用率评分

### 整体利用率

```
已有系统（CharacterRegistry + ForeshadowingService）：
  写入：✅  读取：✅  注入Prompt：✅  利用率：100%

新增系统（StoryRegistry + RelationshipRegistry）：
  写入：✅  读取：❌  注入Prompt：❌  利用率：50%（只写不读）

预留系统（WorldRegistry + FactionRegistry + LocationRegistry）：
  写入：❌  读取：❌  注入Prompt：❌  利用率：0%
```

### 总评分

| 维度 | 评分 | 说明 |
|------|------|------|
| 写入覆盖 | 2/5 | 5 个 Registry 中只有 2 个有生产写入 |
| 读取覆盖 | 0/5 | 5 个新 Registry 无一被生产代码读取 |
| Prompt 注入 | 0/5 | 5 个新 Registry 无一进入 Prompt |
| 生成影响 | 0/5 | 5 个新 Registry 对生成输出零影响 |
| **综合** | **0.5/5** | 基础设施已建好，但生成管线完全未接入 |

---

## 6. 下一阶段最高优先级改造建议

### P0：接入 StoryRegistry 到生成管线（影响最大）

**目标：** 让活跃冲突、戏剧问题、未来目标注入 Prompt，直接影响生成质量。

**改造点：**
1. `load_registry_context()` 新增第 4 个上下文：`story_context`
2. StoryRegistry 新增 `build_context_for_chapter()` 方法，格式化活跃冲突 + 戏剧问题 + 未来目标
3. `PromptManager.build_chapter_system_prompt()` 新增【故事状态】块
4. 提取函数需要扩展：从 LLM 提取结果中识别冲突和戏剧问题（当前 `story_changes` 字段依赖 LLM 输出，但现有提取 prompt 未要求 LLM 输出这些字段）

**预期效果：** 生成的章节能感知当前活跃冲突，避免遗忘戏剧问题，朝未来目标推进。

### P1：接入 RelationshipRegistry 到生成管线

**目标：** 让关系图数据增强角色互动的合理性。

**改造点：**
1. `load_registry_context()` 新增第 5 个上下文：`relationship_context`
2. RelationshipRegistry 新增 `build_context_for_chapter(character_names)` 方法
3. 与现有 `CharacterState.relationships` 字段的关系需要明确：是替代还是补充

**预期效果：** 角色互动时能感知完整关系图（类型、数值），而非仅靠角色状态中的简单关系描述。

### P2：接入 WorldRegistry / FactionRegistry / LocationRegistry

**前提：** 需要先解决写入问题——当前这三个 Registry 无生产写入路径。

**改造点：**
1. 扩展提取 prompt，要求 LLM 输出世界变化、势力变化、地点变化
2. StateExtractionHandler 新增 `world_changes`、`faction_changes`、`location_changes` 字段
3. 新增 WorldHandler、FactionHandler、LocationHandler
4. `load_registry_context()` 接入这三个 Registry

### 关键阻塞项

**提取 prompt 未要求 LLM 输出 story_changes。** 当前 `GenerationService.extract_chapter_metadata()` 的 prompt 只要求输出 `character_changes` 和 `foreshadowing_updates`。即使 StateExtractionHandler 的 `_build_story_changes()` 存在，LLM 也不会返回 `story_changes` 数据。这是写入链路的实际阻塞点。

---

## 7. 总结

当前 5 个新 Registry 的状态：

| Registry | 基础设施 | 写入链路 | 读取链路 | Prompt 注入 | 生成影响 |
|----------|---------|---------|---------|------------|---------|
| StoryRegistry | ✅ | ✅ (事件驱动) | ❌ | ❌ | ❌ |
| RelationshipRegistry | ✅ | ✅ (事件驱动) | ❌ | ❌ | ❌ |
| WorldRegistry | ✅ | ❌ | ❌ | ❌ | ❌ |
| FactionRegistry | ✅ | ❌ | ❌ | ❌ | ❌ |
| LocationRegistry | ✅ | ❌ | ❌ | ❌ | ❌ |

**核心问题：** 基础设施已建好（Registry + EventBus + Handler），但生成管线（PromptManager + GenerationService + load_registry_context）完全未接入新 Registry。数据只进不出。

**最高优先级：** 将 StoryRegistry 接入 `load_registry_context()` 和 PromptManager，让活跃冲突和戏剧问题直接影响章节生成。
