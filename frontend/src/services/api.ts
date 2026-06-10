/* ──────────────────────────────────────────────
   API 客户端 — 封装后端生成接口
   ────────────────────────────────────────────── */

import type {
  ArcPhase,
  ArcSummary,
  Chapter,
  ChapterOutline,
  Character,
  PlotOutline,
  ReviewResult,
  StoryArc,
  StyleProfile,
  TimelineEntry,
  Volume,
  WorldSetting,
} from '../types'
import { getApiBase } from '../lib/tauri'

const API_BASE = getApiBase()
const BASE = `${API_BASE}/api/generate`

/* ── 工作区（Workspace）管理 ────────────────── */

const WORKSPACE_STORAGE_KEY = 'novel_active_project'

/** 从 localStorage 读取当前工作区 ID。 */
function getWorkspaceId(): string {
  return localStorage.getItem(WORKSPACE_STORAGE_KEY) ?? ''
}

/** 将工作区 ID 编码为 ISO-8859-1 安全的 header 值 */
function getWorkspaceHeader(): string {
  return encodeURIComponent(getWorkspaceId())
}

/** 获取当前小说标题（用于后端子文件夹隔离）。 */
function getNovelTitle(): string {
  try {
    const raw = localStorage.getItem(getProgressKey())
    if (raw) {
      const parsed = JSON.parse(raw)
      return parsed?.state?.novel_title || ''
    }
  } catch {
    // ignore
  }
  return ''
}

/** 获取当前 localStorage key（与项目 ID 挂钩）。 */
function getProgressKey(): string {
  const id = localStorage.getItem(WORKSPACE_STORAGE_KEY)?.trim()
  return id ? `novel_factory_progress_${id}` : 'novel_factory_progress'
}

/**
 * 深度清洗所有字符串字段中的 ```json / ``` 标记——
 * 后端 _parse_json 降级时可能把包含代码块标记的原始 LLM 文本塞入字符串字段。
 */
function deepCleanJsonMarkers<T>(data: T): T {
  if (typeof data === 'string') {
    return data
      .replace(/```json\s*/g, '')
      .replace(/```\s*/g, '')
      .trim() as unknown as T
  }
  if (Array.isArray(data)) {
    return data.map(deepCleanJsonMarkers) as unknown as T
  }
  if (data !== null && typeof data === 'object') {
    const cleaned: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(data as Record<string, unknown>)) {
      cleaned[k] = deepCleanJsonMarkers(v)
    }
    return cleaned as T
  }
  return data
}

async function post<T>(url: string, body: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Workspace-ID': getWorkspaceHeader(),
        'X-Novel-Title': encodeURIComponent(getNovelTitle()),
      },
      body: JSON.stringify(body),
    })
  } catch (fetchErr) {
    console.error('[API] fetch 失败:', url, fetchErr)
    throw new Error(`网络请求失败: ${fetchErr instanceof Error ? fetchErr.message : String(fetchErr)}`)
  }
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    throw new Error(detail)
  }
  const raw: T = await res.json()
  return deepCleanJsonMarkers(raw)
}

async function patch<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    throw new Error(detail)
  }
  const raw: T = await res.json()
  return deepCleanJsonMarkers(raw)
}


/* ── 世界观 ─────────────────────────────────── */

export function generateWorld(prompt: string, styleHint = '', styleProfile?: StyleProfile) {
  return post<WorldSetting>(`${BASE}/world`, {
    prompt,
    style_hint: styleHint,
    style_profile: styleProfile ?? null,
  })
}

/* ── 角色 ───────────────────────────────────── */

export function generateCharacter(
  worldSetting: WorldSetting,
  characterHint: string,
  styleProfile?: StyleProfile,
  plotOutline?: PlotOutline | null,
  existingCharacters?: Character[],
) {
  return post<Character>(`${BASE}/character`, {
    world_setting: worldSetting,
    character_hint: characterHint,
    style_profile: styleProfile ?? null,
    plot_outline: plotOutline ?? null,
    existing_characters: existingCharacters ?? [],
  })
}

/* ── 批量主角生成 ──────────────────────────── */

export function generateBatchCharacters(
  worldSetting: WorldSetting,
  names: string[],
  styleProfile?: StyleProfile,
  plotOutline?: PlotOutline | null,
  existingCharacters?: Character[],
) {
  return post<Character[]>(`${BASE}/characters/batch`, {
    world_setting: worldSetting,
    names,
    style_profile: styleProfile ?? null,
    plot_outline: plotOutline ?? null,
    existing_characters: existingCharacters ?? [],
  })
}

/* ── 配角生成 ──────────────────────────────── */

export function generateExtraCharacter(
  worldSetting: WorldSetting,
  characterHint: string,
  styleProfile?: StyleProfile,
  plotOutline?: PlotOutline | null,
  existingCharacters?: Character[],
) {
  return post<Character>(`${BASE}/character/extra`, {
    world_setting: worldSetting,
    character_hint: characterHint,
    style_profile: styleProfile ?? null,
    plot_outline: plotOutline ?? null,
    existing_characters: existingCharacters ?? [],
  })
}

/* ── 剧情大纲 ───────────────────────────────── */


export function generatePlot(
  worldSetting: WorldSetting,
  characters: Character[],
  plotHint: string,
  styleProfile?: StyleProfile,
  targetTotalChapters?: number | null,
) {
  return post<PlotOutline>(`${BASE}/plot`, {
    world_setting: worldSetting,
    characters,
    plot_hint: plotHint,
    style_profile: styleProfile ?? null,
    target_total_chapters: targetTotalChapters ?? null,
  })
}

/* ── 弧线冲突解决检查 ─────────────────────── */

export interface ArcResolutionCheckResponse {
  resolved: boolean
  reason: string
}

