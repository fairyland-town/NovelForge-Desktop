# NovelForge — 领域术语表

> 本文件是项目的唯一领域语言来源。所有 AI agent 在命名变量、函数、文件、issue 标题时，应使用此处定义的术语，不要使用同义词。

## 核心概念

- **小说（Novel）** — 一个完整的创作项目，包含风格、世界、角色、剧情、章节等全部数据。
- **项目（Project）** — 小说的别名。前端的"小说库"管理多个项目。
- **工作区（Workspace）** — 项目在磁盘上的数据目录，一个项目对应一个工作区。

## 风格系统

- **风格档案（StyleProfile）** — 用户选定的写作风格，包含类型、参考文本、LLM 提取的分析结果。
- **风格分析（StyleAnalysis）** — LLM 从参考文本中提取的三项指标：文风、节奏、特征。
- **类型预设（Genre Preset）** — 预定义的网文风格模板（如"番茄无脑爽文"、"起点硬核玄幻"、"脑洞无限流"）。

## 世界设定

- **世界设定（WorldSetting）** — 小说的世界观架构，包含力量体系、核心规则、历史背景、地理、科技水平、文化特色、世界基调。

## 角色

- **角色（Character）** — 小说中的人物卡片，包含姓名、年龄、性别、性格、职业、能力、背景故事、外貌、动机、阵营、状态、首次出场章节。
- **角色状态（Character Status）** — 角色的当前状态（活跃/死亡/失踪等）。
- **阵营（Faction）** — 角色所属的势力或组织。

## 剧情结构

- **剧情大纲（PlotOutline）** — 小说的整体剧情框架，关联世界和角色，包含卷、幕、故事线。
- **卷（Volume）** — 小说的顶级结构单元，通常按世界/境界/地图切换划分。
- **故事线（StoryArc）** — 一卷内的 50-80 章连贯剧情，有核心冲突、关键角色、结局、状态（planned/active/completed）。
- **故事线阶段（ArcPhase）** — 故事线内的 3-5 个里程碑阶段，有叙事任务和"禁止赶进度"约束。
- **幕（Act）** — 旧版结构单元，保留用于向后兼容。
- **故事线续写（Arc Continuation）** — 在当前大纲完成后无缝创建新的故事线。

## 章节

- **章节大纲（ChapterOutline）** — 单章的剧情骨架，包含 1-4 个场景条目，每个有张力等级（1-5）。
- **场景条目（ChapterOutlineItem）** — 章节大纲中的单个场景片段。
- **章节（Chapter）** — 包含完整正文的章节（3000-5000 字/章），每章独立存储为一个文件。
- **章节元数据（ChapterMeta）** — 不含正文的轻量索引，用于列表展示和检索。
- **章节审查（Chapter Review）** — 5 维自动评分：故事线契合度、连贯性、情节漏洞、角色一致性、过渡自然度。
- **张力等级（Tension Level）** — 1-5 级，衡量场景的紧张程度。

## 长期记忆系统

- **时间线条目（TimelineEntry）** — 每章的记忆记录：摘要、状态变化、场景地点、情绪状态、悬念、待办事项、张力等级。是长期记忆的核心。
- **卷摘要（VolumeSummary）** — 中期记忆，压缩 10-20 章的摘要。
- **故事线摘要（ArcSummary）** — 故事线级别的压缩记忆。
- **小说摘要（NovelSummary）** — 全书摘要（200-400 字）。
- **滑动窗口（Sliding Window）** — 近期章节的上下文窗口，用于生成时保持连贯。
- **智能上下文（Smart Context）** — 基于关键词搜索组装的上下文，辅助章节生成。

## 伏笔系统

- **伏笔（Foreshadowing）** — 剧情中埋下的线索，有内容、埋设章节、状态（open/partially_resolved/resolved/abandoned）、规模（small/medium/large）、目标回收点、相关角色、优先级、来源（AI 检测/手动）。
- **伏笔回收（Foreshadowing Resolution）** — 将已埋伏笔在后续章节中兑现。

## 导演模式

