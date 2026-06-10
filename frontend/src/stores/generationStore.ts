/* ──────────────────────────────────────────────
   Zustand 全局 Store — 存放当前生成的全量上下文
    使用 persist 中间件自动持久化到 localStorage
   ────────────────────────────────────────────── */

import {
  finalizeDraftBackend,
  saveChapterContent,
  ForeshadowingData,
  loadForeshadowing,
  updateForeshadowingAPI,
  deleteForeshadowingAPI,
  resolveForeshadowingAPI,
} from '../services/api'
import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import type {
  ArcSummary,
  Chapter,
  ChapterOutline,
  Character,
  GenerationConfig,
  NovelSummary,
  PlotOutline,
  StoryArc,
  StyleProfile,
  TimelineEntry,
  Volume,
  VolumeSummary,
  WorldSetting,
} from '../types'

/** 按通行证生成 localStorage key，实现数据隔离 */
export function getProgressKey(): string {
  const pk = localStorage.getItem('novel_active_project')?.trim()
  return pk ? `novel_factory_progress_${pk}` : 'novel_factory_progress'
}

/** 章节正文备份 key（防止异步保存未完成时丢失） */
function getChapterBackupKey(chapterNumber: number): string {
  const base = getProgressKey()
  return `${base}_chapter_backup_${chapterNumber}`
}

/** 将章节正文备份到 localStorage（同步写入，确保不丢失） */
function backupChapterContent(chapterNumber: number, chapterData: Chapter): void {
  try {
    localStorage.setItem(getChapterBackupKey(chapterNumber), JSON.stringify(chapterData))
  } catch {
    // localStorage 满了也不阻塞主流程
  }
}

/** 清除章节正文备份 */
function clearChapterBackup(chapterNumber: number): void {
  try {
    localStorage.removeItem(getChapterBackupKey(chapterNumber))
  } catch {
    // ignore
  }
}

/** 恢复章节正文备份（返回 null 表示无备份） */
export function restoreChapterBackup(chapterNumber: number): Chapter | null {
  try {
    const raw = localStorage.getItem(getChapterBackupKey(chapterNumber))
    if (raw) return JSON.parse(raw) as Chapter
  } catch {
    // ignore
  }
  return null
}

/** 清除所有章节正文备份（完结/重置时调用） */
export function clearAllChapterBackups(): void {
  try {
    const prefix = `${getProgressKey()}_chapter_backup_`
    const keysToRemove: string[] = []
    for (let i = 0; i < localStorage.length; i++) {
      const key = localStorage.key(i)
      if (key && key.startsWith(prefix)) {
        keysToRemove.push(key)
      }
    }
    keysToRemove.forEach((key) => localStorage.removeItem(key))
  } catch {
    // ignore
  }
}

interface GenerationState {
  /** 当前向导步骤索引 (0~4) */
  step: number
  /** 风格配置（类型 + 爆款分析） */
  style: StyleProfile | null
  /** 当前世界观 */
  world: WorldSetting | null
  /** AI 智能生成的书名（世界观生成时同步产出） */
  novel_title: string
  /** AI 一键生成的本书简介（封底文案），在 PlotStep 中剧情大纲与书名之间 */
  book_description: string
  /** Step1→Step2 脑洞世界观文本（用于预填"世界描述"输入框） */

  world_description: string
  /** 已生成的角色列表 */
  characters: Character[]
  /** 当前剧情大纲 */
  plot: PlotOutline | null
  /** AI 一键推演的高燃剧情核心大纲文本（纯文本，用户可编辑） */
  plot_idea: string
  /** 当前章节 */
  chapter: Chapter | null
  /** 所有已生成并保存的章节列表 */
  chapters: Chapter[]
  /** 是否正在生成中 */
  isGenerating: boolean
  /** 时间线记忆（长篇连载用） */
  timeline: TimelineEntry[]

  /* ── 完结流程状态 ──────────────────────── */
  /** 是否进入完结收束阶段（点击"正式完结"后为 true） */
  isCompleting: boolean
  /** 是否已完成（最后一章写完后为 true） */
  isCompleted: boolean

  /* ── 智能导航栏状态 ──────────── */
  /** 最大已解锁步骤索引（单向递增，阶梯解锁用） */
  maxUnlockedStep: number
  /** 是否通过顶部导航栏点击跳转回历史页面 */
  isNavigatedBack: boolean