export function checkArcResolution(
  arcCoreConflict: string,
  arcResolution: string,
  timeline: { chapter_number: number; summary: string }[],
) {
  return post<ArcResolutionCheckResponse>(`${BASE}/arc_resolution_check`, {
    arc_core_conflict: arcCoreConflict,
    arc_resolution: arcResolution,
    timeline,
  })
}

/* ── 为指定卷生成弧线 ─────────────────────── */

export interface ArcsForVolumeResponse {
  arcs: {
    title: string
    summary: string
    planned_chapters: number
    core_conflict: string
    key_characters: string[]
    resolution: string
    emotional_arc: string
    foreshadowing_to_resolve: string[]
    foreshadowing_to_plant: string[]
    phases: {
      phase_order: number
      title: string
      start_offset: number
      end_offset: number
      narrative_task: string
      forbidden_rush: string
    }[]
  }[]
}

export function generateArcsForVolume(
  volume: Volume,
  worldSetting: WorldSetting,
  characters: Character[],
  targetTotalChapters: number,
  novelSummary: { summary: string } | null,
  arcSummaries: ArcSummary[],
  timeline: { chapter_number: number; summary: string }[],
  volumeOrder: number,
  estimatedChapters: number,
  startChapter: number = 1,
  allVolumes: { order: number; title: string; summary: string; estimated_chapters: number }[] = [],
) {
  return post<ArcsForVolumeResponse>(`${BASE}/arcs_for_volume`, {
    volume,
    world_setting: worldSetting,
    characters,
    target_total_chapters: targetTotalChapters,
    novel_summary: novelSummary,
    arc_summaries: arcSummaries,
    timeline,
    volume_order: volumeOrder,
    estimated_chapters: estimatedChapters,
    start_chapter: startChapter,
    all_volumes: allVolumes,
  })
}

/* ── 为单个弧线生成阶段里程碑 ─────────── */

export function generatePhasesForArc(
  arc: StoryArc,
  worldSetting: WorldSetting,
  characters: Character[],
  styleProfile?: StyleProfile,
) {
  return post<ArcPhase[]>(`${BASE}/phases_for_arc`, {
    arc,
    world_setting: worldSetting,
    characters,
    style_profile: styleProfile ?? null,
  })
}

/* ── 章内细纲生成（路线 B 第一步） ─────────── */

export function generateChapterOutline(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  previousSummary = '',
  chapterNumber = 1,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  targetTotalChapters: number | null = null,
  wordsPerChapter = 3000,
  volumeSummaries: { volume_number: number; title: string; summary: string }[] = [],
  novelSummary: { summary: string } | null = null,
  arcSummaries: { arc_id: string; summary: string }[] = [],
  currentArc: { title: string; core_conflict: string; resolution: string } | null = null,
) {
  return post<ChapterOutline>(`${BASE}/chapter_outline`, {
    world_setting: worldSetting,
    characters,
    plot_outline: plotOutline,
    previous_summary: previousSummary,
    chapter_number: chapterNumber,
    style_profile: styleProfile ?? null,
    timeline,
    target_total_chapters: targetTotalChapters,
    words_per_chapter: wordsPerChapter,
    volume_summaries: volumeSummaries,
    novel_summary: novelSummary,
    arc_summaries: arcSummaries,
    current_arc: currentArc,
  })
}

/* ── 基于细纲扩写正文（路线 B 第二步） ──── */

export function generateChapterFromOutline(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  previousSummary: string,
  chapterNumber: number,
  chapterOutline: ChapterOutline,
  targetTotalChapters: number | null = null,
  wordsPerChapter = 3000,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  tempInjection?: string | null,
  volumeSummaries: { volume_number: number; title: string; summary: string }[] = [],
  novelSummary: { summary: string } | null = null,
  arcSummaries: { arc_id: string; summary: string }[] = [],
  currentArc: { title: string; core_conflict: string; resolution: string } | null = null,
) {
  return post<Chapter>(`${BASE}/chapter_from_outline`, {
    world_setting: worldSetting,
    characters,
    plot_outline: plotOutline,
    previous_summary: previousSummary,
    chapter_number: chapterNumber,
    chapter_outline: chapterOutline,
    target_total_chapters: targetTotalChapters,
    words_per_chapter: wordsPerChapter,
    style_profile: styleProfile ?? null,
    timeline,
    temp_injection: tempInjection ?? null,
    volume_summaries: volumeSummaries,
    novel_summary: novelSummary,
    arc_summaries: arcSummaries,
    current_arc: currentArc,
  })
}

/* ── 批量细纲生成（路线 B 第一步批量版） ──── */

export function generateBatchOutlines(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  startChapter: number,
  batchSize: number,
  previousSummary: string,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  targetTotalChapters: number | null = null,
  wordsPerChapter = 3000,
  volumeSummaries: { volume_number: number; title: string; summary: string }[] = [],
  novelSummary: { summary: string } | null = null,
  arcSummaries: { arc_id: string; summary: string }[] = [],
  currentArc: { title: string; core_conflict: string; resolution: string } | null = null,
) {
  return post<ChapterOutline[]>(`${BASE}/batch-outlines`, {
    world_setting: worldSetting,
    characters,
    plot_outline: plotOutline,
    start_chapter: startChapter,
    batch_size: batchSize,
    previous_summary: previousSummary,
    style_profile: styleProfile ?? null,
    timeline,
    target_total_chapters: targetTotalChapters,
    words_per_chapter: wordsPerChapter,
    volume_summaries: volumeSummaries,
    novel_summary: novelSummary,
    arc_summaries: arcSummaries,
    current_arc: currentArc,
  })
}

/* ── 批量扩写（逐章顺序流式 — SSE） ──── */

