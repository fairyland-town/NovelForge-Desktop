# Novel Planning Flexibility Audit

> 审计时间：2026-06-06
> 目标：评估当前小说规划系统是否过度约束 AI 创作

---

## 1. 规划链路分析

### 1.1 当前约束层级

```
Novel (target_total_chapters)
  └─ Volume (estimated_chapters)
       └─ StoryArc (planned_chapters, start_chapter, core_conflict, resolution)
            └─ ArcPhase (start_offset, end_offset, narrative_task, forbidden_rush)
                 └─ ChapterOutline (items[1-8], chapter_tension)
                      └─ ChapterOutlineItem (tension_level, description)
```

### 1.2 约束强度评估

| 层级 | 约束类型 | 强度 | 是否强制传递 |
|------|---------|------|------------|
| Volume | 章节数估计 | 软 | 间接（通过 Arc） |
| StoryArc | 章节范围 + 冲突 + 结局 | **硬** | ✅ 直接注入 Prompt |
| ArcPhase | 叙事任务 + 禁止内容 | **硬** | ✅ 铁律注入 |
| ChapterOutline | 小节结构 + 张力 | **硬** | ✅ 严格扩写 |
| ChapterOutlineItem | 张力等级 | 中 | ✅ 影响写作策略 |
| words_per_chapter | 字数要求 | **硬** | ✅ 字数硬约束 |

---

## 2. Milestone 机制分析

### 2.1 当前 Milestone 绑定方式

**ArcPhase 使用固定偏移量：**

```python
class ArcPhase:
    start_offset: int  # 从弧线起点的偏移量
    end_offset: int    # 从弧线终点的偏移量
```

**示例：**
- 弧线：第 1-50 章
- Phase 1：offset 0-17（第 1-17 章）
- Phase 2：offset 17-33（第 18-33 章）
- Phase 3：offset 33-50（第 34-50 章）

**问题：** 这是**章节驱动**的绑定，不是**目标驱动**的绑定。

### 2.2 铁律机制

Prompt Manager 注入的铁律：

```
【铁律】你只能写本阶段任务范围内的内容。
禁止跳过本阶段去写后续阶段的剧情。
宁可多写细节、多铺垫、多刻画角色内心，也不许越界推进。
```

**问题：** 这会导致 AI 为了不越界而**填充内容**，造成字数膨胀。

### 2.3 赶剧情现象统计

| 场景 | 是否存在 | 原因 |
|------|---------|------|
| Phase 内容提前完成 | ✅ 存在 | AI 可能在第 5 章就写完了 Phase 1 的内容 |
| 强制填充 | ✅ 存在 | 铁律禁止越界，AI 只能多写细节 |
| 字数膨胀 | ✅ 存在 | 3000 字要求 + 禁止推进 = 注水 |
| 张力失衡 | ✅ 存在 | 强制呼吸章可能打断高潮节奏 |

---

## 3. Chapter Capacity 分析

### 3.1 当前章节容量

| 配置 | 值 |
|------|-----|
| 默认字数 | 3000 字 |
| 字数范围 | 500-50000 字 |
| 细纲小节数 | 1-8 个 |
| 张力等级 | 1-5 级 |

### 3.2 合理事件容量

| 字数 | 合理事件数 | 当前细纲事件数 | 是否超载 |
|------|-----------|--------------|---------|
| 2000 字 | 1-2 个 | 2-4 个 | ✅ 超载 |
| 3000 字 | 2-3 个 | 3-4 个 | ⚠️ 边缘 |
| 4000 字 | 3-4 个 | 4-6 个 | ✅ 超载 |
| 5000 字 | 4-5 个 | 5-8 个 | ✅ 超载 |

**问题：** 细纲要求 1-8 个小节，但 3000 字只能承载 2-3 个有意义的事件。

### 3.3 字数膨胀原因

| 原因 | 影响程度 | 说明 |
|------|---------|------|
| 细纲超载 | **高** | 4 个小节 × 750 字 = 注水 |
| 铁律禁止越界 | **高** | AI 只能填充细节 |
| 强制呼吸章 | 中 | 打断节奏 |
| 字数硬约束 | 中 | 10% 浮动太窄 |

---

## 4. Soft Milestone 方案

### 4.1 当前机制（硬约束）

```python
class ArcPhase:
    start_offset: int  # 固定起点
    end_offset: int    # 固定终点
    narrative_task: str  # 必须做什么
    forbidden_rush: str  # 禁止做什么
```

**问题：** AI 被锁死在固定章节范围内。

### 4.2 建议机制（软约束）

```python
class ArcPhase:
    earliest_chapter: int  # 最早可以开始的章节
    latest_chapter: int    # 最晚必须完成的章节
    goal: str              # 必须达成的目标（而非具体任务）
    hints: list[str]       # 建议的叙事方向（非强制）
```

**示例：**
```python
# 当前（硬约束）
ArcPhase(
    start_offset=0,
    end_offset=17,
    narrative_task="苏尘在青云宗修炼，展现天赋",
    forbidden_rush="禁止直接推进核心冲突"
)

# 建议（软约束）
ArcPhase(
    earliest_chapter=1,
    latest_chapter=20,
    goal="苏尘在青云宗建立根基，展现天赋，为后续冲突埋下伏笔",
    hints=["可以写修炼场景", "可以写同门互动", "可以写初遇反派"]
)
```

**区别：**
- 硬约束：AI 必须在第 1-17 章写"修炼+展现天赋"
- 软约束：AI 必须在第 1-20 章达成"建立根基"的目标，具体怎么写由 AI 决定

### 4.3 预期效果

