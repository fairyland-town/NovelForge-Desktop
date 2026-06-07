# ADR-012: 事件驱动的自动状态更新管线

## 状态

已接受

## 背景

当前的章节保存后的状态更新流程是**手动调用链**：

```
archive.py 保存章节
    ↓
手动调用 _do_extraction()
    ↓
手动调用 CharacterRegistry.apply_extraction()
    ↓
手动调用 ForeshadowingService 更新伏笔
```

问题：
1. **入口分散** — `archive.py` 和 `generation_service.py` 都有保存路径，状态更新逻辑容易遗漏
2. **耦合严重** — 路由层直接依赖具体的 Registry 和 Service
3. **扩展困难** — 新增 Registry（StoryRegistry、RelationshipRegistry）需要修改所有保存入口
4. **职责不清** — 路由层同时负责 HTTP 处理和业务逻辑编排

## 决策

引入事件驱动架构，将状态更新从"手动调用"改为"事件驱动"：

```
StorageDriver.save_chapter()
    ↓ (保存成功后)
EventBus.publish(ChapterSaved)
    ↓
StateExtractionHandler → MetadataExtracted
    ↓
CharacterHandler | ForeshadowHandler | StoryHandler
```

关键设计决策：
- **事件发布点**：StorageDriver 内部（保证 100% 覆盖所有保存路径）
- **EventBus 模式**：纯同步（桌面应用场景，无网络 I/O）
- **Handler 隔离**：每个 Handler 自行创建 StateManager，互相独立，失败不影响其他 Handler
- **EventBus 初始化**：FastAPI lifespan 全局创建，不做依赖注入
- **提取只做一次**：StateExtractionHandler 调用 LLM 提取一次，结果通过 MetadataExtracted 事件广播给所有下游 Handler

## 后果

- **正面**：新增 Registry 只需添加新 Handler，不修改现有代码
- **正面**：保存入口与状态更新完全解耦
- **正面**：Handler 可以独立测试
- **负面**：引入间接层，调试时需要追踪事件流
- **缓解**：EventBus 同步执行，调用栈可追踪