export interface BatchExpandCallbacks {
  onChunk: (content: string, chapterNumber: number) => void
  onChapterStart: (chapterNumber: number, title: string) => void
  onChapterDone: (chapter: Chapter) => void
  onDone: (chapters: Chapter[]) => void
  onError: (message: string) => void
}

export async function generateBatchExpand(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  startChapter: number,
  chapterOutlines: ChapterOutline[],
  previousSummary: string,
  callbacks: BatchExpandCallbacks,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  targetTotalChapters: number | null = null,
  wordsPerChapter = 3000,
  volumeSummaries: { volume_number: number; title: string; summary: string }[] = [],
  novelSummary: { summary: string } | null = null,
  arcSummaries: { arc_id: string; summary: string }[] = [],
  currentArc: { title: string; core_conflict: string; resolution: string } | null = null,
): Promise<void> {
  const { onChunk, onChapterStart, onChapterDone, onDone, onError } = callbacks

  const res = await fetch(`${BASE}/batch-expand`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
    body: JSON.stringify({
      world_setting: worldSetting,
      characters,
      plot_outline: plotOutline,
      start_chapter: startChapter,
      chapter_outlines: chapterOutlines,
      previous_summary: previousSummary,
      style_profile: styleProfile ?? null,
      timeline,
      target_total_chapters: targetTotalChapters,
      words_per_chapter: wordsPerChapter,
      volume_summaries: volumeSummaries,
      novel_summary: novelSummary,
      arc_summaries: arcSummaries,
      current_arc: currentArc,
    }),
  })

  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    onError(detail)
    return
  }

  const reader = res.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue

        try {
          const data = JSON.parse(trimmed.slice(6))
          switch (data.type) {
            case 'chunk':
              onChunk(data.content, data.chapter_number)
              break
            case 'chapter_start':
              onChapterStart(data.chapter_number, data.title)
              break
            case 'chapter_done':
              onChapterDone(data.chapter)
              break
            case 'done':
              onDone(data.chapters)
              break
            case 'error':
              onError(data.message)
              break
          }
        } catch {
          // 跳过解析失败的 SSE 行
        }
      }
    }
  } finally {
    // flush TextDecoder 剩余字节，防止流末尾多字节字符丢失
    const tail = decoder.decode()
    if (tail) {
      const lines = (buffer + tail).split('\n')
      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue
        try {
          const data = JSON.parse(trimmed.slice(6))
          switch (data.type) {
            case 'chunk':
              onChunk(data.content, data.chapter_number)
              break
            case 'chapter_start':
              onChapterStart(data.chapter_number, data.title)
              break
            case 'chapter_done':
              onChapterDone(data.chapter)
              break
            case 'done':
              onDone(data.chapters)
              break
            case 'error':
              onError(data.message)
              break
          }
        } catch { /* 跳过 */ }
      }
    }
    reader.releaseLock()
  }
}

/* ── 章节（非流式，原有） ─────────────────── */

export function generateChapter(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  previousSummary = '',
  chapterNumber = 1,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  targetTotalChapters: number | null = null,
) {
  return post<Chapter>(`${BASE}/chapter`, {
    world_setting: worldSetting,
    characters,
    plot_outline: plotOutline,
    previous_summary: previousSummary,
    chapter_number: chapterNumber,
    style_profile: styleProfile ?? null,
    timeline,
    target_total_chapters: targetTotalChapters,
  })
}

/* ── 本书简介生成（在剧情大纲与书名之间） ──── */

export interface BookDescriptionResponse {
  description: string
}

/** 基于世界观、风格、角色和可选剧情大纲，AI 一键生成本书简介（150~300 字封底文案风格）。 */
export function generateBookDescription(
  worldSetting: WorldSetting,
  styleProfile: StyleProfile | null,
  characters: Character[],
  plotOutline: PlotOutline | null,
) {
  return post<BookDescriptionResponse>(`${BASE}/book_description`, {
    world_setting: worldSetting,
    style_profile: styleProfile ?? null,
    characters,
    plot_outline: plotOutline,
  })
}

/* ── 剧情脑洞推演（第四步：一键智能推演大纲） ──── */


export interface StoryOutlineIdeaResponse {
  idea: string
}

export function generateStoryOutlineIdea(
  worldDescription: string,
  characters: Character[],
  targetChapters?: string,
) {
  return post<StoryOutlineIdeaResponse>(`${BASE}/story_outline_idea`, {
    world_description: worldDescription,
    characters,
    target_chapters: targetChapters ?? '300',
  })
}

/* ── 随机脑洞 (Few-Shot) ──────────────────── */

export interface RandomIdeaResponse {
  idea: string
}

export function generateRandomIdea(examples: string[]) {
  return post<RandomIdeaResponse>(`${BASE}/random_idea`, { examples })
}

/* ── 「爆款风格」AI 脑洞生成（完整结构化）── */

export interface RandomIdeaFullResponse {
  idea: {
    id: string
    name: string
    emoji: string
    description: string
    targetPresetId: string
    world_description: string
  }
}

/** 基于三大爆款预设，AI 随机选择一个风格生成完整的结构化脑洞（含 name/emoji/description/targetPresetId/world_description）。 */
export function generateRandomIdeaFull(presetContext: string, preferredStyle?: string) {
  return post<RandomIdeaFullResponse>(`${BASE}/random_idea_full`, {
    preset_context: presetContext,
    preferred_style: preferredStyle || undefined,
  })
}

/* ── 脑洞灵感库（RANDOM_IDEAS）消耗与补货 ── */

const INSPIRATIONS_BASE = `${API_BASE}/api/inspirations`

export interface IdeaItemData {
  id: string
  name: string
  emoji: string
  description: string
  targetPresetId: string
  world_description: string
}

