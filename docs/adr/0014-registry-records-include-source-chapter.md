# ADR-014: 所有 Registry 变更记录必须包含来源章节

## 状态

已接受

## 背景

Registry 系统记录小说的状态变化（角色变化、关系变化、冲突进展等）。这些数据会被多个消费者使用：
- **Director AI** — 分析故事进展，决定下一章方向
- **状态回滚** — 发现提取错误时，回退到指定章节的状态
- **剧情审计** — 追踪某个状态是在哪一章、因为什么事件产生的
- **错误修复** — 定位问题数据的来源

如果变更记录不包含来源信息，这些场景都无法实现。

## 决策

所有 Registry 变更记录必须包含以下元数据：

```python
{
    "chapter_number": 128,           # 必须：来源章节号
    "source": "metadata_extraction", # 必须：变更来源（metadata_extraction / manual / import）
    "timestamp": "2026-06-06T...",   # 可选但推荐：变更时间
    "data": {}                       # 实际变更数据
}
```

`chapter_number` 是必须字段，不可省略。

`source` 字段的取值：
- `metadata_extraction` — 由 ChapterSaved 事件自动触发的元数据提取
- `manual` — 用户手动修改
- `import` — 数据导入
- `migration` — 架构迁移

## 后果

- **正面**：支持状态回滚、剧情审计、错误定位、Director AI 分析
- **负面**：每条记录增加少量元数据开销（可忽略）
- **正面**：为未来的"剧情时间线回放"功能奠定数据基础
