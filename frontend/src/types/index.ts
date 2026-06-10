/* ──────────────────────────────────────────────
   TypeScript 接口 — 对应后端 shared/schemas.py
   ────────────────────────────────────────────── */

export interface WorldSetting {
  id: string
  name: string
  novel_title: string
  power_system: string[]
  core_rules: string
  historical_background: string
  geography: string[]
  technological_level: string | null
  cultural_features: string[]
  world_tone: string | null
  version: number
  created_at: string
  updated_at: string
}

export interface Character {
  id: string
  world_id: string
  name: string
  age: number | null
  gender: string | null
  personality: string[]
  occupation: string | null
  abilities: string[]
  background_story: string
  appearance: string | null
  motivation: string | null
  faction: string | null
  status: string
  first_appearance_chapter: number | null
  first_appearance_reason: string | null
  version: number
  created_at: string
  updated_at: string
}

export interface Act {
  title: string
  summary: string
  order: number
  planned_chapters: number | null
}

export interface ArcPhase {
  phase_order: number
  title: string
  start_offset: number
  end_offset: number
  narrative_task: string
  forbidden_rush: string
}

export interface StoryArc {
  id: string
  title: string
  summary: string
  order: number
  volume_order: number
  planned_chapters: number
  start_chapter: number
  end_chapter: number | null
  status: 'planned' | 'active' | 'completed'
  core_conflict: string
  key_characters: string[]
  resolution: string
  phases: ArcPhase[]
  emotional_arc: string
  is_last_arc?: boolean
  _phasesCleared?: boolean
}

export interface ArcSummary {
  arc_id: string
  arc_title: string
  start_chapter: number
  end_chapter: number
  summary: string
  key_events: string[]
  character_arcs: string[]
  foreshadowing_planted: string[]
  foreshadowing_resolved: string[]
}

export interface Volume {
  id: string
  title: string
  summary: string
  order: number
  estimated_chapters: number
  division_criteria: string
  arcs: StoryArc[]
  status: 'planned' | 'active' | 'completed'
}

export interface PlotOutline {
  id: string
  world_id: string
  main_characters: string[]
  core_conflict: string
  volumes: Volume[]
  acts: Act[]
  arcs: StoryArc[]
  current_arc_index: number
  theme: string | null
  narrative_perspective: string | null
  version: number
  created_at: string
  updated_at: string
}

/* ── 时间线与记忆系统 ──────────────── */

export interface TimelineEntry {
  chapter_number: number
  summary: string
  state_changes: string
  tension_level: number
  /** 本章结尾场景地点 */
  scene_location?: string
  /** 本章结尾情绪基调 */
  emotional_state?: string
  /** 本章结尾悬念/钩子 */
  cliffhanger?: string
  /** 本章结束时未完成的动作/待解决事项 */
  pending_actions?: string
  /** 版本号 */
  version?: number
  /** 创建时间 */
  created_at?: string
}

/** 卷级摘要 — 每 10-20 章合并一次 */
export interface VolumeSummary {
  volume_number: number
  start_chapter: number
  end_chapter: number
  title: string
  summary: string
  key_events: string[]
}

/** 全书级摘要 — 核心主线 100-200 字 */
export interface NovelSummary {
  title: string
  summary: string
  genre: string
  total_chapters: number
}

/* ── 章内细纲（路线 B） ────────────── */

export interface ChapterOutlineItem {
  order: number
  title: string
  description: string
  tension_level: number
}

export interface ChapterOutline {
  chapter_number: number
  title: string
  items: ChapterOutlineItem[]
  chapter_tension: number
}

/* ── 章节 ──────────────────────────── */

/** 章节元数据 — 不含正文 content，用于列表索引和 localStorage 轻量存储 */
export interface ChapterMeta {
  id: string
  plot_id: string
  act_order: number | null
  arc_id: string | null
  volume_order: number | null
  chapter_number: number
  title: string
  word_count: number
  summary: string | null
  status: string
  version: number
  created_at: string
  updated_at: string
}

/** 完整章节（含正文） */
export interface Chapter extends ChapterMeta {
  content: string
}

/* ── 生成配置 ──────────────────────── */

export interface GenerationConfig {
  target_total_chapters: number | null
  words_per_chapter: number
  batch_size: number

  /* ── 导演模式 ──────────── */
  male_lead_name: string | null
  female_lead_name: string | null
  temp_injection: string | null
}

/* ── 风格分析 ─────────────────────── */

export interface StyleAnalysis {
  writing_style: string
  pacing: string
  characteristics: string
}

export interface StyleProfile {
  genre: string
  raw_text: string
  analysis: StyleAnalysis
  style_prompt: string
  custom_style_input: string
  reference_text: string
  version: number
  created_at: string
  updated_at: string
}

/* ── 章节审核 ──────────────────────── */

/** 审核维度评分 */
export interface ReviewDimension {
  name: string
  score: number
  issues: string[]
}

/** 章节审核结果 */
export interface ReviewResult {
  passed: boolean
  total_score: number
  summary: string
  dimensions: ReviewDimension[]
  chapter_number: number
  checked_at: string
}