/** 获取后端动态管理的脑洞灵感库完整列表 */
export async function fetchIdeas(): Promise<{ ideas: IdeaItemData[] }> {
  try {
    const r = await fetch(INSPIRATIONS_BASE + '/ideas', {
      headers: { 'X-Workspace-ID': getWorkspaceHeader(), 'X-Novel-Title': encodeURIComponent(getNovelTitle()) },
    })
    if (!r.ok) {
      console.warn('[fetchIdeas] API 返回非 200:', r.status, r.statusText)
      return { ideas: [] }
    }
    const data = await r.json()
    if (!data || !Array.isArray(data.ideas)) {
      console.warn('[fetchIdeas] API 返回格式异常:', data)
      return { ideas: [] }
    }
    return data
  } catch (err) {
    console.warn('[fetchIdeas] 网络请求失败:', err)
    return { ideas: [] }
  }
}

/** 消耗一条脑洞，触发后台异步 AI 补货 */
export function consumeIdea(id: string, style: string) {
  return post<{ ok: boolean; message: string }>(INSPIRATIONS_BASE + '/consume', { id, style })
}


/* ── 时间线记忆提取 ──────────────────────── */

export function generateTimelineUpdate(
  chapterContent: string,
  chapterNumber: number,
  worldSetting: WorldSetting,
  characters: Character[],
) {
  return post<TimelineEntry>(`${BASE}/timeline_update`, {
    chapter_content: chapterContent,
    chapter_number: chapterNumber,
    world_setting: worldSetting,
    characters,
  })
}

/** 审核新生成的章节质量 + 一致性校验（合并为单次调用） */
export function reviewChapter(
  chapterContent: string,
  chapterNumber: number,
  recentSummaries: string,
  arcContext: string,
  characterStates: string,
  worldRules: string,
  recentTimeline: string = '',
) {
  return post<{ review: ReviewResult; consistency: { consistent: boolean; issues: unknown[] } }>(
    `${BASE}/review_chapter`,
    {
      chapter_content: chapterContent,
      chapter_number: chapterNumber,
      recent_summaries: recentSummaries,
      arc_context: arcContext,
      character_states: characterStates,
      world_rules: worldRules,
      recent_timeline: recentTimeline,
    },
  )
}

/* ── 后端物理存档（企业级双保险） ─────────── */
const ARCHIVE_BASE = `${API_BASE}/api/archive`

/**
 * 枚举当前 Store 状态，推送到后端写入 current_draft.json。
 */
export function saveDraftToBackend(state: {
  step: number
  style: unknown
  world: unknown
  world_description: string
  characters: unknown[]
  plot: unknown
  plot_idea: string
  chapter: unknown
  chapters: unknown[]
  timeline: unknown[]
  novel_title: string
  maxUnlockedStep: number
  chapterOutline: unknown
  generationConfig: unknown
  male_lead_name: string | null
  female_lead_name: string | null
  temp_injection: string | null
  world_style_hint: string
  character_extra_hint: string
  plot_hint: string
  chapter_prev_summary: string
  sourceInspirationId: string
  book_description?: string
  volumes?: unknown[]
  arcs?: unknown[]
  arcSummaries?: unknown[]
  currentArcIndex?: number
  foreshadowing?: unknown[]
  isCompleted?: boolean
  isCompleting?: boolean
}) {
  return post<{ ok: boolean }>(`${ARCHIVE_BASE}/save`, {
    step: state.step,
    style: state.style ?? null,
    world: state.world ?? null,
    world_description: state.world_description,
    characters: state.characters,
    plot: state.plot ?? null,
    plot_idea: state.plot_idea,
    chapter: state.chapter ?? null,
    chapters: state.chapters,
    timeline: state.timeline,
    novel_title: state.novel_title,
    max_unlocked_step: state.maxUnlockedStep,
    chapter_outline: state.chapterOutline ?? null,
    generation_config: state.generationConfig ?? null,
    male_lead_name: state.male_lead_name,
    female_lead_name: state.female_lead_name,
    temp_injection: state.temp_injection,
    world_style_hint: state.world_style_hint,
    character_extra_hint: state.character_extra_hint,
    plot_hint: state.plot_hint,
    chapter_prev_summary: state.chapter_prev_summary,
    source_inspiration_id: state.sourceInspirationId,
    book_description: state.book_description ?? '',
    volumes: state.volumes ?? [],
    arcs: state.arcs ?? [],
    arc_summaries: state.arcSummaries ?? [],
    current_arc_index: state.currentArcIndex ?? 0,
    foreshadowing: state.foreshadowing ?? [],
    is_completed: state.isCompleted ?? false,
    is_completing: state.isCompleting ?? false,
  })
}

/** 从后端物理草稿箱加载整本书的快照。 */
export function loadDraftFromBackend() {
  return fetch(`${ARCHIVE_BASE}/load`, {
    headers: { 'X-Workspace-ID': getWorkspaceHeader(), 'X-Novel-Title': encodeURIComponent(getNovelTitle()) },
  }).then((r) => {
    if (!r.ok) throw new Error('加载草稿失败')
    return r.json() as Promise<{ draft: Record<string, unknown> | null }>
  })
}

/** 增量存档 — 只发送变化的字段，后端合并到已有草稿。 */
export function saveDraftIncremental(changedFields: Record<string, unknown>) {
  return patch<{ ok: boolean }>(`${ARCHIVE_BASE}/save`, changedFields)
}

/** 小说正式完结，删除后端物理草稿 + 阅后即焚。
 *
 * @param sourceInspirationId 开书时消耗的脑洞灵感 ID，传入后后端会物理删除该脑洞
 */
export function finalizeDraftBackend(sourceInspirationId?: string) {
  return post<{ ok: boolean }>(`${ARCHIVE_BASE}/finalize`, {
    source_inspiration_id: sourceInspirationId ?? '',
  })
}