  /* ── 新增：路线 B 细纲状态 ──────────── */
  /** 当前章节的细纲（AI 生成后用户可编辑） */
  chapterOutline: ChapterOutline | null
  /** 批量细纲列表 */
  batchOutlines: ChapterOutline[]

  /* ── 新增：生成配置 ─────────────────── */
  /** 生成配置（完结章数 / 单章字数） */
  generationConfig: GenerationConfig
  /** 预期总章数（大纲生成时使用，持久化） */
  targetTotalChapters: number | null

  /* ── 导演模式 ──────────────────────────── */
  /** 男主自定义名字 */
  male_lead_name: string | null
  /** 女主自定义名字 */
  female_lead_name: string | null
  /** 本章临时加戏指令 */
  temp_injection: string | null

  /* ── 步骤缓存：防止返回时丢失用户输入 ── */
  /** WorldStep 风格补充文本 */
  world_style_hint: string
  /** CharacterStep 追加配角输入文本 */
  character_extra_hint: string
  /** PlotStep 手动补充剧情诉求文本 */
  plot_hint: string
  /** ChapterStep 前文概要文本 */
  chapter_prev_summary: string

  /* ── 🧠 灵感溯源：阅后即焚闭环 ──────────── */
  /** 开书时消耗的脑洞灵感 ID（用于完结/重置时物理删除） */
  sourceInspirationId: string

  /* ── 分层记忆系统 ──────────────────────── */
  /** 卷级摘要列表（每 10-20 章自动生成） */
  volumeSummaries: VolumeSummary[]
  /** 全书级摘要 */
  novelSummary: NovelSummary | null

  /* ── 卷+弧两层结构 ──────────────────────── */
  /** 卷列表（顶层结构） */
  volumes: Volume[]
  /** 故事弧线列表（扁平化，供 pacing 使用） */
  arcs: StoryArc[]
  /** 当前活跃弧线索引 */
  currentArcIndex: number
  /** 弧线级摘要列表 */
  arcSummaries: ArcSummary[]

  /* ── 伏笔系统 ──────────────────────── */
  /** 伏笔列表 */
  foreshadowing: ForeshadowingData[]

  /** 设置 AI 一键生成的本书简介 */
  setBookDescription: (text: string) => void

  /* ── set actions (替换整个对象) ─────────── */

  setStep: (s: number) => void
  setStyle: (s: StyleProfile) => void
  setWorld: (w: WorldSetting) => void

  addCharacter: (c: Character) => void
  setCharacters: (chars: Character[]) => void
  /** 按索引删除某个角色 */
  removeCharacter: (index: number) => void
  setPlot: (p: PlotOutline) => void
  /** 决赛完结：清除 localStorage 存档，重置所有状态 + 阅后即焚 */
  finalizeNovel: () => void

  setChapter: (ch: Chapter | null, skipSave?: boolean) => void
  setPlotIdea: (text: string) => void
  setGenerating: (v: boolean) => void
  addTimelineEntry: (entry: TimelineEntry) => void
  /** 更新第 index 条时间线记忆（手动编辑用） */
  updateTimelineEntry: (index: number, data: { summary: string; state_changes: string }) => void
  /** 重置所有状态（开始新项目时使用） */
  reset: () => void
  /** 立即清洗 timeline 中存在的重复章节（手动触发） */
  deduplicateTimeline: () => void
  /** 设置 Step1→Step2 脑洞世界观描述文本 */
  setWorldDescription: (text: string) => void

  /** 更新 Step1→Step2 脑洞世界观描述文本（当用户手动编辑时调用） */
  updateWorldDescription: (text: string) => void

