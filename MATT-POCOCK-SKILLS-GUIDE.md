# Matt Pocock Skills 使用指南

> 本文档保存了 Matt Pocock Skills 的完整说明，供新会话窗口读取。新会话中让 AI 读取此文件即可了解所有 skill 的用法。

## 一、这是什么？

Matt Pocock（知名 TypeScript 培训师）开源的一套 **AI 编程 Agent 技能包**。不是代码库，而是一组 **Markdown 提示词文件**，安装后让 Claude Code 等 AI Agent 获得结构化的工作流程能力。

核心理念：**把软件工程最佳实践编码成可复用的 AI 指令**，让 Agent 不再"凭感觉写代码"，而是按照经过验证的工程方法论工作。

---

## 二、安装位置

```
项目根目录/
├── .agents/skills/                    ← 29 个 skill 的原始文件（所有 Agent 通用格式）
│   ├── diagnose/
│   │   └── SKILL.md                   ← skill 的完整指令
│   ├── grill-with-docs/
│   │   ├── SKILL.md
│   │   ├── CONTEXT-FORMAT.md          ← 附带的格式模板
│   │   └── ADR-FORMAT.md
│   └── ...（27 个同结构文件夹）
│
├── .claude/commands/                  ← Claude Code 专用的斜杠命令入口
│   ├── diagnose.md                    ← 指向 .agents/skills/diagnose/SKILL.md
│   ├── grill-with-docs.md
│   └── ...（29 个 .md 文件）
│
├── CLAUDE.md                          ← Claude Code 主配置（含 Agent skills 配置块）
├── CONTEXT.md                         ← 项目领域术语表（由 /grill-with-docs 维护）
└── docs/
    ├── agents/                        ← Agent 配置文档
    │   ├── issue-tracker.md           ← Issue tracker 使用规范
    │   ├── triage-labels.md           ← 分流标签映射
    │   └── domain.md                  ← 领域文档消费规则
    └── adr/                           ← 架构决策记录（按需创建）
```

---

## 三、29 个 Skill 分类详解

### 📁 工程类（Engineering）

| 命令 | 文件夹 | 用途 |
|------|--------|------|
| `/diagnose` | `.agents/skills/diagnose/` | 系统化调试循环：复现 → 最小化 → 假设 → 插桩 → 修复 → 回归测试 |
| `/grill-with-docs` | `.agents/skills/grill-with-docs/` | **最核心的 skill**。对计划进行"拷问式"访谈，同时自动维护 CONTEXT.md 和 ADR |
| `/improve-codebase-architecture` | `.agents/skills/improve-codebase-architecture/` | 扫描代码库，找出架构问题，给出重构方案 |
| `/prototype` | `.agents/skills/prototype/` | 快速构建一次性原型来验证设计想法 |
| `/setup-matt-pocock-skills` | `.agents/skills/setup-matt-pocock-skills/` | 首次安装后的配置向导 |
| `/tdd` | `.agents/skills/tdd/` | 测试驱动开发：红-绿-重构循环 |
| `/to-issues` | `.agents/skills/to-issues/` | 将计划/PRD 拆分为独立的 GitHub Issues |
| `/to-prd` | `.agents/skills/to-prd/` | 将对话上下文转为 PRD，提交为 GitHub Issue |
| `/triage` | `.agents/skills/triage/` | 用状态机处理 incoming issues |
| `/zoom-out` | `.agents/skills/zoom-out/` | 从系统全局角度解释代码上下文 |
| `/grill-me` | `.agents/skills/grill-me/` | 对计划/设计进行无死角访谈 |

### ⚡ 效率类（Productivity）

| 命令 | 文件夹 | 用途 |
|------|--------|------|
| `/caveman` | `.agents/skills/caveman/` | 超压缩通信，砍掉 75% 的废话 token |
| `/handoff` | `.agents/skills/handoff/` | 将当前对话压缩为交接文档 |
| `/write-a-skill` | `.agents/skills/write-a-skill/` | 创建新的 skill 文件 |

### 🔧 通用类（General）