/** 删除整个工作区目录（物理文件彻底清除）。 */
export async function deleteWorkspaceBackend(workspaceId: string): Promise<void> {
  const res = await fetch(`${ARCHIVE_BASE}/workspace`, {
    method: 'DELETE',
    headers: { 'X-Workspace-ID': workspaceId },
  })
  if (!res.ok) throw new Error('删除工作区失败')
}

/* ── 按章存取（百万字长篇核心） ──────────────────────────── */

/** 获取所有章节的元数据列表（不含 content）。 */
export async function fetchChapterMetaList(): Promise<{ chapters: Record<string, unknown>[] }> {
  try {
    const r = await fetch(`${ARCHIVE_BASE}/chapters`, {
      headers: { 'X-Workspace-ID': getWorkspaceHeader(), 'X-Novel-Title': encodeURIComponent(getNovelTitle()) },
    })
    if (!r.ok) {
      console.error(`[API] fetchChapterMetaList 失败: ${r.status} ${r.statusText}`)
      return { chapters: [] }
    }
    const data = await r.json()
    return data?.chapters ? data : { chapters: [] }
  } catch (e) {
    console.error('[API] fetchChapterMetaList 网络异常:', e)
    return { chapters: [] }
  }
}

/** 加载单章正文。 */
export async function fetchChapterContent(chapterNumber: number): Promise<Record<string, unknown> | null> {
  try {
    const r = await fetch(`${ARCHIVE_BASE}/chapter/${chapterNumber}`, {
      headers: { 'X-Workspace-ID': getWorkspaceHeader(), 'X-Novel-Title': encodeURIComponent(getNovelTitle()) },
    })
    if (!r.ok) {
      console.error(`[API] fetchChapterContent(${chapterNumber}) 失败: ${r.status} ${r.statusText}`)
      return null
    }
    const data = await r.json()
    return data?.chapter ?? null
  } catch (e) {
    console.error(`[API] fetchChapterContent(${chapterNumber}) 网络异常:`, e)
    return null
  }
}

/** 删除指定章节及其后端文件。 */
export async function deleteChapterApi(chapterNumber: number): Promise<void> {
  const res = await fetch(`${ARCHIVE_BASE}/chapter/${chapterNumber}`, {
    method: 'DELETE',
    headers: {
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
  })
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    throw new Error(detail)
  }
}

/** 保存单章正文到后端。 */
export function saveChapterContent(chapterNumber: number, chapterData: unknown) {
  return post<{ ok: boolean }>(`${ARCHIVE_BASE}/chapter/${chapterNumber}`, chapterData)
}

/** 导出章节为 txt 文件（用户明确请求时调用）。 */
export function exportChapterTxt(chapterNumber: number, chapterData: unknown) {
  return post<{ ok: boolean }>(`${ARCHIVE_BASE}/chapter/${chapterNumber}/export-txt`, chapterData)
}

/** 获取章节元数据缓存（后台 extract_chapter_metadata 生成）。 */
export async function fetchChapterMetadata(chapterNumber: number): Promise<Record<string, unknown> | null> {
  try {
    const r = await fetch(`${ARCHIVE_BASE}/chapter/${chapterNumber}/metadata`, {
      headers: {
        'X-Workspace-ID': getWorkspaceHeader(),
        'X-Novel-Title': encodeURIComponent(getNovelTitle()),
      },
    })
    if (r.status === 202 || r.status === 404) return null // 正在生成中 / 尚未生成
    if (!r.ok) return null
    return await r.json()
  } catch {
    return null
  }
}

/** 删除单章正文。 */
export function deleteChapterContent(chapterNumber: number) {
  return post<{ ok: boolean }>(`${ARCHIVE_BASE}/chapter/${chapterNumber}`, {})
}

/* ── 书名重新生成 ───────────────────────── */

export function generateNovelTitle(
  worldSetting: WorldSetting,
  styleProfile: StyleProfile | null,
  characters: Character[],
  plotOutline: PlotOutline | null,
) {
  return post<{ title: string }>(`${BASE}/novel_title`, {
    world_setting: worldSetting,
    style_profile: styleProfile ?? null,
    characters,
    plot_outline: plotOutline ?? null,
  })
}

/* ── 风格分析 ───────────────────────────── */

export function analyzeStyle(genre: string, rawText: string) {
  return post<StyleProfile>(`${BASE}/analyze/style`, {
    genre,
    raw_text: rawText,
  })
}

/* ── 章节流式生成（SSE / 打字机效果） ────── */

export interface StreamCallbacks {
  onChunk: (text: string) => void
  onDone: (title: string, wordCount: number) => void
  onError: (message: string) => void
}