  /* ── 新增 actions ────────────────────── */
  /** 设置章内细纲 */
  setChapterOutline: (outline: ChapterOutline | null) => void
  /** 设置批量细纲列表 */
  setBatchOutlines: (outlines: ChapterOutline[]) => void
  /** 更新细纲中某个 item */
  updateChapterOutlineItem: (index: number, data: Partial<ChapterOutlineItem>) => void
  /** 添加一个细纲 item */
  addChapterOutlineItem: (position?: number) => void
  /** 删除一个细纲 item */
  removeChapterOutlineItem: (index: number) => void
  /** 更新生成配置 */
  setGenerationConfig: (config: Partial<GenerationConfig>) => void
  /** 设置预期总章数 */
  setTargetTotalChapters: (v: number | null) => void
  /** 设置导演临时加戏 */
  setTempInjection: (value: string | null) => void
  /** 设置 AI 智能生成的书名 */
  setNovelTitle: (title: string) => void
  /** 添加一章到已生成章节列表（按序号排序，重复则替换） */
  addChapter: (ch: Chapter, skipSave?: boolean) => void
  /** 删除指定章节 */
  removeChapter: (chapterNumber: number) => void
  /** 删除指定章节的时间线条目 */
  removeTimelineEntry: (chapterNumber: number) => void

  /* ── 智能导航栏 actions ──────────── */
  /** 更新最大已解锁步骤（单向递增，阶梯解锁） */
  setMaxUnlockedStep: (s: number) => void
  /** 设置是否通过顶栏点击跳转 */
  setNavigatedBack: (v: boolean) => void

  /* ── 🧹 一键清空（精确到当前步骤的输入字段，绝不触碰系统预设或已生成数据） ── */
  clearCurrentStepData: (step: number) => void

  /* ── 步骤缓存 setter ──────────────────── */
  setWorldStyleHint: (text: string) => void
  setCharacterExtraHint: (text: string) => void
  setPlotHint: (text: string) => void
  setChapterPrevSummary: (text: string) => void

  /* ── update actions (部分字段更新) ──────── */

  /** 编辑世界观单个字段 */
  updateWorld: <K extends keyof WorldSetting>(key: K, value: WorldSetting[K]) => void
  /** 编辑第 index 个角色的单个字段 */
  updateCharacter: <K extends keyof Character>(index: number, key: K, value: Character[K]) => void
  /** 编辑剧情大纲单个字段 */
  updatePlot: <K extends keyof PlotOutline>(key: K, value: PlotOutline[K]) => void
  /** 编辑篇章单个字段 */
  updateChapter: <K extends keyof Chapter>(key: K, value: Chapter[K]) => void

  /* ── 🧠 灵感溯源 ────────────────────── */
  /** 设置开书时消耗的脑洞灵感 ID */
  setSourceInspirationId: (id: string) => void

  /* ── 分层记忆系统 actions ────────────── */
  /** 添加卷级摘要 */
  addVolumeSummary: (summary: VolumeSummary) => void
  /** 设置全书级摘要 */
  setNovelSummary: (summary: NovelSummary | null) => void

  /* ── 卷+弧两层结构 actions ────────────── */
  /** 设置卷列表 */
  setVolumes: (volumes: Volume[]) => void
  /** 设置弧线列表 */
  setArcs: (arcs: StoryArc[]) => void
  /** 追加一条弧线 */
  addArc: (arc: StoryArc) => void
  /** 更新指定索引的弧线 */
  updateArc: (index: number, arc: StoryArc) => void
  /** 更新指定卷的字段 */
  updateVolume: (volumeOrder: number, updates: Partial<Volume>) => void
  /** 更新指定弧线的字段（按 id 查找） */
  updateArcById: (arcId: string, updates: Partial<StoryArc>) => void
  /** 设置当前活跃弧线索引 */
  setCurrentArcIndex: (idx: number) => void
  /** 添加弧线级摘要 */
  addArcSummary: (summary: ArcSummary) => void

  /* ── 完结流程 actions ──────────────── */
  /** 设置完结收束状态 */
  setCompleting: (v: boolean) => void
  /** 设置已完成状态 */
  setCompleted: (v: boolean) => void

  /* ── 伏笔系统 actions ──────────────── */
  /** 从后端加载所有伏笔 */
  loadForeshadowingFromBackend: () => Promise<void>
  /** 添加伏笔（仅本地） */
  addForeshadowing: (fs: ForeshadowingData) => void
  /** 更新伏笔（同步后端） */
  updateForeshadowing: (id: string, updates: Partial<ForeshadowingData>) => void
  /** 删除伏笔（同步后端） */
  deleteForeshadowing: (id: string) => void
  /** 标记伏笔为已回收（同步后端） */
  resolveForeshadowing: (id: string, chapterNumber: number) => void
  /** 设置伏笔列表 */
  setForeshadowing: (list: ForeshadowingData[]) => void
  /** 获取进行中的伏笔列表（open + partially_resolved） */
  getOpenForeshadowing: () => ForeshadowingData[]
  /** 删除与指定章节关联的所有伏笔（planted_chapter 或 resolved_chapter 匹配） */
  removeForeshadowingByChapter: (chapterNumber: number) => void
}