- **导演模式（Director Mode）** — 允许用户自定义主角名、注入临时场景、编辑单章大纲的高级模式。
- **自定义主角名（Custom Lead Names）** — 导演模式下用户指定的主角名字。
- **临时注入（Temp Injection）** — 导演模式下临时插入的场景或剧情。

## 生成配置

- **生成配置（GenerationConfig）** — 每章的生成参数：目标字数、批量大小、导演模式参数。

## 语义搜索

- **语义搜索（Semantic Search）** — 基于 ChromaDB 的向量搜索，用于检索章节上下文。

## Prompt 管理

- **Prompt 模板（Prompt Template）** — 所有 LLM 调用使用的提示词模板，集中管理在 `engine/prompt_manager.py`。
- **Prompt 版本（Prompt Version）** — Prompt 模板的迭代追踪记录。

## 存储

- **本地 JSON 存储（Local JSON Storage）** — 当前的存储方案，所有数据以 JSON 文件存储在磁盘上，无需数据库。
- **存储驱动（Storage Driver）** — 抽象存储接口，当前实现为 `local_json_driver`。

## 架构分层

- **前端层（Frontend）** — Tauri + React 桌面应用，负责 UI 和用户交互。
- **后端层（Backend）** — Python FastAPI 服务，负责业务逻辑和数据管理。
- **引擎层（Engine）** — AI 核心引擎，负责 LLM 调用、Prompt 管理、语义搜索。
- **共享层（Shared）** — Pydantic 数据模型，前后端共用。

## 注册表系统（Registry System）

- **注册表（Registry）** — 事实层数据存储，只记录可观察的事实（谁在哪里、做了什么、关系值多少），不存储推理结果或叙事摘要。每个 Registry 独立管理一类领域数据。
- **状态管理器（StateManager）** — 所有 Registry 的统一入口，负责创建和组装 Registry 实例。采用懒加载模式，每个 Registry 单例。请求级生命周期，通过 workspace + novel_title 隔离。
- **角色注册表（CharacterRegistry）** — 追踪角色状态变化（等级、状态、位置、物品、关系）。
- **故事注册表（StoryRegistry）** — 运行时故事状态层，追踪活跃冲突、已解决冲突、戏剧问题、未来目标。与 StoryArc（规划层）互补，不替代。
- **关系注册表（RelationshipRegistry）** — 独立关系图系统，支持 friend/enemy/love/master/disciple/family 等可扩展关系类型，带数值追踪。与 CharacterState.relationships 共存。
- **势力注册表（FactionRegistry）** — 势力/宗门状态管理（成员、联盟、敌对、影响力、资源）。
- **地点注册表（LocationRegistry）** — 统一地点管理（城市、宗门、秘境、遗迹）。
- **世界注册表（WorldRegistry）** — 世界观动态状态追踪（全局标记、世界事件、世界变量）。

## 事件系统（Event System）

- **事件总线（EventBus）** — 进程内同步事件分发机制。只负责发布和订阅，不做依赖注入。全局单例，在 FastAPI lifespan 中创建。
- **事件（Event）** — 系统中发生的事情的事实通知。使用 Pydantic 模型定义，统一继承 BaseEvent。
- **处理器（Handler）** — 监听特定事件类型并执行响应的函数。每个 Handler 自行从事件数据创建 StateManager，互相独立，失败不影响其他 Handler。
- **章节保存事件（ChapterSaved）** — 章节成功保存后由 StorageDriver 发布。
- **元数据提取事件（MetadataExtracted）** — StateExtractionHandler 从章节内容提取结构化状态后发布，携带 ChapterStateExtraction 数据，驱动所有下游 Registry 更新。

## 三层分离原则

- **事实层（Facts）** — Registry 存储的内容：可观察、可验证的数据（角色在第 128 章出现在黑石城）。
- **叙事层（Narrative）** — Summary 存储的内容：对事实的压缩叙述（本卷讲述了苏尘的成长历程）。
- **推理层（Inference）** — Prompt 生成的内容：基于事实和叙事的实时推断（苏尘当前最可能的目标是什么）。
- 三层不得混合存储。Registry 不存推理结果，Summary 不存原始事实，Prompt 不硬编码状态。