export async function fetchChapterStream(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  previousSummary: string,
  chapterNumber: number,
  callbacks: StreamCallbacks,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  targetTotalChapters: number | null = null,
  wordsPerChapter = 3000,
  volumeSummaries: { volume_number: number; title: string; summary: string }[] = [],
  novelSummary: { summary: string } | null = null,
  arcSummaries: { arc_id: string; summary: string }[] = [],
  currentArc: Record<string, unknown> | null = null,
  tempInjection?: string | null,
): Promise<void> {
  const { onChunk, onDone, onError } = callbacks

  const res = await fetch(`${BASE}/chapter/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
    body: JSON.stringify({
      world_setting: worldSetting,
      characters,
      plot_outline: plotOutline,
      previous_summary: previousSummary,
      chapter_number: chapterNumber,
      style_profile: styleProfile ?? null,
      timeline,
      target_total_chapters: targetTotalChapters,
      words_per_chapter: wordsPerChapter,
      volume_summaries: volumeSummaries,
      novel_summary: novelSummary,
      arc_summaries: arcSummaries,
      current_arc: currentArc,
      temp_injection: tempInjection ?? null,
    }),
  })

  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    onError(detail)
    return
  }

  const reader = res.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      // 保留最后不完整的一行到下次解析
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue

        try {
          const data = JSON.parse(trimmed.slice(6))
          switch (data.type) {
            case 'chunk':
              onChunk(data.content)
              break
            case 'done':
              onDone(data.title, data.word_count)
              break
            case 'error':
              onError(data.message)
              break
          }
        } catch {
          // 跳过解析失败的 SSE 行
        }
      }
    }
  } finally {
    // flush TextDecoder 剩余字节，防止流末尾多字节字符丢失
    const tail = decoder.decode()
    if (tail) {
      const lines = (buffer + tail).split('\n')
      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue
        try {
          const data = JSON.parse(trimmed.slice(6))
          if (data.type === 'chunk') onChunk(data.content)
          else if (data.type === 'done') onDone(data.title, data.word_count)
          else if (data.type === 'error') onError(data.message)
        } catch { /* 跳过 */ }
      }
    }
    reader.releaseLock()
  }
}

/* ── 基于细纲扩写正文（流式 / SSE 打字机效果） ──── */

export async function fetchChapterFromOutlineStream(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  previousSummary: string,
  chapterNumber: number,
  chapterOutline: ChapterOutline,
  callbacks: StreamCallbacks,
  targetTotalChapters: number | null = null,
  wordsPerChapter = 3000,
  styleProfile?: StyleProfile,
  timeline: TimelineEntry[] = [],
  tempInjection?: string | null,
  volumeSummaries: { volume_number: number; title: string; summary: string }[] = [],
  novelSummary: { summary: string } | null = null,
  arcSummaries: { arc_id: string; summary: string }[] = [],
  currentArc: Record<string, unknown> | null = null,
): Promise<void> {
  const { onChunk, onDone, onError } = callbacks

  const res = await fetch(`${BASE}/chapter_from_outline/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
    body: JSON.stringify({
      world_setting: worldSetting,
      characters,
      plot_outline: plotOutline,
      previous_summary: previousSummary,
      chapter_number: chapterNumber,
      chapter_outline: chapterOutline,
      target_total_chapters: targetTotalChapters,
      words_per_chapter: wordsPerChapter,
      style_profile: styleProfile ?? null,
      timeline,
      temp_injection: tempInjection ?? null,
      volume_summaries: volumeSummaries,
      novel_summary: novelSummary,
      arc_summaries: arcSummaries,
      current_arc: currentArc,
    }),
  })

  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    onError(detail)
    return
  }

  const reader = res.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue

        try {
          const data = JSON.parse(trimmed.slice(6))
          switch (data.type) {
            case 'chunk':
              onChunk(data.content)
              break
            case 'done':
              onDone(data.title, data.word_count)
              break
            case 'error':
              onError(data.message)
              break
          }
        } catch {
          // 跳过解析失败的 SSE 行
        }
      }
    }
  } finally {
    const tail = decoder.decode()
    if (tail) {
      const lines = (buffer + tail).split('\n')
      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue
        try {
          const data = JSON.parse(trimmed.slice(6))
          if (data.type === 'chunk') onChunk(data.content)
          else if (data.type === 'done') onDone(data.title, data.word_count)
          else if (data.type === 'error') onError(data.message)
        } catch { /* 跳过 */ }
      }
    }
    reader.releaseLock()
  }
}

/* ── 分层记忆系统 — 摘要生成 API ──────────────────────── */

export interface VolumeSummaryResponse {
  volume_number: number
  start_chapter: number
  end_chapter: number
  title: string
  summary: string
  key_events: string[]
}

export interface NovelSummaryResponse {
  title: string
  summary: string
  genre: string
  total_chapters: number
}

/** 将 10-20 章的详细摘要合并为卷级摘要。 */
export function generateVolumeSummary(
  volumeNumber: number,
  startChapter: number,
  endChapter: number,
  chapterSummaries: { chapter_number: number; summary: string; state_changes: string }[],
  worldSetting?: WorldSetting,
) {
  return post<VolumeSummaryResponse>(`${BASE}/volume_summary`, {
    volume_number: volumeNumber,
    start_chapter: startChapter,
    end_chapter: endChapter,
    chapter_summaries: chapterSummaries,
    world_setting: worldSetting ?? null,
  })
}

/** 基于卷级摘要生成全书级摘要。 */
export function generateNovelSummary(
  title: string,
  genre: string,
  totalChapters: number,
  volumeSummaries: { volume_number: number; title: string; summary: string }[],
  worldDescription = '',
) {
  return post<NovelSummaryResponse>(`${BASE}/novel_summary`, {
    title,
    genre,
    total_chapters: totalChapters,
    volume_summaries: volumeSummaries,
    world_description: worldDescription,
  })
}

/* ── 弧线续写引擎 ─────────────────────────────── */

interface ArcContinuationResponse {
  title: string
  summary: string
  order: number
  planned_chapters: number
  start_chapter: number
  end_chapter: number | null
  status: string
  core_conflict: string
  key_characters: string[]
  resolution: string
}

interface ArcSummaryResponse {
  arc_id: string
  arc_title: string
  start_chapter: number
  end_chapter: number
  summary: string
  foreshadowing_planted: string[]
  foreshadowing_resolved: string[]
  key_events: string[]
  character_arcs: string[]
}

export function generateArcContinuation(
  worldSetting: WorldSetting,
  characters: Character[],
  plotOutline: PlotOutline,
  timeline: TimelineEntry[],
  volumeSummaries: { volume_number: number; title: string; summary: string }[],
  novelSummary: { summary: string } | null,
  currentArcs: { order: number; title: string; summary: string; status: string }[],
  nextArcOrder: number,
  nextStartChapter: number,
  userDirection: string = '',
) {
  return post<ArcContinuationResponse>(`${BASE}/arc_continuation`, {
    world_setting: worldSetting,
    characters,
    plot_outline: plotOutline,
    timeline,
    volume_summaries: volumeSummaries,
    novel_summary: novelSummary,
    current_arcs: currentArcs,
    next_arc_order: nextArcOrder,
    next_start_chapter: nextStartChapter,
    user_direction: userDirection,
  })
}