/* ── 辅助类型 ────────────────────────────── */
interface ChapterOutlineItem {
  order: number
  title: string
  description: string
  tension_level: number
}

const initialState = {
  step: 0,
  style: null as StyleProfile | null,
  world: null as WorldSetting | null,
  characters: [] as Character[],
  plot: null as PlotOutline | null,
  chapter: null as Chapter | null,
  chapters: [] as Chapter[],
  isGenerating: false,
  timeline: [] as TimelineEntry[],

  /* ── 完结流程状态默认值 ────── */
  isCompleting: false,
  isCompleted: false,

  /* ── 新字段默认值 ──────────── */
  targetTotalChapters: null as number | null,
  chapterOutline: null as ChapterOutline | null,
  batchOutlines: [] as ChapterOutline[],
  generationConfig: {
    target_total_chapters: null as number | null,
    words_per_chapter: 3000,
    batch_size: 5,
    male_lead_name: null as string | null,
    female_lead_name: null as string | null,
    temp_injection: null as string | null,
  } as GenerationConfig,

  /* ── 导演模式默认值 ────────── */
  male_lead_name: null as string | null,
  female_lead_name: null as string | null,
  temp_injection: null as string | null,

  /** AI 智能生成的书名（世界观生成时同步产出） */
  novel_title: '',

  /** AI 一键生成的本书简介 */
  book_description: '',

  /** AI 剧情脑洞推演文本 */
  plot_idea: '',


  /** Step1→Step2 脑洞世界观文本 */
  world_description: '',

  /* ── 智能导航栏默认值 ────────── */
  maxUnlockedStep: 0,
  isNavigatedBack: false,

  /* ── 步骤缓存默认值 ────────── */
  world_style_hint: '',
  character_extra_hint: '',
  plot_hint: '',
  chapter_prev_summary: '',

  /* ── 🧠 灵感溯源默认值 ──────── */
  sourceInspirationId: '',

  /* ── 分层记忆系统默认值 ────── */
  volumeSummaries: [] as VolumeSummary[],
  novelSummary: null as NovelSummary | null,

  /* ── 卷+弧两层结构默认值 ────── */
  volumes: [] as Volume[],
  arcs: [] as StoryArc[],
  currentArcIndex: 0,
  arcSummaries: [] as ArcSummary[],

  /* ── 伏笔系统默认值 ────── */
  foreshadowing: [] as ForeshadowingData[],
}

