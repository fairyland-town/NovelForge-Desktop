# NovelForge Desktop

## Agent skills

### Issue tracker

GitHub Issues (`fairyland-town/NovelForge-Desktop`). See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage` / `needs-info` / `ready-for-agent` / `ready-for-human` / `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context. See `docs/agents/domain.md`.

## Issue 执行纪律

每个 Issue 必须严格按以下顺序完成，然后停止：

1. **实现** — 编写代码
2. **单元测试** — 编写并运行测试
3. **自测通过** — 确认所有测试通过，无回归
4. **更新 ADR** — 如果实现过程中发现原决策需要调整，更新对应 ADR
5. **停止** — 提交代码，关闭 Issue，等待下一个 Issue

**禁止行为：**
- ❌ 顺手实现下一个 Issue 的内容
- ❌ 提前创建未来模块的骨架或占位代码
- ❌ "既然改了这里，顺便把那边也改了"
- ❌ 跨 Issue 的代码改动（即使看起来很小）

**原因：** 每个 Issue 有明确的边界和依赖关系。跨越边界会引入未经审查的变更，增加回滚难度，破坏 Issue 的可追溯性。