export function generateArcSummary(
  arc: { id: string; title: string; start_chapter: number; end_chapter: number },
  chapterSummaries: { chapter_number: number; summary: string; state_changes?: string }[],
  plannedForeshadowing: string[] = [],
) {
  return post<ArcSummaryResponse>(`${BASE}/arc_summary`, {
    arc,
    chapter_summaries: chapterSummaries,
    planned_foreshadowing: plannedForeshadowing,
  })
}

/* ── 卷拆分 API ─────────────────────────────── */

export function splitVolume(
  title: string,
  summary: string,
  estimatedChapters: number,
  maxChaptersPerVol: number = 200,
) {
  return post<{ sub_volumes: { title: string; summary: string; estimated_chapters: number; division_criteria: string }[] }>(
    `${BASE}/split_volume`,
    {
      title,
      summary,
      estimated_chapters: estimatedChapters,
      max_chapters_per_vol: maxChaptersPerVol,
    },
  )
}

/* ── 存储配置 API ─────────────────────────────── */

const CONFIG_BASE = `${API_BASE}/api/config`

interface StorageConfigResponse {
  storage_root: string
  is_default: boolean
  config_file: string
}

/** 获取当前存储配置。 */
export async function getStorageConfig(): Promise<StorageConfigResponse> {
  const r = await fetch(`${CONFIG_BASE}/storage`, {
    headers: { 'X-Workspace-ID': getWorkspaceHeader() },
  })
  if (!r.ok) throw new Error('获取存储配置失败')
  return r.json()
}

/** 修改存储根目录。 */
export async function setStorageConfig(storageRoot: string): Promise<{ ok: boolean; storage_root: string }> {
  const r = await fetch(`${CONFIG_BASE}/storage`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceHeader(),
    },
    body: JSON.stringify({ storage_root: storageRoot }),
  })
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail ?? r.statusText
    throw new Error(detail)
  }
  return r.json()
}

/* ── 工作区同步 ───────────────────────────────── */

export interface BackendWorkspace {
  passkey: string
  novel_title: string
  genre: string
  step: number
  characters: number
  chapters: number
}

/** 获取后端所有工作区列表（用于前端自动同步）。 */
export async function fetchWorkspaces(): Promise<BackendWorkspace[]> {
  try {
    const r = await fetch(`${CONFIG_BASE}/workspaces`)
    if (!r.ok) return []
    const data = await r.json()
    return data?.workspaces ?? []
  } catch {
    return []
  }
}

/* ── 伏笔系统 API ─────────────────────────────── */

export interface ForeshadowingData {
  id: string
  content: string
  planted_chapter: number
  planted_text: string
  status: 'open' | 'partially_resolved' | 'resolved' | 'abandoned'
  scale: 'small' | 'medium' | 'large'
  target_volume: number | null
  target_arc: string | null
  target_milestone: number | null
  target_chapter_hint: number | null
  recommend_reason: string
  related_characters: string[]
  resolved_chapter: number | null
  priority: 'high' | 'medium' | 'low'
  source: 'ai_detected' | 'manual'
  notes: string
  created_at: string
  updated_at: string
}

/** 从章节内容中检测伏笔（自动保存到后端）。 */
export function detectForeshadowing(
  chapterContent: string,
  chapterNumber: number,
  plotOutline?: Record<string, unknown> | null,
) {
  return post<{ foreshadowing: ForeshadowingData[]; count: number }>(`${BASE}/foreshadowing/detect`, {
    chapter_content: chapterContent,
    chapter_number: chapterNumber,
    plot_outline: plotOutline ?? null,
  })
}

/** 加载所有伏笔（从后端）。 */
export async function loadForeshadowing(): Promise<ForeshadowingData[]> {
  const res = await fetch(`${BASE}/foreshadowing`, {
    headers: {
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
  })
  if (!res.ok) return []
  const data = await res.json()
  return data.items ?? []
}

/** 更新伏笔。 */
export async function updateForeshadowingAPI(
  fsId: string,
  updates: Partial<ForeshadowingData>,
): Promise<ForeshadowingData> {
  const res = await fetch(`${BASE}/foreshadowing/${fsId}`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
    body: JSON.stringify(updates),
  })
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail ?? res.statusText
    throw new Error(detail)
  }
  return res.json()
}

/** 删除伏笔。 */
export async function deleteForeshadowingAPI(fsId: string): Promise<boolean> {
  const res = await fetch(`${BASE}/foreshadowing/${fsId}`, {
    method: 'DELETE',
    headers: {
      'X-Workspace-ID': getWorkspaceHeader(),
      'X-Novel-Title': encodeURIComponent(getNovelTitle()),
    },
  })
  return res.ok
}

/** 标记伏笔为已回收。 */
export function resolveForeshadowingAPI(
  fsId: string,
  chapterNumber: number,
) {
  return post<ForeshadowingData>(`${BASE}/foreshadowing/${fsId}/resolve`, {
    chapter_number: chapterNumber,
  })
}

/** 为伏笔推荐回收点。 */
export function recommendForeshadowingRecovery(
  foreshadowingContent: string,
  foreshadowingScale: 'small' | 'medium' | 'large',
  currentChapter: number,
  plot: PlotOutline,
) {
  return post<{
    target_volume: number | null
    target_arc: string | null
    target_milestone: number | null
    target_chapter_hint: number | null
    recommend_reason: string
  }>(`${BASE}/foreshadowing/recommend`, {
    foreshadowing_content: foreshadowingContent,
    foreshadowing_scale: foreshadowingScale,
    current_chapter: currentChapter,
    plot,
  })
}