export const useGenerationStore = create<GenerationState>()(
  persist(
    (set, _get) => ({
      ...initialState,

      /* ── 步骤导航 ── */
      setStep: (s) => set({ step: s }),

      setStyle: (s) => set({
        style: {
          ...s,
          style_prompt: s.style_prompt
            .replace(/[,，]?本书目标[^。]*。?/g, '')
            .replace(/\d+[~\-至]\d+\s*章/g, '')
            .replace(/\d+\s*章以上/g, '')
            .replace(/\d+\s*章内/g, '')
            .replace(/\d+\s*章\b/g, '')
            .replace(/\d+\s*万字[^。]*。?/g, '')
            .replace(/至少\s*\d+\s*字/g, '')
            .replace(/\d+\s*字以上/g, '')
            .replace(/\d+\s*字\b/g, '')
            .replace(/[，,]{2,}/g, '，')
            .replace(/。{2,}/g, '。')
            .replace(/^[，,。.\s]+/, '')
            .trim(),
        },
      }),
      setWorld: (w) => set({ world: w }),
      addCharacter: (c) => set((s) => ({ characters: [...s.characters, c] })),
      setCharacters: (chars) => set({ characters: chars }),
      removeCharacter: (index) =>
        set((s) => {
          const chars = [...s.characters]
          if (index < 0 || index >= chars.length) return s
          chars.splice(index, 1)
          return { characters: chars }
        }),

      setPlot: (p) => set({ plot: p }),
      setChapter: (ch, skipSave) => {
        if (ch && ch.content) {
          // 同步备份到 localStorage（无论 skipSave 与否，确保页面切换不丢失）
          backupChapterContent(ch.chapter_number, ch)
          if (!skipSave) {
            // 异步保存章节正文到后端按章存储（不阻塞 UI）
            saveChapterContent(ch.chapter_number, ch)
              .then(() => { clearChapterBackup(ch.chapter_number) })
              .catch((e) => { console.warn(`章节 ${ch.chapter_number} 保存失败（已备份到 localStorage）:`, e) })
          }
          // chapters[] 只存储元数据（不含 content），防止 localStorage 膨胀
          const meta = { ...ch, content: '' }
          set((s) => {
            const exists = s.chapters.find((c) => c.chapter_number === ch.chapter_number)
            const nextChapters = exists
              ? s.chapters.map((c) => (c.chapter_number === ch.chapter_number ? meta : c))
              : [...s.chapters, meta].sort((a, b) => a.chapter_number - b.chapter_number)
            return { chapter: ch, chapters: nextChapters }
          })
        } else {
          set({ chapter: ch })
        }
      },
      setPlotIdea: (text) => set({ plot_idea: text }),
      setGenerating: (v) => set({ isGenerating: v }),
      addTimelineEntry: (entry) =>
        set((s) => {
          const exists = s.timeline.find((t) => t.chapter_number === entry.chapter_number)
          if (exists) {
            // 替换已有条目（防止重复保存）
            return { timeline: s.timeline.map((t) => (t.chapter_number === entry.chapter_number ? entry : t)) }
          }
          return { timeline: [...s.timeline, entry] }
        }),
      setWorldDescription: (text) => set({ world_description: text }),
      updateWorldDescription: (text) => set({ world_description: text }),
      /** 完结 / 🧹 一键清空：先清除本地存档 + 后端物理草稿箱 + 阅后即焚，再重置所有状态 */
      finalizeNovel: () => {
        const state = _get()
        const sourceId = state.sourceInspirationId

        localStorage.removeItem(getProgressKey())
        clearAllChapterBackups()
        // 异步通知后端删除物理草稿文件 + 阅后即焚（传 sourceInspirationId）
        finalizeDraftBackend(sourceId).catch(() => {})
        set({ ...initialState })
      },
      reset: () =>
        set({
          ...initialState,
        }),
      deduplicateTimeline: () =>
        set((s) => {
          const seen = new Map<number, TimelineEntry>()
          s.timeline.forEach((t) => seen.set(t.chapter_number, t))
          const deduped = Array.from(seen.values()).sort((a, b) => a.chapter_number - b.chapter_number)
          if (deduped.length !== s.timeline.length) {
            return { timeline: deduped }
          }
          return s
        }),

      /* ── 新增 actions ────────────────────── */

      setChapterOutline: (outline) => set({ chapterOutline: outline }),
      setBatchOutlines: (outlines) => set({ batchOutlines: outlines }),

      updateChapterOutlineItem: (index, data) =>
        set((s) => {
          if (!s.chapterOutline) return s
          const items = [...s.chapterOutline.items]
          if (!items[index]) return s
          items[index] = { ...items[index], ...data }
          return { chapterOutline: { ...s.chapterOutline, items } }
        }),

      addChapterOutlineItem: (position) =>
        set((s) => {
          if (!s.chapterOutline) return s
          const items = [...s.chapterOutline.items]
          const insertAt = position ?? items.length
          const newOrder = items.length > 0 ? Math.max(...items.map((it) => it.order)) + 1 : 1
          const newItem: ChapterOutlineItem = {
            order: newOrder,
            title: '新情节片段',
            description: '请描述此小节的情节展开...',
            tension_level: 3,
          }
          items.splice(insertAt, 0, newItem)
          // 重新编号
          const reindexed = items.map((it, i) => ({ ...it, order: i + 1 }))
          return { chapterOutline: { ...s.chapterOutline, items: reindexed } }
        }),

      removeChapterOutlineItem: (index) =>
        set((s) => {
          if (!s.chapterOutline) return s
          const items = s.chapterOutline.items.filter((_, i) => i !== index)
          const reindexed = items.map((it, i) => ({ ...it, order: i + 1 }))
          return { chapterOutline: { ...s.chapterOutline, items: reindexed } }
        }),

      setGenerationConfig: (config) =>
        set((s) => ({
          generationConfig: { ...s.generationConfig, ...config },
        })),
      setTargetTotalChapters: (v) => set({ targetTotalChapters: v }),

      setTempInjection: (value) => set({ temp_injection: value }),
      setBookDescription: (text) => set({ book_description: text }),
      setNovelTitle: (title) => set({ novel_title: title }),

      addChapter: (ch, skipSave) => {
        if (ch.content && !skipSave) {
          // 同步备份到 localStorage（防止异步保存未完成时页面关闭导致丢失）
          backupChapterContent(ch.chapter_number, ch)
          // 异步保存章节正文到后端
          saveChapterContent(ch.chapter_number, ch)
            .then(() => { clearChapterBackup(ch.chapter_number) })
            .catch((e) => { console.warn(`章节 ${ch.chapter_number} 保存失败（已备份到 localStorage）:`, e) })
        }
        // chapters[] 只存储元数据
        const meta = { ...ch, content: '' }
        set((s) => {
          const exists = s.chapters.find((c) => c.chapter_number === ch.chapter_number)
          if (exists) {
            return { chapters: s.chapters.map((c) => (c.chapter_number === ch.chapter_number ? meta : c)) }
          }
          return { chapters: [...s.chapters, meta].sort((a, b) => a.chapter_number - b.chapter_number) }
        })
      },

      /** 删除指定章节（从前端 store 移除，后端删除由 API 调用处理） */
      removeChapter: (chapterNumber: number) =>
        set((s) => ({
          chapters: s.chapters.filter((c) => c.chapter_number !== chapterNumber),
          chapter: s.chapter?.chapter_number === chapterNumber ? null : s.chapter,
        })),

      /** 删除指定章节的时间线条目 */
      removeTimelineEntry: (chapterNumber: number) =>
        set((s) => ({
          timeline: s.timeline.filter((t) => t.chapter_number !== chapterNumber),
        })),

      /* ── 智能导航栏 actions ────────────── */
      setMaxUnlockedStep: (s) =>
        set((state) => ({
          maxUnlockedStep: Math.max(state.maxUnlockedStep, Math.min(s, 4)),
        })),
      setNavigatedBack: (v) => set({ isNavigatedBack: v }),

      /* ── 🧹 一键清空：只清当前步骤输入字段，绝不碰系统预设/已生成数据 ── */
      clearCurrentStepData: (step) =>
        set((s) => {
          switch (step) {
            case 0:
              // StyleStep：只清空脑洞世界观文本（骰子注入的），不清除已确认的 style
              return { world_description: '' }
            case 1:
              // WorldStep：只清空世界描述输入框、风格补充、主角名字输入
              return {
                world_description: '',
                world_style_hint: '',
                male_lead_name: null,
                female_lead_name: null,
              }
            case 2:
              // CharacterStep：只清空配角追加输入框
              return { character_extra_hint: '' }
            case 3:
              // PlotStep：只清空手动补充剧情诉求 + 一键推演文本
              return { plot_hint: '', plot_idea: '' }
            case 4:
              // ChapterStep：只清空导演加戏指令 + 前文概要
              return { temp_injection: null, chapter_prev_summary: '' }
            default:
              return s
          }
        }),

      /* ── 步骤缓存 setter ──────────────────── */
      setWorldStyleHint: (text) => set({ world_style_hint: text }),
      setCharacterExtraHint: (text) => set({ character_extra_hint: text }),
      setPlotHint: (text) => set({ plot_hint: text }),
      setChapterPrevSummary: (text) => set({ chapter_prev_summary: text }),

      /* ── 🧠 灵感溯源 ──────────────────── */
      setSourceInspirationId: (id) => set({ sourceInspirationId: id }),

      /* ── 原有 update actions ───────────────── */

      updateWorld: (key, value) =>
        set((s) => {
          if (!s.world) return s
          return { world: { ...s.world, [key]: value } }
        }),

      updateCharacter: (index, key, value) =>
        set((s) => {
          const chars = [...s.characters]
          if (!chars[index]) return s
          chars[index] = { ...chars[index], [key]: value }
          return { characters: chars }
        }),

      updatePlot: (key, value) =>
        set((s) => {
          if (!s.plot) return s
          return { plot: { ...s.plot, [key]: value } }
        }),

      updateTimelineEntry: (index, data) =>
        set((s) => {
          const tl = [...s.timeline]
          if (!tl[index]) return s
          tl[index] = { ...tl[index], ...data }
          return { timeline: tl }
        }),

      updateChapter: (key, value) =>
        set((s) => {
          if (!s.chapter) {
            // 章节不存在时，创建一个空章节骨架，使用户可直接在文本框中编辑
            const now = new Date().toISOString()
            const defaultChapter: Chapter = {
              id: crypto.randomUUID(),
              plot_id: '',
              act_order: null,
              arc_id: null,
              volume_order: null,
              chapter_number: 1,
              title: '',
              content: '',
              word_count: 0,
              summary: null,
              status: 'drafting',
              version: 1,
              created_at: now,
              updated_at: now,
            }
            return { chapter: { ...defaultChapter, [key]: value } }
          }
          return { chapter: { ...s.chapter, [key]: value } }
        }),

      /* ── 分层记忆系统 actions ────────────── */
      addVolumeSummary: (summary) =>
        set((s) => {
          const exists = s.volumeSummaries.find((v) => v.volume_number === summary.volume_number)
          if (exists) {
            return {
              volumeSummaries: s.volumeSummaries.map((v) =>
                v.volume_number === summary.volume_number ? summary : v,
              ),
            }
          }
          return {
            volumeSummaries: [...s.volumeSummaries, summary].sort(
              (a, b) => a.volume_number - b.volume_number,
            ),
          }
        }),
      setNovelSummary: (summary) => set({ novelSummary: summary }),

      /* ── 卷+弧两层结构 actions ────────────── */
      setVolumes: (volumes) => set({ volumes }),
      setArcs: (arcs) => set({ arcs }),
      addArc: (arc) => set((s) => ({ arcs: [...s.arcs, arc] })),
      updateArc: (index, arc) =>
        set((s) => {
          const arcs = [...s.arcs]
          if (index >= 0 && index < arcs.length) {
            arcs[index] = arc
          }
          return { arcs }
        }),
      updateVolume: (volumeOrder, updates) =>
        set((s) => {
          if (!s.plot?.volumes) return s
          const updatedVolumes = s.plot.volumes.map((v) =>
            v.order === volumeOrder ? { ...v, ...updates } : v,
          )
          return { plot: { ...s.plot, volumes: updatedVolumes } }
        }),
      updateArcById: (arcId, updates) =>
        set((s) => {
          const updatedArcs = s.arcs.map((a) =>
            a.id === arcId ? { ...a, ...updates } : a,
          )
          // 同步更新 plot.arcs
          const updatedPlot = s.plot
            ? { ...s.plot, arcs: updatedArcs }
            : s.plot
          return { arcs: updatedArcs, plot: updatedPlot }
        }),
      setCurrentArcIndex: (idx) => set({ currentArcIndex: idx }),
      addArcSummary: (summary) =>
        set((s) => {
          const exists = s.arcSummaries.find((a) => a.arc_id === summary.arc_id)
          if (exists) {
            return { arcSummaries: s.arcSummaries.map((a) => (a.arc_id === summary.arc_id ? summary : a)) }
          }
          return { arcSummaries: [...s.arcSummaries, summary] }
        }),

      /* ── 完结流程 actions ──────────────── */
      setCompleting: (v) => set({ isCompleting: v }),
      setCompleted: (v) => set({ isCompleted: v }),

      /* ── 伏笔系统 actions ──────────────── */
      /** 从后端加载所有伏笔到 store */
      loadForeshadowingFromBackend: async () => {
        try {
          const items = await loadForeshadowing()
          set({ foreshadowing: items })
        } catch (e) {
          console.warn('加载伏笔数据失败:', e)
        }
      },

      /** 添加伏笔（仅本地，用于 detect 返回后直接添加） */
      addForeshadowing: (fs) =>
        set((state) => ({
          foreshadowing: [...state.foreshadowing, fs],
        })),

      /** 更新伏笔（同步后端 + 本地） */
      updateForeshadowing: async (id, updates) => {
        try {
          await updateForeshadowingAPI(id, updates)
        } catch (e) {
          console.warn('后端更新伏笔失败，仅更新本地:', e)
        }
        set((state) => ({
          foreshadowing: state.foreshadowing.map((fs) =>
            fs.id === id ? { ...fs, ...updates, updated_at: new Date().toISOString() } : fs
          ),
        }))
      },

      /** 删除伏笔（同步后端 + 本地） */
      deleteForeshadowing: async (id) => {
        try {
          await deleteForeshadowingAPI(id)
        } catch (e) {
          console.warn('后端删除伏笔失败，仅删除本地:', e)
        }
        set((state) => ({
          foreshadowing: state.foreshadowing.filter((fs) => fs.id !== id),
        }))
      },

      /** 标记伏笔为已回收（同步后端 + 本地） */
      resolveForeshadowing: async (id, chapterNumber) => {
        try {
          await resolveForeshadowingAPI(id, chapterNumber)
        } catch (e) {
          console.warn('后端标记回收失败，仅更新本地:', e)
        }
        set((state) => ({
          foreshadowing: state.foreshadowing.map((fs) =>
            fs.id === id
              ? {
                  ...fs,
                  status: 'resolved' as const,
                  resolved_chapter: chapterNumber,
                  updated_at: new Date().toISOString(),
                }
              : fs
          ),
        }))
      },

      setForeshadowing: (list) => set({ foreshadowing: list }),

      getOpenForeshadowing: () => {
        const state = _get()
        return state.foreshadowing.filter((fs) => fs.status === 'open' || fs.status === 'partially_resolved')
      },

      removeForeshadowingByChapter: (chapterNumber) =>
        set((state) => ({
          foreshadowing: state.foreshadowing.filter(
            (fs) => fs.planted_chapter !== chapterNumber && fs.resolved_chapter !== chapterNumber
          ),
        })),
    }),
    {
      name: getProgressKey(),
      storage: createJSONStorage(() => localStorage),
      // 排除临时运行时状态 + 剥离章节正文（正文存储在后端按章文件中）
      // + timeline/volumeSummaries 瘦身（防止 2000+ 章时 localStorage 溢出）
      partialize: (state) => {
        const { isGenerating, isNavigatedBack, ...persisted } = state
        // 当前章节剥离 content
        if (persisted.chapter && persisted.chapter.content) {
          persisted.chapter = { ...persisted.chapter, content: '' }
        }
        // timeline 只保留 chapter_number + summary 前 500 字 + state_changes 前 200 字
        persisted.timeline = persisted.timeline.map((t) => ({
          ...t,
          summary: t.summary?.slice(0, 500) ?? '',
          state_changes: t.state_changes?.slice(0, 200) ?? undefined,
        }))
        // volumeSummaries 只保留核心字段 + summary 前 120 字
        persisted.volumeSummaries = persisted.volumeSummaries.map((v) => ({
          ...v,
          summary: v.summary?.slice(0, 120) ?? '',
          key_events: v.key_events?.slice(0, 3) ?? [],
        }))
        // chapters 只保留元数据（已有 to_meta 逻辑，这里确保无 content）
        persisted.chapters = persisted.chapters.map((c) => ({
          ...c,
          content: '',
        }))
        return persisted
      },

      // 恢复完成后：清洗已有数据（去重 + 同步 chapters）
      onRehydrateStorage: () => () => {
        setTimeout(() => {
          useGenerationStore.setState((s) => {
            const patch: Partial<GenerationState> = {}

            // 1️⃣ 清洗 timeline：按 chapter_number 去重，保留最后一条
            const seen = new Map<number, TimelineEntry>()
            s.timeline.forEach((t) => seen.set(t.chapter_number, t))
            const dedupedTimeline = Array.from(seen.values()).sort(
              (a, b) => a.chapter_number - b.chapter_number,
            )
            if (dedupedTimeline.length !== s.timeline.length) {
              patch.timeline = dedupedTimeline
            }

            // 2️⃣ 同步 chapter → chapters
            if (s.chapter && s.chapter.content) {
              const exists = s.chapters.some((c) => c.chapter_number === s.chapter!.chapter_number)
              if (!exists) {
                patch.chapters = [...s.chapters, s.chapter].sort(
                  (a, b) => a.chapter_number - b.chapter_number,
                )
              }
            }

            return Object.keys(patch).length > 0 ? patch : s
          })
        }, 0)
      },
    },
  ),
)