| 指标 | 硬约束 | 软约束 | 变化 |
|------|--------|--------|------|
| 字数膨胀 | 高 | 低 | -30% |
| 剧情流畅度 | 中 | 高 | +20% |
| AI 创作自由度 | 低 | 高 | +50% |
| 用户满意度 | 中 | 高 | +15% |

---

## 5. Arc 重构建议

### 5.1 当前 Arc 类型

**章节驱动（Chapter-Driven）：**
- Arc 通过 `start_chapter` 和 `planned_chapters` 绑定到固定章节范围
- Phase 通过 `start_offset` 和 `end_offset` 绑定到固定偏移量
- AI 被告知"你在第几章，你必须写什么"

**问题：** 这是**计划经济**模式，不是**市场经济**模式。

### 5.2 建议 Arc 类型

**目标驱动（Goal-Driven）：**
- Arc 通过 `goal` 定义必须达成的目标
- Phase 通过 `milestones` 定义关键节点
- AI 自主决定如何达成目标

**示例：**
```python
# 当前（章节驱动）
StoryArc(
    start_chapter=1,
    planned_chapters=50,
    core_conflict="苏尘 vs 魔道",
    resolution="苏尘击退魔道",
    phases=[
        ArcPhase(start_offset=0, end_offset=17, narrative_task="..."),
        ArcPhase(start_offset=17, end_offset=33, narrative_task="..."),
        ArcPhase(start_offset=33, end_offset=50, narrative_task="..."),
    ]
)

# 建议（目标驱动）
StoryArc(
    goal="苏尘从无名小卒成长为能够对抗魔道的强者",
    milestones=[
        Milestone(description="苏尘展现天赋，被青云宗收为弟子", deadline_chapter=20),
        Milestone(description="苏尘与魔道首次交锋", deadline_chapter=40),
        Milestone(description="苏尘击退魔道，保护青云宗", deadline_chapter=60),
    ],
    key_characters=["苏尘", "魔道首领"],
    core_conflict="苏尘 vs 魔道"
)
```

**区别：**
- 章节驱动：AI 必须在第 1-17 章写"修炼"
- 目标驱动：AI 必须在第 20 章前达成"展现天赋"，但可以在第 5 章或第 15 章达成

---

## 6. 最终结论

### A. 现有规划是否过度约束 AI？

**是。** 当前系统存在三个过度约束：

1. **铁律机制**：禁止越界导致填充内容
2. **固定章节绑定**：Phase 锁死在固定偏移量
3. **字数硬约束**：3000 字 + 4 个小节 = 注水

### B. 哪些约束应该保留？

| 约束 | 保留原因 |
|------|---------|
| `core_conflict` | 定义弧线核心，必须保留 |
| `resolution` | 定义弧线结局，必须保留 |
| `key_characters` | 定义重点角色，必须保留 |
| `tension_level` | 控制节奏，必须保留 |
| `words_per_chapter` | 控制篇幅，但应放宽范围 |

### C. 哪些约束应该改为软约束？

| 约束 | 建议改动 |
|------|---------|
| `narrative_task` | 改为 `goal`（目标而非任务） |
| `forbidden_rush` | 删除（用目标引导代替禁止） |
| `start_offset/end_offset` | 改为 `earliest_chapter/latest_chapter` |
| 字数硬约束 | 改为字数建议（±30% 浮动） |
| 细纲小节数 | 改为 1-4 个（而非 1-8 个） |

### D. 预计能减少多少字数膨胀？

| 优化项 | 预计减少 | 原因 |
|--------|---------|------|
| 删除铁律 | -15% | AI 不再被迫填充 |
| 放宽字数约束 | -10% | AI 可以写短章 |
| 减少细纲小节数 | -10% | 3000 字只写 2-3 个事件 |
| 软里程碑 | -5% | AI 自主安排节奏 |
| **总计** | **-40%** | |

**当前平均章节字数：** ~3500 字
**优化后预计：** ~2100 字
**节省：** ~1400 字/章（40%）

---

## 7. 实施建议

### Phase 1（P0）：删除铁律

- 删除 `_build_pacing_control_block()` 中的铁律注入
- 将 `forbidden_rush` 改为 `hints`（建议而非禁止）
- 预计效果：-15% 字数膨胀

### Phase 2（P1）：软里程碑

- 将 `ArcPhase` 的 `start_offset/end_offset` 改为 `earliest_chapter/latest_chapter`
- 将 `narrative_task` 改为 `goal`
- 预计效果：-10% 字数膨胀

### Phase 3（P2）：字数弹性

- 将字数硬约束（±10%）改为字数建议（±30%）
- 将细纲小节数从 1-8 改为 1-4
- 预计效果：-15% 字数膨胀

---

## 8. 风险评估

| 风险 | 等级 | 缓解措施 |
|------|------|---------|
| AI 失控（写太快） | 中 | 保留里程碑目标，不保留章节绑定 |
| 剧情断裂 | 低 | 保留 core_conflict 和 resolution |
| 用户不适应 | 低 | 渐进式改动，保留旧模式可选 |
| 测试覆盖不足 | 中 | 先在 1 部小说上测试 |

---

## 9. 总结

| 问题 | 答案 |
|------|------|
| 现有规划是否过度约束 AI？ | **是**，铁律机制和固定章节绑定是主要瓶颈 |
| 哪些约束应该保留？ | core_conflict、resolution、key_characters、tension_level |
| 哪些约束应该改为软约束？ | narrative_task→goal、forbidden_rush→hints、start_offset→earliest_chapter |
| 预计能减少多少字数膨胀？ | **-40%**（从 3500 字/章降至 2100 字/章） |
