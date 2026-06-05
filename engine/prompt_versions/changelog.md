# Prompt 版本变更记录

## v1.0.0 (2026-06-03)

### 初始版本
- 基础章节生成 Prompt
- 章节审核 Prompt（五维度评分）
- 伏笔检测 Prompt
- 伏笔回收推荐 Prompt
- 伏笔回收提醒 Prompt

### 核心模板
- `build_stable_system_prompt`: 稳定 System Prompt（Layer 1）
- `build_stable_context_prompt`: 上下文 Prompt（Layer 2）
- `build_chapter_system_prompt`: 章节生成 System Prompt
- `build_chapter_user_prompt`: 章节生成 User Prompt
- `build_chapter_review_prompt`: 章节审核 Prompt
- `build_foreshadowing_detection_prompt`: 伏笔检测 Prompt
- `build_foreshadowing_recommend_prompt`: 伏笔回收推荐 Prompt
- `build_foreshadowing_reminder_block`: 伏笔回收提醒 Prompt

### 设计原则
1. **三层缓存架构**: Layer 1 稳定 System Prompt + Layer 2 上下文 Prompt + Layer 3 动态指令
2. **分层记忆注入**: 全书摘要 > 弧线摘要 > 卷级摘要 > 章级 timeline
3. **节奏控制**: 弧线阶段里程碑 + 张力等级动态调整
4. **伏笔追踪**: 自动检测 + 智能推荐回收点 + 生成时提醒

---

## 版本格式说明

版本号格式: `主版本.次版本.修订版本`

- **主版本**: 大规模 Prompt 重构或架构变更
- **次版本**: 新增 Prompt 模板或重要优化
- **修订版本**: 小幅调整或修复

每次修改 Prompt 模板时，请更新此文件并说明变更内容。