| 命令 | 文件夹 | 用途 |
|------|--------|------|
| `/review` | `.agents/skills/review/` | 代码审查 |
| `/teach` | `.agents/skills/teach/` | 教学模式 |
| `/design-an-interface` | `.agents/skills/design-an-interface/` | 接口设计辅助 |
| `/qa` | `.agents/skills/qa/` | 质量保证检查 |
| `/request-refactor-plan` | `.agents/skills/request-refactor-plan/` | 生成重构方案 |
| `/ubiquitous-language` | `.agents/skills/ubiquitous-language/` | 建立项目统一术语 |

### 📝 写作类（Writing）

| 命令 | 文件夹 | 用途 |
|------|--------|------|
| `/writing-beats` | `.agents/skills/writing-beats/` | 将内容分解为写作节拍 |
| `/writing-fragments` | `.agents/skills/writing-fragments/` | 管理写作片段 |
| `/writing-shape` | `.agents/skills/writing-shape/` | 规划写作结构 |

### 🛠 杂项（Misc）

| 命令 | 文件夹 | 用途 |
|------|--------|------|
| `/git-guardrails-claude-code` | `.agents/skills/git-guardrails-claude-code/` | 设置 hooks 阻止危险 git 命令 |
| `/migrate-to-shoehorn` | `.agents/skills/migrate-to-shoehorn/` | 迁移 TypeScript 类型断言 |
| `/scaffold-exercises` | `.agents/skills/scaffold-exercises/` | 创建练习目录结构 |
| `/setup-pre-commit` | `.agents/skills/setup-pre-commit/` | 设置 Husky pre-commit hooks |
| `/edit-article` | `.agents/skills/edit-article/` | 文章编辑 |
| `/obsidian-vault` | `.agents/skills/obsidian-vault/` | Obsidian 知识库管理 |

---

## 四、怎么用

### 基本规则

- **不打斜杠** → Agent 正常工作，但会参考 CLAUDE.md 和 CONTEXT.md
- **打了斜杠** → Agent 进入特定工作流

### 日常最常用的 3 个

| 场景 | 输入什么 | 发生什么 |
|------|---------|---------|
| 开始新功能 | `/grill-with-docs 我想做XXX` | Agent 追问你直到需求明确 |
| 写完代码检查 | `/review` | 帮你审查代码质量 |
| 代码变乱了 | `/improve-codebase-architecture` | 全局扫描，告诉你哪里该重构 |

### 按场景选命令

| 你想做什么 | 用什么 |
|-----------|--------|
| 对齐需求再写代码 | `/grill-with-docs` |
| 先写测试再实现 | `/tdd` |
| 修 bug | `/diagnose` |
| 审查代码 | `/review` |
| 分析架构问题 | `/improve-codebase-architecture` |
| 拆分任务为 Issues | `/to-issues` |
| 生成 PRD 文档 | `/to-prd` |
| 理解某段代码 | `/zoom-out` |
| 省 token 快速对话 | `/caveman` |
| 交接给另一个 Agent | `/handoff` |

### 典型工作流

```
1. 想做新功能   → /grill-with-docs 我想做XXX
2. 需求明确了   → 直接打字说需求，Agent 写代码
3. 写完了       → /review 帮我审查
4. 想拆分任务   → /to-issues
5. 遇到 bug     → /diagnose
6. 代码变乱了   → /improve-codebase-architecture
```

---

## 五、换项目怎么用

Skills 是**项目级安装**的，换项目需要重新安装：

```bash
# 在新项目目录下运行
cd /你的新项目目录
npx skills@latest add mattpocock/skills
```

安装后运行 `/setup-matt-pocock-skills` 配置新项目的 issue tracker 和领域文档。

---

## 六、隐私安全

- **本质**：纯 Markdown 提示词文件，不包含可执行代码
- **数据流向**：所有操作在本地进行，不向外部服务器发送数据
- **安全扫描**：安装时自动通过 3 方安全评估（Gen、Socket、Snyk），全部 Safe
- **开源透明**：`https://github.com/mattpocock/skills`
- **注意**：配置为 GitHub Issues 后，`/to-prd`、`/to-issues` 会通过 `gh` CLI 向 GitHub 创建 issue

---

## 七、新会话快速启动

在新会话窗口中输入：

```
读取 MATT-POCOCK-SKILLS-GUIDE.md，然后教我怎么用这些 skill
```

AI 会读取这个文件并指导你使用。