/** 获取伏笔回收提醒（后端从文件加载未解决伏笔）。 */
export function getForeshadowingReminder(
  currentChapter: number,
  plot: PlotOutline,
) {
  return post<{ reminder: string }>(`${BASE}/foreshadowing/reminder`, {
    current_chapter: currentChapter,
    plot,
  })
}

/** 带伏笔检测的章节审核。 */
export function reviewChapterWithForeshadowing(
  chapter: {
    chapter_number: number
    title: string
    content: string
  },
  recentSummaries = '',
  arcContext = '',
  characterStates = '',
  worldRules = '',
) {
  return post<{
    review: {
      passed: boolean
      total_score: number
      summary: string
      dimensions: { name: string; score: number; issues: string[] }[]
    }
    detected_foreshadowing: ForeshadowingData[]
  }>(`${BASE}/review_chapter_with_foreshadowing`, {
    chapter,
    recent_summaries: recentSummaries,
    arc_context: arcContext,
    character_states: characterStates,
    world_rules: worldRules,
  })
}

/* ── Registry 冷启动预填充 ────────────────────── */

/**
 * 预填充 Registry（冷启动）。
 *
 * 在角色生成和大纲生成完成后调用，自动从角色设定和大纲中
 * 推断基础关系和故事结构，写入 RelationshipRegistry 和 StoryRegistry。
 *
 * 重复调用安全：不会产生重复数据。
 */
export async function preseedRegistries(
  characters: Character[],
  plot: PlotOutline | null,
): Promise<{
  relationships_created: number
  conflicts_created: number
  targets_created: number
  questions_created: number
}> {
  return post(`${API_BASE}/api/registry/preseed`, {
    characters,
    plot,
  })
}

/* ── 拆文分析 ──────────────────────────────── */

export async function analyzeText(text: string, sourceTitle: string = '') {
  return post<{ [k: string]: unknown }>(`${API_BASE}/api/analyze`, {
    text,
    source_title: sourceTitle,
    workspace: getWorkspaceId(),
    novel_title: getNovelTitle(),
  })
}

/* ── 拆文分析库 ────────────────────────────── */

export interface AnalysisReportSummary {
  id: string
  source_title: string
  selected: boolean
  created_at: string
  summary: string
  genre_tags: string[]
}

/** 整本书分析：切分章节 → 逐章摘要 → 深度拆解 → 汇总报告。 */
export async function analyzeBook(text: string, sourceTitle: string = '', maxChapters: number = 50) {
  return post<Record<string, unknown>>(`${API_BASE}/api/analyze/book`, {
    text,
    source_title: sourceTitle,
    max_chapters: maxChapters,
    workspace: getWorkspaceId(),
    novel_title: getNovelTitle(),
  })
}

/** 保存拆文分析报告到分析库。 */
export async function saveAnalysisReport(sourceTitle: string, report: Record<string, unknown>) {
  return post<{ id: string }>(`${API_BASE}/api/analysis/save`, {
    source_title: sourceTitle,
    report,
  })
}

/** 获取分析库中所有报告（精简列表）。 */
export async function listAnalysisReports(): Promise<{ reports: AnalysisReportSummary[] }> {
  const r = await fetch(`${API_BASE}/api/analysis/list`, {
    headers: {
      'X-Workspace-ID': getWorkspaceId(),
      'X-Novel-Title': getNovelTitle(),
    },
  })
  if (!r.ok) throw new Error('获取分析库失败')
  return r.json()
}

/** 设置报告的选中/取消选中状态。 */
export async function setAnalysisReportSelected(reportId: string, selected: boolean) {
  return patch<{ message: string }>(`${API_BASE}/api/analysis/${reportId}/select`, { selected })
}

/** 删除一条分析报告。 */
export async function deleteAnalysisReport(reportId: string): Promise<{ message: string }> {
  const r = await fetch(`${API_BASE}/api/analysis/${reportId}`, {
    method: 'DELETE',
    headers: {
      'X-Workspace-ID': getWorkspaceId(),
      'X-Novel-Title': getNovelTitle(),
    },
  })
  if (!r.ok) throw new Error('删除失败')
  return r.json()
}

// ── 市场风向数据 ──────────────────────────────────────────

/** 获取本地缓存的番茄市场数据。 */
export async function fetchMarketTrends(): Promise<{ cached: boolean; data: unknown | null }> {
  const r = await fetch(`${BASE}/market-trends`, {
    headers: {
      'X-Workspace-ID': getWorkspaceId(),
    },
  })
  if (!r.ok) throw new Error('获取市场数据失败')
  return r.json()
}

/** 从番茄 API 拉取最新市场数据并缓存。 */
export async function refreshMarketTrends(): Promise<{ ok: boolean; data: unknown }> {
  const r = await fetch(`${BASE}/market-trends/refresh`, {
    method: 'POST',
    headers: {
      'X-Workspace-ID': getWorkspaceId(),
    },
  })
  if (!r.ok) throw new Error('刷新市场数据失败')
  return r.json()
}

/** 根据番茄热门趋势生成小说创意。 */
export async function generateMarketTrendIdea(
  templateId: string,
  keywords: string[],
): Promise<{ ok: boolean; idea: { name: string; emoji: string; description: string; targetPresetId: string; world_description: string } }> {
  const r = await fetch(`${BASE}/market-trends/generate-idea`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Workspace-ID': getWorkspaceId(),
    },
    body: JSON.stringify({ template_id: templateId, keywords }),
  })
  if (!r.ok) throw new Error('生成创意失败')
  return r.json()
}
