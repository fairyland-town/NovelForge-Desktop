import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
 checkArcResolution,
 exportChapterTxt,
 fetchChapterContent,
 fetchChapterFromOutlineStream,
 fetchChapterMetadata,
 fetchChapterStream,
 generateArcsForVolume,
 generateArcSummary,
 generateBatchExpand,
 generateBatchOutlines,
 generateChapterOutline,
 generateNovelSummary,
 generateVolumeSummary,
 reviewChapter,
 saveChapterContent,
} from '../../services/api'
import { useGenerationStore, restoreChapterBackup } from '../../stores/generationStore'
import { getApiBase } from '../../lib/tauri'
import { useReadOnlyToast } from '../useReadOnlyToast'
import ReadOnlyBanner from '../ReadOnlyBanner'
import NovelTitleBanner from '../NovelTitleBanner'
import Loading from '../common/Loading'
import type { Chapter, ChapterOutline, ReviewResult, StoryArc } from '../../types'
import TimelinePanel from './TimelinePanel'
import ChaptersReviewPanel from './ChaptersReviewPanel'
import { Input } from '../ui/input'
import { Textarea } from '../ui/textarea'

interface Props {
 onBack: () => void
}

export default function ChapterStep({ onBack }: Props) {
 const navigate = useNavigate()
 const {
  world, characters, style, plot,
  chapter, isGenerating, timeline,
  chapterOutline, generationConfig,
  temp_injection, batchOutlines,
  setChapter, setGenerating, updateChapter,
  addTimelineEntry,
  addChapter,
  setChapterOutline, setBatchOutlines,
  updateChapterOutlineItem,
  addChapterOutlineItem,
  removeChapterOutlineItem,
  setGenerationConfig,
  setTempInjection,
  isNavigatedBack,
  chapters,
  addVolumeSummary, setNovelSummary,
  arcs, currentArcIndex, arcSummaries,
  addArc, updateArc, setCurrentArcIndex, addArcSummary,
  setArcs,
  volumes, setVolumes,
  isCompleting, isCompleted,
  setCompleting, setCompleted,
  loadForeshadowingFromBackend,
 } = useGenerationStore()

 /* ── 初始化迁移：已有 chapter 但未加入 chapters[] ── */
 useEffect(() => {
  if (chapter && chapter.content) {
   const exists = chapters.some((c) => c.chapter_number === chapter.chapter_number)
   if (!exists) {
    addChapter(chapter, true)
   }
  }
 }, []) // eslint-disable-line react-hooks/exhaustive-deps

 /* ── 按需加载：优先从 localStorage 备份恢复，其次从后端加载 ── */
 useEffect(() => {
  if (chapter && !chapter.content) {
   // 优先检查 localStorage 备份（异步保存可能未完成就关闭了页面）
   const backup = restoreChapterBackup(chapter.chapter_number)
   if (backup && backup.content) {
    useGenerationStore.setState({ chapter: backup })
    return
   }
   fetchChapterContent(chapter.chapter_number).then((data) => {
    if (data) {
     const fullChapter = data as unknown as Chapter
     useGenerationStore.setState({ chapter: fullChapter })
    }
   })
  }
 }, []) // eslint-disable-line react-hooks/exhaustive-deps

 /* ── 卷+弧初始化：从 plot 初始化到 store ── */
 useEffect(() => {
  if (plot?.volumes && plot.volumes.length > 0 && volumes.length === 0) {
   setVolumes(plot.volumes)
  }
  if (plot?.arcs && plot.arcs.length > 0 && arcs.length === 0) {
   setArcs(plot.arcs)
  }
 }, []) // eslint-disable-line react-hooks/exhaustive-deps


 /* ── 只读模式：顶栏穿梭回看 ──────────── */
 const readOnly = isNavigatedBack

 /* ── 🔒 童锁：独立于只读，上锁后只能查看 ── */
 const [childLock, setChildLock] = useState(false)
 const locked = readOnly || childLock || isCompleted

 /* ── 只读 Toast 拦截 ───────────────────── */
 const { readOnlyCaptureHandler, ToastContainer } = useReadOnlyToast()

 /** 如果 store 中已有 chapter，初始化时保持其章节序号；否则从 timeline 推算下一章 */
 const initialChapterNum = chapter
  ? chapter.chapter_number
  : timeline.length > 0
   ? timeline[timeline.length - 1].chapter_number + 1
   : 1
 const [chapterNum, setChapterNum] = useState(initialChapterNum)
 const storeChapterPrevSummary = useGenerationStore((s) => s.chapter_prev_summary)
 const [prevSummary, setPrevSummary] = useState(() => {
  if (storeChapterPrevSummary) return storeChapterPrevSummary
  if (timeline.length > 0) return timeline[timeline.length - 1].summary
  return ''
 })
 // 同步 prevSummary 变更回 store（持久化用）
 const setChapterPrevSummary = useGenerationStore((s) => s.setChapterPrevSummary)
 useEffect(() => {
  setChapterPrevSummary(prevSummary)
 }, [prevSummary, setChapterPrevSummary])
 const [error, setError] = useState('')

 /* ── 编辑器本地状态（与 store.chapter 解耦） ── */
 // 优先从 store.chapter 读取，其次从 localStorage 备份恢复
 const [editorContent, setEditorContent] = useState(() => {
  if (chapter?.content) return chapter.content
  const backup = restoreChapterBackup(chapter?.chapter_number ?? initialChapterNum)
  return backup?.content ?? ''
 })
 const [editorTitle, setEditorTitle] = useState(() => {
  if (chapter?.title) return chapter.title
  const backup = restoreChapterBackup(chapter?.chapter_number ?? initialChapterNum)
  return backup?.title ?? `第 ${initialChapterNum} 章`
 })

 /* ── 编辑器内容变更时，防抖同步到 store（页面切换后不丢失） ── */
 const syncTimerRef = useRef<ReturnType<typeof setTimeout>>()
 useEffect(() => {
  if (!editorContent && !editorTitle) return
  clearTimeout(syncTimerRef.current)
  syncTimerRef.current = setTimeout(() => {
   setChapter({
    id: chapter?.id ?? crypto.randomUUID(),
    plot_id: chapter?.plot_id ?? plot?.id ?? '',
    act_order: chapter?.act_order ?? null,
    arc_id: chapter?.arc_id ?? null,
    volume_order: chapter?.volume_order ?? null,
    chapter_number: chapterNum,
    title: editorTitle || `第 ${chapterNum} 章`,
    content: editorContent,
    word_count: editorContent.length,
    summary: chapter?.summary ?? null,
    status: chapter?.status ?? 'draft',
    version: chapter?.version ?? 1,
    created_at: chapter?.created_at ?? new Date().toISOString(),
    updated_at: new Date().toISOString(),
   }, true)
  }, 500)
  return () => clearTimeout(syncTimerRef.current)
 }, [editorContent, editorTitle, chapterNum]) // eslint-disable-line react-hooks/exhaustive-deps

 /** 编辑器是否正在从后端加载章节内容 */
 const [editorLoading, setEditorLoading] = useState(false)
 /** 跳过首次 mount 时的 useEffect（初始值已由 useState 设置） */
 const editorInitRef = useRef(true)
 /** 生成完成后跳过 useEffect 对后端的重新拉取，避免竞态清空编辑器 */
 const skipNextChaptersEffect = useRef(false)

 /** 切换章节序号时，自动加载对应章节内容到编辑器 */
 useEffect(() => {
  // 首次 mount：跳过，初始值已由 useState 设置
  if (editorInitRef.current) {
   editorInitRef.current = false
   return
  }
  // 生成完成后 setChapter 触发的 chapters 变更：跳过，编辑器内容已由生成 handler 直接设置
  if (skipNextChaptersEffect.current) {
   skipNextChaptersEffect.current = false
   return
  }

  // 如果 store 中已有当前章节的内容（未保存的草稿），不要用后端数据覆盖
  if (chapter && chapter.chapter_number === chapterNum && chapter.content) {
   return
  }

  // 无论 chapters 数组中是否存在，都尝试从后端加载章节内容
  setEditorLoading(true)
  fetchChapterContent(chapterNum).then((data) => {
   if (data) {
    // 后端有该章节：加载内容到编辑器
    setEditorContent((data as unknown as Chapter).content || '')
    setEditorTitle((data as unknown as Chapter).title || `第 ${chapterNum} 章`)
    // 同步更新 chapters 数组（如果不存在则添加）
    const chapterData = data as unknown as Chapter
    if (!chapters.find((c) => c.chapter_number === chapterNum)) {
     addChapter(chapterData, true)
    }
   } else {
    // 后端没有该章节：清空编辑器，准备新建
    setEditorContent('')
    setEditorTitle(`第 ${chapterNum} 章`)
   }
  }).catch(() => {
   // 加载失败：清空编辑器
   setEditorContent('')
   setEditorTitle(`第 ${chapterNum} 章`)
  }).finally(() => {
   setEditorLoading(false)
  })
 }, [chapterNum]) // eslint-disable-line react-hooks/exhaustive-deps

 /* ── 移动端 Tab ──────────────── */
 const [mobileTab, setMobileTab] = useState<'editor' | 'timeline' | 'review'>('editor')

 /* ── 流式/扩写 状态 ─────────── */
 const [streamContent, setStreamContent] = useState('')
 const [streamTitle, setStreamTitle] = useState('')
 const [streaming, setStreaming] = useState(false)
 const aborterRef = useRef<AbortController | null>(null)
 const textareaRef = useRef<HTMLTextAreaElement>(null)
 const streamContentRef = useRef('')

 /* ── 细纲生成状态 ───────────── */
 const [generatingOutline, setGeneratingOutline] = useState(false)

 /* ── 记忆提取状态 ───────────── */
 const [savingMemory, setSavingMemory] = useState(false)
 /** 当前章节序号是否已保存到 timeline（元数据提取完成后为 true） */
 const chapterSaved = timeline.some((t) => t.chapter_number === chapterNum)
 /** 当前章节内容是否已保存到后端（从已持久化的 chapters[] 派生，组件重挂载不丢失） */
 const chapterContentSaved = chapters.some((c) => c.chapter_number === chapterNum)
 /** 标记当前章节是否由 AI 生成（用于区分：仅 AI 生成后才触发审核） */
 const isAiGeneratedRef = useRef(false)

 /* ── 章节审核状态 ───────────── */
 const [reviewing, setReviewing] = useState(false)
 const [reviewResult, setReviewResult] = useState<ReviewResult | null>(null)
 const [reviewPanelOpen, setReviewPanelOpen] = useState(false)
 const [reviewEnabled, setReviewEnabled] = useState(true) // 默认开启

 // 从后端读取审核开关状态
 useEffect(() => {
  const apiBase = getApiBase()
  fetch(`${apiBase}/api/config`, {
   headers: { 'X-Workspace-ID': localStorage.getItem('novel_active_project') ?? '' },
  })
   .then((r) => r.json())
   .then((data) => {
    setReviewEnabled((data.review_enabled ?? 'True') === 'True')
   })
   .catch(() => {})
 }, [])

 /* ── 🎬 导演加戏成功徽章 ────── */
 const [showSuccessBadge, setShowSuccessBadge] = useState(false)

 /* ── ✅ 弧线完成通知 ────── */
 const [arcCompletedNotice, setArcCompletedNotice] = useState<string | null>(null)

 /* ── 生成模式 Tab ─────────────── */
 const [generationMode, setGenerationMode] = useState<'single' | 'batch' | 'quick'>('single')
 const [generatingBatchOutline, setGeneratingBatchOutline] = useState(false)
 const [expandingBatch, setExpandingBatch] = useState(false)
 const batchSize = generationConfig.batch_size || 8

 /* ── 自动滚动 ───────────────── */
 useEffect(() => {
  if (textareaRef.current) {
   textareaRef.current.scrollTop = textareaRef.current.scrollHeight
  }
 }, [streamContent])

 useEffect(() => {
  return () => {
   aborterRef.current?.abort()
  }
 }, [])

 /* ── 细纲：折叠面板 ─────────── */
 const [outlineCollapsed, setOutlineCollapsed] = useState(false)

 /* ================================================================
   第一步：生成本章细纲
   ================================================================ */
 const handleGenerateOutline = async () => {
  if (!world || !plot) return
  setError('')
  setGeneratingOutline(true)
  setGenerating(true)

  try {
   const store = useGenerationStore.getState()
   const storeArcs = store.arcs
   const storeArcIdx = store.currentArcIndex
   const currentArcRaw = storeArcs.length > 0 && storeArcIdx < storeArcs.length ? storeArcs[storeArcIdx] : null
   const currentArc = currentArcRaw ? { ...currentArcRaw, is_last_arc: storeArcs.slice(storeArcIdx + 1).every(a => a.status === 'completed') } : null
   const outline = await generateChapterOutline(
    world,
    characters,
    plot,
    prevSummary.trim(),
    chapterNum,
    style ?? undefined,
    timeline,
    generationConfig.target_total_chapters,
    generationConfig.words_per_chapter,
    store.volumeSummaries,
    store.novelSummary,
    store.arcSummaries,
    currentArc,
   )
   setChapterOutline(outline)
   setOutlineCollapsed(false)
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '细纲生成失败')
  } finally {
   setGeneratingOutline(false)
   setGenerating(false)
  }
 }

 /* ================================================================
   第二步：确认细纲 → 扩写正文
   ================================================================ */
 const handleConfirmOutlineAndGenerate = async () => {
  if (!world || !plot || !chapterOutline) return
  setError('')
  setGenerating(true)
  setStreaming(true)
  setStreamContent('')
  setStreamTitle('')
  streamContentRef.current = ''

  const store = useGenerationStore.getState()
  const storeArcs = store.arcs
  const storeArcIdx = store.currentArcIndex
  const currentArcRaw = storeArcs.length > 0 && storeArcIdx < storeArcs.length ? storeArcs[storeArcIdx] : null
  const currentArc = currentArcRaw ? { ...currentArcRaw, is_last_arc: storeArcs.slice(storeArcIdx + 1).every(a => a.status === 'completed') } : null

  try {
   await fetchChapterFromOutlineStream(
    world,
    characters,
    plot,
    prevSummary.trim(),
    chapterNum,
    chapterOutline,
    {
     onChunk: (text: string) => {
      setStreamContent((prev) => {
       const next = prev + text
       streamContentRef.current = next
       return next
      })
     },
     onDone: (title: string, wordCount: number) => {
      setStreaming(false)
      setGenerating(false)
      const content = streamContentRef.current
      isAiGeneratedRef.current = true // 标记为 AI 生成，审核仅在此时触发
      skipNextChaptersEffect.current = true
      setChapter({
       plot_id: plot.id,
       chapter_number: chapterNum,
       title,
       content,
       word_count: wordCount,
       status: 'completed',
      } as Chapter, true)
      setEditorContent(content)
      setEditorTitle(title)

      /* ── 🎬 导演加戏成功反馈 ── */
      if (temp_injection?.trim()) {
       setShowSuccessBadge(true)
       setTempInjection('')
       setTimeout(() => setShowSuccessBadge(false), 3000)
      }
     },
     onError: (message: string) => {
      setStreaming(false)
      setGenerating(false)
      setError(message)
     },
    },
    generationConfig.target_total_chapters,
    generationConfig.words_per_chapter,
    style ?? undefined,
    timeline,
    temp_injection,
    store.volumeSummaries,
    store.novelSummary,
    store.arcSummaries,
    currentArc,
   )
  } catch (e: unknown) {
   if ((e as Error).name === 'AbortError') return
   setStreaming(false)
   setGenerating(false)
   setError(e instanceof Error ? e.message : '扩写生成失败')
  }
 }

 /* ================================================================
   批量模式：第一步 — 批量生成细纲
   ================================================================ */
 const handleBatchGenerateOutlines = async () => {
  if (!world || !plot) return
  setError('')
  setGeneratingBatchOutline(true)
  setGenerating(true)

  try {
   const store = useGenerationStore.getState()
   const storeArcs = store.arcs
   const storeArcIdx = store.currentArcIndex
   const currentArcRaw = storeArcs.length > 0 && storeArcIdx < storeArcs.length ? storeArcs[storeArcIdx] : null
   const currentArc = currentArcRaw ? { ...currentArcRaw, is_last_arc: storeArcs.slice(storeArcIdx + 1).every(a => a.status === 'completed') } : null
   const outlines = await generateBatchOutlines(
    world, characters, plot,
    chapterNum, batchSize, prevSummary.trim(),
    style ?? undefined, timeline,
    generationConfig.target_total_chapters,
    generationConfig.words_per_chapter,
    store.volumeSummaries, store.novelSummary,
    store.arcSummaries, currentArc,
   )
   setBatchOutlines(outlines)
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '批量细纲生成失败')
  } finally {
   setGeneratingBatchOutline(false)
   setGenerating(false)
  }
 }

 /* ================================================================
   批量模式：第二步 — 确认细纲 → 流式批量扩写
   ================================================================ */
 const handleBatchExpand = async () => {
  if (!world || !plot || batchOutlines.length === 0) return
  setError('')
  setExpandingBatch(true)
  setGenerating(true)
  setStreaming(true)
  setStreamContent('')

  try {
   const store = useGenerationStore.getState()
   const storeArcs = store.arcs
   const storeArcIdx = store.currentArcIndex
   const currentArcRaw = storeArcs.length > 0 && storeArcIdx < storeArcs.length ? storeArcs[storeArcIdx] : null
   const currentArc = currentArcRaw ? { ...currentArcRaw, is_last_arc: storeArcs.slice(storeArcIdx + 1).every(a => a.status === 'completed') } : null

   let allChapters: Chapter[] = []
   let currentContent = '' // 当前章节的流式内容

   await generateBatchExpand(
    world, characters, plot,
    chapterNum, batchOutlines,
    prevSummary.trim(),
    {
     onChunk: (content) => {
      // 字级流式输出，和单章流式完全一样
      currentContent += content
      setStreamContent(currentContent)
     },
     onChapterStart: (chapterNumber, title) => {
      // 新章节开始，清空当前内容
      currentContent = `【第 ${chapterNumber} 章】${title}\n\n`
      setStreamContent(currentContent)
     },
     onChapterDone: (chapter) => {
      skipNextChaptersEffect.current = true
      addChapter(chapter, true)
      allChapters = [...allChapters, chapter]
      // 章节完成，显示该章完整内容 + 后续章节进度
      let display = ''
      for (const c of allChapters) {
       display += `【第 ${c.chapter_number} 章】${c.title}（${c.word_count} 字）\n${c.content}\n\n`
      }
      if (allChapters.length < batchSize) {
       display += `✅ 已完成 ${allChapters.length}/${batchSize} 章，即将开始下一章...`
       currentContent = '' // 重置，准备下一章
      }
      setStreamContent(display)
     },
     onDone: (chapters) => {
      allChapters = chapters
     },
     onError: (message) => {
      setError(message)
     },
    },
    style ?? undefined, timeline,
    generationConfig.target_total_chapters,
    generationConfig.words_per_chapter,
    store.volumeSummaries, store.novelSummary,
    store.arcSummaries, currentArc,
   )

   // 更新状态
   if (allChapters.length > 0) {
    const lastChapter = allChapters[allChapters.length - 1]
    setChapterNum(lastChapter.chapter_number + 1)
    skipNextChaptersEffect.current = true
    setChapter(lastChapter, true)
    setEditorContent(lastChapter.content)
    setEditorTitle(lastChapter.title)
    setPrevSummary(lastChapter.summary || '')
    // 最终显示所有章节正文
    let display = `🎉 批量扩写完成！共 ${allChapters.length} 章\n\n`
    for (const c of allChapters) {
     display += `【第 ${c.chapter_number} 章】${c.title}（${c.word_count} 字）\n${c.content}\n\n`
    }
    setStreamContent(display)
   }
   setBatchOutlines([]) // 清空细纲
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '批量扩写失败')
  } finally {
   setExpandingBatch(false)
   setGenerating(false)
   setStreaming(false)
  }
 }

 /* ================================================================
   原有：流式生成（保留兼容）
   ================================================================ */
 const handleGenerateStream = async () => {
  if (!world || !plot) return
  setError('')
  setGenerating(true)
  setStreaming(true)
  setStreamContent('')
  setStreamTitle('')

  const controller = new AbortController()
  aborterRef.current = controller

  const store = useGenerationStore.getState()
  const storeArcs = store.arcs
  const storeArcIdx = store.currentArcIndex
  const currentArcRaw = storeArcs.length > 0 && storeArcIdx < storeArcs.length ? storeArcs[storeArcIdx] : null
  const currentArc = currentArcRaw ? { ...currentArcRaw, is_last_arc: storeArcs.slice(storeArcIdx + 1).every(a => a.status === 'completed') } : null

  try {
   await fetchChapterStream(
    world,
    characters,
    plot,
    prevSummary.trim(),
    chapterNum,
    {
     onChunk: (text: string) => {
      setStreamContent((prev) => {
       const next = prev + text
       streamContentRef.current = next
       return next
      })
     },
     onDone: (title: string, wordCount: number) => {
      setStreaming(false)
      setGenerating(false)
      const content = streamContentRef.current
      isAiGeneratedRef.current = true // 标记为 AI 生成，审核仅在此时触发
      skipNextChaptersEffect.current = true
      setChapter({
       plot_id: plot.id,
       chapter_number: chapterNum,
       title,
       content,
       word_count: wordCount,
       status: 'completed',
      } as Chapter, true)
       // 同步更新编辑器本地状态
       setEditorContent(content)
       setEditorTitle(title)
     },
     onError: (message: string) => {
      setStreaming(false)
      setGenerating(false)
      setError(message)
     },
    },
    style ?? undefined,
    timeline,
    generationConfig.target_total_chapters,
    generationConfig.words_per_chapter,
    store.volumeSummaries,
    store.novelSummary,
    store.arcSummaries,
    currentArc,
    store.temp_injection,
   )
  } catch (e: unknown) {
   if ((e as Error).name === 'AbortError') return
   setStreaming(false)
   setGenerating(false)
   setError(e instanceof Error ? e.message : '流式生成失败')
  }
 }

 // handleChange 已移除：编辑器直接操作本地 editorContent/editorTitle

 /* ── 确认并保存本章 → 记忆提取 ── */
 const handleSaveAndExtractMemory = useCallback(async () => {
  if (!editorContent || !world) return
  isAiGeneratedRef.current = false // 手动保存，不是 AI 生成 → 审核不触发
  setSavingMemory(true)
  setError('')

  try {
   // 从编辑器状态构建 chapter 对象，以 chapterNum 为索引
   const ch: Chapter = {
    id: crypto.randomUUID(),
    plot_id: plot?.id ?? '',
    act_order: null,
    arc_id: null,
    volume_order: null,
    chapter_number: chapterNum,
    title: editorTitle || `第 ${chapterNum} 章`,
    content: editorContent,
    word_count: editorContent.length,
    summary: null,
    status: 'completed',
    version: 1,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
   }

   // 1. 先确保 POST 到达后端（触发 _extract_and_update_state 后台任务）
   await saveChapterContent(chapterNum, ch)
   // 2. 再更新本地 store（skipSave=true，不重复发 POST）
   skipNextChaptersEffect.current = true
   setChapter(ch, true)

   // 导出章节为 txt 文件
   exportChapterTxt(chapterNum, ch).catch((e) => { console.warn(`第 ${chapterNum} 章导出 TXT 失败:`, e) })

   // 轮询后台元数据缓存（后台 LLM 提取通常需要 15~90 秒，给足 120 秒窗口）
   let metadata: Record<string, unknown> | null = null
   const maxAttempts = 40
   for (let attempt = 0; attempt < maxAttempts; attempt++) {
    await new Promise((r) => setTimeout(r, 3000))
    metadata = await fetchChapterMetadata(chapterNum)
    if (metadata) break
    if (attempt > 0 && attempt % 5 === 0) {
     console.info(`[元数据提取] 第 ${chapterNum} 章等待中... (${attempt * 3}s/${maxAttempts * 3}s)`)
    }
   }

   if (metadata) {
    // 后端已标准化，直接使用扁平字段
    const entry = {
     chapter_number: chapterNum,
     summary: (metadata.summary as string) || '',
     state_changes: (metadata.state_changes as string) || '',
     scene_location: (metadata.scene_location as string) || '',
     emotional_state: (metadata.emotional_state as string) || '',
     cliffhanger: (metadata.cliffhanger as string) || '',
     pending_actions: (metadata.pending_actions as string) || '',
     tension_level: (metadata.tension_level as number) || 3,
    }
    addTimelineEntry(entry)
    // structured_prev_summary 兼容：字符串 / 对象 / 缺失
    const rawPrev = metadata.structured_prev_summary
    let prevText: string
    if (typeof rawPrev === 'string') {
     prevText = rawPrev
    } else if (rawPrev && typeof rawPrev === 'object') {
     prevText = Object.values(rawPrev as Record<string, string>).filter(Boolean).join('\n')
    } else {
     prevText = entry.summary
    }
    setPrevSummary(prevText)
    // 后端已更新伏笔注册表，同步刷新到前端 store
    await loadForeshadowingFromBackend()
   } else {
    // 元数据提取失败，通知用户但不阻塞流程
    console.warn(`第 ${chapterNum} 章元数据提取超时，时间线和伏笔未更新。可手动重新保存章节触发提取。`)
   }

   // ── 自动触发卷级摘要（每 10 章） ──
   const store = useGenerationStore.getState()
   const tl = store.timeline
   const chNum = chapterNum

   if (chNum > 0 && chNum % 10 === 0) {
    const volNum = Math.ceil(chNum / 10)
    const startCh = (volNum - 1) * 10 + 1
    const endCh = chNum
    const chapterSummaries = tl
     .filter((t) => t.chapter_number >= startCh && t.chapter_number <= endCh)
     .map((t) => ({
      chapter_number: t.chapter_number,
      summary: t.summary,
      state_changes: t.state_changes,
     }))

    // 检查是否有缺失的章节（元数据提取失败）
    const coveredChapters = new Set(chapterSummaries.map((s) => s.chapter_number))
    const missingChapters: number[] = []
    for (let i = startCh; i <= endCh; i++) {
     if (!coveredChapters.has(i)) missingChapters.push(i)
    }
    if (missingChapters.length > 0) {
     console.warn(`卷 ${volNum} 摘要：以下章节元数据缺失，摘要可能不完整: ${missingChapters.join(', ')}`)
    }

    if (chapterSummaries.length >= 5) {
     try {
      const volResult = await generateVolumeSummary(
       volNum, startCh, endCh, chapterSummaries, world,
      )
      addVolumeSummary(volResult)

      // ── 有 2+ 卷时自动更新全书摘要 ──
      const updatedVolumes = [...store.volumeSummaries, volResult]
      if (updatedVolumes.length >= 2) {
       const novelResult = await generateNovelSummary(
        world.novel_title || world.name,
        store.style?.genre || '通用',
        chNum,
        updatedVolumes,
        store.world_description,
       )
       setNovelSummary(novelResult)
      }
     } catch {
      // 摘要生成失败不阻塞主流程
     }
    }
   }

   // ── 弹性弧线引擎：每 5 章检查弧线状态 ──
   if (chNum % 5 === 0 && store.arcs.length > 0 && plot) {
    const arcIdx = store.currentArcIndex
    const activeArc = store.arcs[arcIdx]
    if (activeArc && activeArc.status === 'active') {
     const arcChapter = chNum - activeArc.start_chapter + 1
     const arcProgress = arcChapter / activeArc.planned_chapters

     // 弧线进度 >= 80%：检查冲突是否解决
     if (arcProgress >= 0.8) {
      try {
       const checkResult = await checkArcResolution(
        activeArc.core_conflict,
        activeArc.resolution,
        store.timeline.filter(
         (t) => t.chapter_number >= activeArc.start_chapter,
        ),
       )

       if (checkResult.resolved) {
        // 冲突已解决 → 弧线完成，生成摘要
        const arcTl = store.timeline.filter(
         (t) => t.chapter_number >= activeArc.start_chapter
          && t.chapter_number <= chNum,
        )
        const arcSummaryResult = await generateArcSummary(
         { id: activeArc.id, title: activeArc.title,
           start_chapter: activeArc.start_chapter,
           end_chapter: chNum },
         arcTl.map((t) => ({
          chapter_number: t.chapter_number,
          summary: t.summary,
          state_changes: t.state_changes,
         })),
        )
        addArcSummary(arcSummaryResult)
        // 标记当前弧线为 completed
        updateArc(arcIdx, { ...activeArc, status: 'completed', end_chapter: chNum })
        // 显示弧线完成通知
        setArcCompletedNotice(`✅ 弧「${activeArc.title}」冲突已解决！`)
        setTimeout(() => setArcCompletedNotice(null), 5000)

        // ── 检查是否需要切换到下一卷 ──
        const currentVolume = activeArc.volume_order
        const volumeArcs = store.arcs.filter((a) => a.volume_order === currentVolume)
        const allVolumeArcsDone = volumeArcs.every((a) => a.status === 'completed' || a.id === activeArc.id)

        if (allVolumeArcsDone && plot?.volumes && plot.volumes.length > 0) {
         // 当前卷所有弧完成 → 检查是否有下一卷
         const nextVolume = plot.volumes.find((v) => v.order === currentVolume + 1)
         if (nextVolume) {
          // 自动为下一卷生成弧线
          try {
           const estimatedChapters = nextVolume.arcs?.reduce((sum, a) => sum + a.planned_chapters, 0) || 200
           let startCh = chNum + 1
           // 兼容层：volumes 优先，否则从 acts 转换
           const allVols = (plot?.volumes && plot.volumes.length > 0)
            ? plot.volumes
            : (plot?.acts || []).map((act) => ({
               order: act.order,
               title: act.title.replace(/^第[一二三四五六七八九十\d]+幕[：:]\s*/, '') || act.title,
               summary: act.summary,
               estimated_chapters: act.planned_chapters || 200,
              }))
           const arcsResult = await generateArcsForVolume(
            nextVolume,
            world!, characters!,
            generationConfig.target_total_chapters || 300,
            useGenerationStore.getState().novelSummary,
            useGenerationStore.getState().arcSummaries,
            store.timeline.map((t) => ({ chapter_number: t.chapter_number, summary: t.summary })),
            nextVolume.order,
            estimatedChapters,
            startCh,
            allVols.map((v) => ({
             order: v.order,
             title: v.title,
             summary: v.summary,
             estimated_chapters: v.estimated_chapters,
            })),
           )
           // 将生成的弧线添加到 store
           arcsResult.arcs.forEach((arcData, ai) => {
            const newArc: StoryArc = {
             id: crypto.randomUUID(),
             title: arcData.title,
             summary: arcData.summary,
             order: store.arcs.length + ai + 1,
             volume_order: nextVolume.order,
             planned_chapters: arcData.planned_chapters,
             start_chapter: startCh,
             end_chapter: null,
             status: ai === 0 ? 'active' : 'planned',
             core_conflict: arcData.core_conflict,
             key_characters: arcData.key_characters,
             resolution: arcData.resolution,
             phases: arcData.phases || [],
             emotional_arc: arcData.emotional_arc || '',
            }
            addArc(newArc)
            startCh += arcData.planned_chapters
           })
           if (arcsResult.arcs.length > 0) {
            setCurrentArcIndex(store.arcs.length) // 指向第一个新弧
           }
          } catch {
           // 卷弧线生成失败不阻塞主流程
          }
         }
        } else {
         // 还有未完成的弧 → 激活下一个
         if (arcIdx + 1 < store.arcs.length) {
          const nextArc = store.arcs[arcIdx + 1]
          updateArc(arcIdx + 1, { ...nextArc, status: 'active' })
          setCurrentArcIndex(arcIdx + 1)
         }
        }
       } else {
        // 冲突未解决 → 弧自动延长，更新 planned_chapters
        const newPlanned = arcChapter + 10
        if (newPlanned <= activeArc.planned_chapters * 1.5) {
         updateArc(arcIdx, { ...activeArc, planned_chapters: newPlanned })
        }
        // 超过 1.5 倍时不做自动延长，前端 progressTip 会显示警告
       }
      } catch {
       // 冲突检查失败不阻塞主流程
      }
     }
    }
   }

   // ── 完结检测：isCompleting 状态下，所有弧完成 → 标记完结 ──
   const completingState = useGenerationStore.getState().isCompleting
   if (completingState) {
    const currentArcs = useGenerationStore.getState().arcs
    const allDone = currentArcs.length > 0 && currentArcs.every((a) => a.status === 'completed')
    if (allDone) {
     // 在当前章节内容末尾追加完结标记
     const curChapter = useGenerationStore.getState().chapter
     if (curChapter && curChapter.content && !curChapter.content.includes('【本书已完结】')) {
      const completedContent = curChapter.content + '\n\n【本书已完结】'
      updateChapter('content', completedContent)
      // 同步更新 chapters 列表中的内容
      const store = useGenerationStore.getState()
      const updatedChapters = store.chapters.map((c) =>
       c.chapter_number === curChapter.chapter_number
        ? { ...c, content: completedContent }
        : c,
      )
      useGenerationStore.setState({ chapters: updatedChapters })
     }
     setCompleted(true)
    }
   }
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '记忆提取失败')
  } finally {
   setSavingMemory(false)
  }
 }, [editorContent, editorTitle, chapterNum, world, characters, plot, setChapter, addTimelineEntry, addVolumeSummary, setNovelSummary, arcSummaries, addArc, updateArc, setCurrentArcIndex, addArcSummary, updateChapter, setCompleted, generationConfig])

 /* ── 章节审核+一致性校验（合并调用） ─────────────────── */
 const handleReviewChapter = useCallback(async () => {
  if (!chapter?.content || !world) return
  setReviewing(true)
  setReviewResult(null)
  try {
   // 前 3 章摘要
   const recentSummaries = timeline
    .slice(-3)
    .map((t) => `第${t.chapter_number}章：${t.summary}`)
    .join('\n')
   // 当前弧线上下文
   const currentArcRaw = arcs.length > 0 && currentArcIndex < arcs.length ? arcs[currentArcIndex] : null
   const arcContext = currentArcRaw
    ? `弧线「${currentArcRaw.title}」核心冲突：${currentArcRaw.core_conflict}\n预期结局：${currentArcRaw.resolution}`
    : ''
   // 近期时间线
   const recentTimeline = timeline
    .slice(-5)
    .map((t) => `第${t.chapter_number}章：${t.summary}${t.state_changes ? ' | ' + t.state_changes : ''}`)
    .join('\n')
   // 世界观规则
   const worldRules = world.core_rules || ''
   const result = await reviewChapter(
    chapter.content,
    chapter.chapter_number,
    recentSummaries,
    arcContext,
    '',
    worldRules,
    recentTimeline,
   )
   // 合并后返回 {review, consistency}，取 review 部分展示
   setReviewResult(result.review)
   setReviewPanelOpen(true)
  } catch {
   // 审核失败不阻塞流程
   setReviewResult(null)
  } finally {
   setReviewing(false)
  }
 }, [chapter, world, timeline, arcs, currentArcIndex])

 /* ── 章节审核：生成完成后自动触发（受设置开关控制） ── */
 const reviewTriggeredRef = useRef<number>(0)
 useEffect(() => {
  if (reviewEnabled && isAiGeneratedRef.current && chapter?.content && chapter.chapter_number !== reviewTriggeredRef.current) {
   reviewTriggeredRef.current = chapter.chapter_number
   isAiGeneratedRef.current = false // 消费掉标记，防止重复触发
   handleReviewChapter()
  }
 }, [reviewEnabled, chapter?.content, chapter?.chapter_number, handleReviewChapter])

 /* ── 生成下一章 ────────────── */
 const handleNextChapter = () => {
  // 先保存当前章节到后端（触发元数据提取，不等结果）
  const curContent = editorContent
  const curTitle = editorTitle
  const curNum = chapterNum
  if (curContent && world && !chapterSaved) {
   const ch: Chapter = {
    id: crypto.randomUUID(),
    plot_id: plot?.id ?? '',
    act_order: null,
    arc_id: null,
    volume_order: null,
    chapter_number: curNum,
    title: curTitle || `第 ${curNum} 章`,
    content: curContent,
    word_count: curContent.length,
    summary: null,
    status: 'completed',
    version: 1,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
   }
   saveChapterContent(curNum, ch).catch(() => {})
  }
  setChapter(null)
  setChapterOutline(null)
  skipNextChaptersEffect.current = false
  setChapterNum((n) => n + 1)
  if (timeline.length > 0) {
   setPrevSummary(timeline[timeline.length - 1].summary)
  }
  setStreamContent('')
  setStreamTitle('')
  setShowSuccessBadge(false)
  setArcCompletedNotice(null)
  setReviewResult(null)
  setReviewPanelOpen(false)
 }

 // displayContent/displayTitle 已移除：编辑器直接使用 editorContent/editorTitle

 /* ── 计算进度提示（智能完结 + 弧线感知） ── */
 const progressTip = (() => {
  // 已完结
  if (isCompleted) return { text: '🎉 本书已完结', color: 'text-green-600 bg-green-50 dark:bg-green-500/[0.08] border-green-200 dark:border-green-500/20' }
  // 收束写作中
  if (isCompleting) return { text: '🏁 收束写作中...', color: 'text-green-500 bg-green-50 dark:bg-green-500/[0.08] border-green-200 dark:border-green-500/20' }
  // 卷+弧感知模式优先
  const activeArc = arcs.length > 0 && currentArcIndex < arcs.length ? arcs[currentArcIndex] : null
  if (activeArc && activeArc.status === 'active') {
   const arcChapter = chapterNum - activeArc.start_chapter + 1
   const arcPct = arcChapter / activeArc.planned_chapters
   const volLabel = volumes.length > 0 ? `第${activeArc.volume_order}卷·` : ''
   if (arcPct >= 1.5) return { text: `⚠️ ${volLabel}弧「${activeArc.title}」已超出预设 (${arcChapter}/${activeArc.planned_chapters})`, color: 'text-red-500 bg-red-50 dark:bg-[#FF3B30]/[0.08] border-red-200 dark:border-[#FF3B30]/[0.2]' }
   if (arcPct >= 0.9) return { text: `🚨 ${volLabel}弧「${activeArc.title}」终章`, color: 'text-red-500 bg-red-50 dark:bg-[#FF3B30]/[0.08] border-red-200 dark:border-[#FF3B30]/[0.2]' }
   if (arcPct >= 0.7) return { text: `🔥 ${volLabel}弧「${activeArc.title}」高潮`, color: 'text-amber-500 bg-amber-50 dark:bg-[#FF9500]/[0.08] border-amber-200 dark:border-[#FF9500]/[0.2]' }
   return { text: `📖 ${volLabel}弧「${activeArc.title}」第 ${arcChapter}/${activeArc.planned_chapters} 章 (${Math.round(arcPct * 100)}%)`, color: 'text-purple-500 bg-purple-50 dark:bg-purple-500/[0.08] border-purple-200 dark:border-purple-500/[0.2]' }
  }
  // 所有弧已完成（但未正式完结）
  if (arcs.length > 0 && arcs.every((a) => a.status === 'completed')) {
   return { text: '✅ 全部弧线已完成', color: 'text-green-500 bg-green-50 dark:bg-green-500/[0.08] border-green-200 dark:border-green-500/20' }
  }
  // 全书完结模式
  const total = generationConfig.target_total_chapters
  if (!total || total <= 0) return null
  const pct = chapterNum / total
  if (pct >= 0.9) return { text: '🚨 完结冲刺：最终章', color: 'text-red-500 bg-red-50 dark:bg-[#FF3B30]/[0.08] border-red-200 dark:border-[#FF3B30]/[0.2]' }
  if (pct >= 0.7) return { text: '🔥 高潮阶段：收拢支线', color: 'text-amber-500 bg-amber-50 dark:bg-[#FF9500]/[0.08] border-amber-200 dark:border-[#FF9500]/[0.2]' }
  return { text: `📖 铺垫阶段：第 ${chapterNum}/${total} 章 (${Math.round(pct * 100)}%)`, color: 'text-indigo-500 bg-indigo-50 dark:bg-[#0A84FF]/[0.08] border-indigo-200 dark:border-[#0A84FF]/[0.2]' }
 })()

 return (
  <>
   {/* ── 只读 Toast 容器（fixed 定位，居于视口顶层） ── */}
   <ToastContainer />

   {/* ── 只读 Alert ──────────────────────────────── */}
   <ReadOnlyBanner />

   {/* ── 书名横幅 ──────────────────────────────── */}
   <NovelTitleBanner />

   <div
    className="flex flex-col md:flex-row md:gap-4 h-full"
    onClickCapture={(e) => readOnlyCaptureHandler(readOnly, e)}
   >
    {/* ── 移动端 Tab 栏 ── */}
    <div className="md:hidden flex gap-1 mb-3 bg-gray-100 dark:bg-white/[0.06] rounded-xl p-1">
     {([
      { key: 'editor', label: '✏️ 编辑' },
      { key: 'timeline', label: '🧠 时间线' },
      { key: 'review', label: '📚 章节回顾' },
     ] as const).map((tab) => (
      <button
       key={tab.key}
       onClick={() => setMobileTab(tab.key)}
       className={`flex-1 py-2 text-xs font-medium rounded-lg transition-colors ${
        mobileTab === tab.key
         ? 'bg-white dark:bg-[#2C2C2E] text-gray-800 dark:text-white shadow-sm'
         : 'text-gray-500 dark:text-[#98989D] hover:text-gray-700 dark:text-white/80'
       }`}
      >
       {tab.label}
      </button>
     ))}
    </div>

    {/* ── 左侧主编辑区 ── */}
    <div className={`flex-1 min-w-0 overflow-y-auto max-h-[80vh] pr-0 md:pr-2 ${mobileTab !== 'editor' ? 'hidden md:block' : ''}`}>

    <div className="flex items-center justify-between mb-4">
     <h2 className="text-xl font-bold text-[#1D1D1F] dark:text-white">📖 章节生成</h2>
     {/* ── 🔒 童锁切换按钮 ── */}
     <button
      type="button"
      onClick={() => setChildLock((v) => !v)}
      disabled={readOnly}
      className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors shrink-0 ${
       childLock
        ? 'bg-rose-50 dark:bg-[#FF3B30]/[0.08] border-rose-200 dark:border-[#FF3B30]/[0.2] text-rose-600 dark:text-[#FF3B30] hover:bg-rose-100'
        : 'bg-gray-50 dark:bg-white/[0.04] border-gray-200 dark:border-white/[0.08] text-gray-500 dark:text-[#98989D] hover:bg-gray-100 dark:hover:bg-white/[0.06] '
      } ${readOnly ? 'opacity-40 cursor-not-allowed' : 'cursor-pointer'}`}
      title={
       readOnly
        ? '历史查看模式下无法操作童锁'
        : childLock
         ? '解锁后可修改和生成'
         : '上锁后只能查看，不能修改和生成'
      }
     >
      {childLock ? '🔒 已锁' : '🔓 童锁'}
     </button>
    </div>

    {world && (
     <p className="text-sm text-gray-500 dark:text-[#98989D] mb-1">
      世界：<span className="font-medium text-gray-700 dark:text-white/80">{world.name}</span>
     </p>
    )}
    {plot && (
     <p className="text-sm text-gray-500 dark:text-[#98989D] mb-4">
      核心冲突：<span className="font-medium text-gray-700 dark:text-white/80">{plot.core_conflict?.slice(0, 60)}</span>
     </p>
    )}

    {/* ── 🎬 导演加戏成功徽章 ── */}
    {showSuccessBadge && (
     <div className="mb-3 px-4 py-3 bg-emerald-50 dark:bg-[#34C759]/[0.08] border border-emerald-300 rounded-lg text-sm text-emerald-800 font-medium animate-fadeIn shadow-sm transition-opacity duration-500">
      ✅ 导演加戏已成功融入本章剧情！
     </div>
    )}

    {/* ── ✅ 弧线完成通知 ── */}
    {arcCompletedNotice && (
     <div className="mb-3 px-4 py-3 bg-green-50 dark:bg-[#34C759]/[0.08] border border-green-300 dark:border-green-500/40 rounded-lg text-sm text-green-800 dark:text-green-300 font-medium animate-fadeIn shadow-sm transition-opacity duration-500">
      {arcCompletedNotice}
     </div>
    )}

    {/* ────────────────────────────────
      生成配置面板（折叠）
    ──────────────────────────────── */}
    <details className="mb-4 border border-gray-200 dark:border-white/[0.08] rounded-lg bg-gray-50 dark:bg-white/[0.04] ">
     <summary className="px-4 py-2.5 text-sm font-medium text-gray-600 dark:text-white/70 cursor-pointer hover:bg-gray-100 dark:bg-white/[0.06] rounded-lg transition-colors select-none">
      ⚙️ 生成配置（单章字数）
     </summary>
     <div className="p-4 space-y-3 border-t border-gray-200 dark:border-white/[0.08]">
      <div className="flex items-center gap-4">
       <label className="text-sm font-medium text-gray-600 dark:text-white/70 w-32 shrink-0">
        单章目标字数
       </label>
       <Input
        inputSize="sm"
        type="number"
        className="w-40"
        min={500}
        max={50000}
        value={generationConfig.words_per_chapter}
        onChange={(e) => {
         setGenerationConfig({ words_per_chapter: Math.max(500, Number(e.target.value)) })
        }}
        disabled={locked}
       />
       <span className="text-xs text-gray-400 dark:text-[#98989D]/70">默认 3000</span>
      </div>
     </div>
    </details>

    {/* ── 智能完结进度提示 ── */}
    {progressTip && (
     <div className={`mb-3 px-3 py-2 rounded-lg border text-xs ${progressTip.color}`}>
      {progressTip.text}
     </div>
    )}

    {/* ── 🎯 卷+弧进度总览（只读，弧线在 PlotStep 生成） ── */}
    {plot?.volumes && plot.volumes.length > 0 && (
     <div className="mb-4 p-3 border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-lg bg-indigo-50/30 dark:bg-[#0A84FF]/[0.04]">
      <div className="flex items-center justify-between mb-2">
       <span className="text-xs font-bold text-indigo-700 dark:text-[#64D2FF]">
        📚 {plot.volumes.length} 卷 · {arcs.length} 弧
       </span>
       {arcs.length > 0 && currentArcIndex < arcs.length && (
        <span className="text-xs text-purple-600 dark:text-purple-300">
         当前：第{arcs[currentArcIndex]?.volume_order}卷·弧「{arcs[currentArcIndex]?.title}」
        </span>
       )}
      </div>
      <div className="flex flex-wrap gap-1.5">
       {plot.volumes.map((vol) => {
        const volArcs = arcs.filter((a) => a.volume_order === vol.order)
        const hasArcs = volArcs.length > 0
        const isCompleted = hasArcs && volArcs.every((a) => a.status === 'completed')
        const isActive = volArcs.some((a) => a.status === 'active')
        return (
         <span
          key={vol.id}
          className={`text-xs px-2 py-1 rounded-full ${
           isCompleted
            ? 'bg-green-100 dark:bg-green-500/20 text-green-700 dark:text-green-300'
            : isActive
             ? 'bg-indigo-100 dark:bg-[#0A84FF]/20 text-indigo-700 dark:text-[#64D2FF]'
             : 'bg-gray-100 dark:bg-white/[0.06] text-gray-500 dark:text-[#98989D]'
          }`}
         >
          {isCompleted ? '✅' : isActive ? '📖' : '📚'} 第{vol.order}卷
          {hasArcs ? `(${volArcs.length}弧)` : '· 请先生成弧线'}
         </span>
        )
       })}
      </div>
      {arcs.length === 0 && (
       <p className="text-xs text-amber-600 dark:text-[#FF9500] mt-2">
        ⚠️ 尚未生成弧线，请返回「剧情大纲」页面生成弧线后再写章节
       </p>
      )}
     </div>
    )}

    {/* ── 记忆状态提示 ── */}
    {chapterSaved && (
     <div className="mb-3 px-3 py-2 bg-emerald-50 dark:bg-[#34C759]/[0.08] border border-emerald-200 dark:border-[#34C759]/[0.2] rounded-lg text-xs text-emerald-700 dark:text-[#34C759] animate-fadeIn">
      ✅ 本章记忆已保存到全局时间线，下一章节将自动继承前情提要
     </div>
    )}
    {timeline.length > 0 && !chapterSaved && (
     <div className="mb-3 px-3 py-2 bg-indigo-50 dark:bg-[#0A84FF]/[0.08] border border-indigo-100 dark:border-[#0A84FF]/[0.15] rounded-lg text-xs text-indigo-600 dark:text-[#64D2FF]/80">
      🧠 当前已累积 {timeline.length} 条剧情记忆，生成新章节时会自动注入前情提要
     </div>
    )}

    {/* ── 表单：章节序号 & 前文概要 ── */}
    <div className="space-y-3 mb-6">
     <div>
      <label className="block text-sm font-medium text-gray-700 dark:text-white/80 mb-1">
       章节序号
      </label>
      <Input
       inputSize="sm"
       type="number"
       className="w-24"
       min={1}
       value={chapterNum}
       onChange={(e) => setChapterNum(Math.max(1, Number(e.target.value)))}
       disabled={streaming || generatingOutline || locked}
      />
     </div>
     <div>
      <label className="block text-sm font-medium text-gray-700 dark:text-white/80 mb-1">
       前文概要（可选，用于防止断层）
      </label>
      <Textarea
       rows={2}
       placeholder="上一章发生了什么..."
       value={prevSummary}
       onChange={(e) => setPrevSummary(e.target.value)}
       disabled={streaming || generatingOutline || locked}
      />
     </div>
    </div>

    {/* ═══════════════════════════════════════
      生成模式 Tab 切换
      ═══════════════════════════════════════ */}
    <div className="mb-6 border border-gray-200 dark:border-white/[0.08] rounded-lg overflow-hidden">
     {/* Tab 栏 */}
     <div className="flex bg-gray-50 dark:bg-white/[0.04] border-b border-gray-200 dark:border-white/[0.08]">
      {([
       { key: 'single' as const, label: '📝 单章生成', desc: '细纲→编辑→扩写' },
       { key: 'batch' as const, label: `📦 批量生成(${batchSize}章)`, desc: '批量细纲→批量扩写' },
       { key: 'quick' as const, label: '⚡ 快速生成', desc: '跳过细纲，直接出正文' },
      ]).map((tab) => (
       <button
        key={tab.key}
        className={`flex-1 px-3 py-3 text-center transition-colors ${
         generationMode === tab.key
          ? 'bg-white dark:bg-[#2C2C2E] text-indigo-700 dark:text-[#64D2FF] border-b-2 border-indigo-500'
          : 'text-gray-500 dark:text-[#98989D] hover:text-gray-700 dark:hover:text-white/80 hover:bg-gray-100 dark:hover:bg-white/[0.06]'
        }`}
        onClick={() => {
         setGenerationMode(tab.key)
         if (tab.key !== 'batch') setBatchOutlines([])
        }}
        disabled={isGenerating || locked}
       >
        <div className="text-sm font-medium">{tab.label}</div>
        <div className="text-xs opacity-60 mt-0.5">{tab.desc}</div>
       </button>
      ))}
     </div>

     {/* ── Tab 内容面板 ── */}
     <div className="p-4">

      {/* ═══ Tab 1: 单章生成 ═══ */}
      {generationMode === 'single' && (
       <div className="space-y-4">
        {!chapterOutline ? (
         <div className="text-center py-4">
          <button
           className="bg-indigo-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
           disabled={isGenerating || locked}
           onClick={handleGenerateOutline}
          >
           {generatingOutline ? <Loading mini text="AI 正在设计细纲…" /> : '✨ 生成本章细纲'}
          </button>
         </div>
        ) : (
         <>
          <div className="flex items-center justify-between">
           <span className="text-sm font-medium text-indigo-700 dark:text-[#64D2FF]">
            📋 {chapterOutline.title}
           </span>
           <div className="flex gap-2">
            <button
             className="text-xs text-indigo-500 hover:text-indigo-700 dark:text-[#64D2FF] underline"
             onClick={() => setOutlineCollapsed(!outlineCollapsed)}
            >
             {outlineCollapsed ? '展开编辑' : '折叠'}
            </button>
            <button
             className="text-xs text-gray-400 hover:text-red-400"
             onClick={() => setChapterOutline(null)}
             disabled={locked}
            >
             重新生成
            </button>
           </div>
          </div>

          {!outlineCollapsed && (
           <div className="space-y-2">
            {chapterOutline.items.map((item, idx) => (
             <div key={idx} className="flex gap-2 items-start bg-white dark:bg-[#2C2C2E] rounded-lg p-3 border border-indigo-100 dark:border-[#0A84FF]/[0.15] shadow-sm">
              <span className="text-xs font-bold text-indigo-400 mt-1.5 shrink-0 w-6">#{item.order}</span>
              <div className="flex-1 space-y-1">
               <Input
                inputSize="sm"
                value={item.title}
                onChange={(e) => updateChapterOutlineItem(idx, { title: e.target.value })}
                placeholder="小节标题"
                disabled={locked}
               />
               <Textarea
                className="text-xs"
                rows={2}
                value={item.description}
                onChange={(e) => updateChapterOutlineItem(idx, { description: e.target.value })}
                placeholder="展开描述"
                disabled={locked}
               />
              </div>
              <button
               className="text-red-400 hover:text-red-600 text-lg leading-none mt-1 disabled:opacity-30"
               onClick={() => removeChapterOutlineItem(idx)}
               disabled={locked}
              >×</button>
             </div>
            ))}
            <button
             className="text-xs text-indigo-500 hover:text-indigo-700 dark:text-[#64D2FF] border border-dashed border-indigo-300 rounded-lg px-3 py-1.5 hover:bg-indigo-50 dark:bg-[#0A84FF]/[0.08] transition-colors disabled:opacity-30"
             onClick={() => addChapterOutlineItem()}
             disabled={locked}
            >
             + 添加情节小节
            </button>
           </div>
          )}

          <div>
           <label className="block text-xs font-medium text-amber-700 mb-1">🎬 导演临时加戏（可选）</label>
           <Textarea
            rows={2}
            placeholder="例如：让男二号意外发现一件神秘法器..."
            value={temp_injection ?? ''}
            onChange={(e) => setTempInjection(e.target.value || null)}
            disabled={isGenerating || locked}
           />
          </div>

          <button
           className="bg-emerald-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors w-full text-center"
           disabled={isGenerating || chapterOutline.items.length < 2 || locked}
           onClick={handleConfirmOutlineAndGenerate}
          >
           {streaming
            ? <Loading mini text={`正在扩写（目标 ${generationConfig.words_per_chapter} 字）…`} />
            : `🚀 确认细纲并生成正文（${generationConfig.words_per_chapter} 字）`}
          </button>
          {chapterOutline.items.length < 2 && (
           <p className="text-xs text-red-400">至少需要 2 个小节才能扩写</p>
          )}
         </>
        )}
       </div>
      )}

      {/* ═══ Tab 2: 批量生成 ═══ */}
      {generationMode === 'batch' && (
       <div className="space-y-4">
        {batchOutlines.length === 0 ? (
         <div className="text-center py-4">
          <button
           className="bg-indigo-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
           disabled={isGenerating || locked}
           onClick={handleBatchGenerateOutlines}
          >
           {generatingBatchOutline
            ? <Loading mini text={`正在生成第 ${chapterNum}~${chapterNum + batchSize - 1} 章细纲…`} />
            : `✨ 生成 ${batchSize} 章细纲（第 ${chapterNum}~${chapterNum + batchSize - 1} 章）`}
          </button>
         </div>
        ) : (
         <>
          {batchOutlines.map((outline: ChapterOutline, oIdx: number) => (
           <div key={oIdx} className="bg-white dark:bg-[#2C2C2E] rounded-lg p-3 border border-indigo-100 dark:border-[#0A84FF]/[0.15]">
            <div className="text-xs font-semibold text-indigo-600 dark:text-[#64D2FF] mb-2">
             第 {outline.chapter_number} 章：{outline.title}
            </div>
            <div className="space-y-1">
             {(outline.items || []).map((item: { order: number; title: string; description: string }, iIdx: number) => (
              <div key={iIdx} className="flex gap-2 items-start text-xs">
               <span className="text-indigo-400 font-bold shrink-0">#{item.order}</span>
               <div className="flex-1">
                <span className="font-medium">{item.title}</span>
                {item.description && <span className="text-gray-500 ml-1">— {item.description}</span>}
               </div>
              </div>
             ))}
            </div>
           </div>
          ))}
          <div className="flex gap-2">
           <button
            className="flex-1 bg-emerald-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-center"
            disabled={isGenerating || locked}
            onClick={handleBatchExpand}
           >
            {expandingBatch
             ? <Loading mini text={`正在流式批量扩写 ${batchSize} 章…请耐心等待`} />
             : `🚀 确认细纲并批量扩写 ${batchSize} 章`}
           </button>
           <button
            className="px-4 py-2.5 text-sm text-gray-500 border border-gray-200 dark:border-white/[0.08] rounded-lg hover:bg-gray-50 dark:hover:bg-white/[0.04]"
            onClick={() => setBatchOutlines([])}
            disabled={isGenerating || locked}
           >
            重新生成
           </button>
          </div>
         </>
        )}
       </div>
      )}

      {/* ═══ Tab 3: 快速生成 ═══ */}
      {generationMode === 'quick' && (
       <div className="text-center py-4 space-y-3">
        <p className="text-sm text-gray-500 dark:text-[#98989D]">
         跳过细纲步骤，AI 直接生成正文。适合简单过渡章节。
        </p>
        <button
         className="bg-indigo-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
         disabled={isGenerating || locked}
         onClick={handleGenerateStream}
        >
         {streaming
          ? <Loading mini text="执笔泼墨中，AI 正在撰写正文爆款章节…" />
          : `🚀 直接生成第 ${chapterNum} 章（${generationConfig.words_per_chapter} 字）`}
        </button>
       </div>
      )}
     </div>
    </div>


    {error && <p className="text-red-500 text-sm mt-2">{error}</p>}

    {/* ── 正文输出 / 编辑区域（始终显示，删除章节后可直接编辑） ── */}
     {editorLoading && (
      <div className="mt-6 px-4 py-3 border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-lg bg-indigo-50/30 dark:bg-[#0A84FF]/[0.04]">
       <Loading mini text={`正在加载第 ${chapterNum} 章内容…`} />
      </div>
     )}
     <div className="mt-6 border border-gray-200 dark:border-white/[0.08] rounded-lg p-4 bg-gray-50 dark:bg-white/[0.04] space-y-3">
      <div>
       <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">章节标题</label>
       <Input
        value={streaming ? streamTitle : editorTitle}
        onChange={(v) => {
         setStreamTitle(v.target.value)
         setEditorTitle(v.target.value)
        }}
        readOnly={streaming || locked || editorLoading}
       />
      </div>

      <div>
       <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">
        正文内容
        {streaming && (
         <span className="text-indigo-500 font-normal ml-2">⏳ 打字机效果加载中...</span>
        )}
       </label>
       <textarea
        ref={textareaRef}
        className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none font-mono leading-relaxed"
        rows={16}
        value={streaming ? streamContent : editorContent}
        onChange={(v) => setEditorContent(v.target.value)}
        readOnly={streaming || locked || editorLoading}
       />
      </div>

      <div className="flex items-center justify-between">
       <p className="text-xs text-gray-400 dark:text-[#98989D]/70">
        字数：{(streaming ? streamContent : editorContent).length}
        {streaming && '（流式传输中，实时累加）'}
        {!streaming && generationConfig.words_per_chapter > 0 && (
         <span className={(streaming ? streamContent : editorContent).length < generationConfig.words_per_chapter * 0.7 ? ' text-red-400' : ' text-green-500'}>
          {' '}/ 目标 {generationConfig.words_per_chapter}
         </span>
        )}
       </p>
      </div>
     </div>

    {/* ── 章节审核结果面板 ── */}
    {reviewing && (
     <div className="mt-4 p-4 border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-lg bg-indigo-50/30 dark:bg-[#0A84FF]/[0.04]">
      <div className="flex items-center gap-2">
       <Loading mini text="审核员正在审阅本章…" />
       <span className="text-xs text-indigo-600 dark:text-[#64D2FF]">五维度质量评估中</span>
      </div>
     </div>
    )}
    {reviewResult && reviewPanelOpen && (
     <div className={`mt-4 p-4 border rounded-lg transition-all ${
      reviewResult.passed
       ? 'border-emerald-200 dark:border-[#34C759]/[0.2] bg-emerald-50/30 dark:bg-[#34C759]/[0.04]'
       : 'border-amber-200 dark:border-[#FF9500]/[0.2] bg-amber-50/30 dark:bg-[#FF9500]/[0.04]'
     }`}>
      {/* 标题栏 */}
      <div className="flex items-center justify-between mb-3">
       <div className="flex items-center gap-2">
        <span className="text-lg">{reviewResult.passed ? '✅' : '⚠️'}</span>
        <div>
         <h4 className="text-sm font-semibold text-gray-800 dark:text-white">
          审核{reviewResult.passed ? '通过' : '未通过'} · 总分 {reviewResult.total_score}
         </h4>
         {reviewResult.summary && (
          <p className="text-[10px] text-gray-500 dark:text-[#98989D] mt-0.5">{reviewResult.summary}</p>
         )}
        </div>
       </div>
       <button
        className="text-xs text-gray-400 dark:text-[#98989D] hover:text-gray-600 dark:hover:text-white"
        onClick={() => setReviewPanelOpen(false)}
       >
        ✕
       </button>
      </div>

      {/* 维度评分条 */}
      <div className="space-y-2">
       {reviewResult.dimensions.map((dim) => {
        const dimLabel: Record<string, string> = {
         arc_alignment: '🎯 弧线合规',
         continuity: '🔗 连续性',
         plot_holes: '🕳️ 剧情合理',
         character_consistency: '👤 角色一致',
         transition_natural: '🔄 衔接自然',
        }
        const color = dim.score >= 70 ? 'bg-emerald-500' : dim.score >= 50 ? 'bg-amber-500' : 'bg-red-500'
        return (
         <div key={dim.name}>
          <div className="flex items-center justify-between mb-1">
           <span className="text-xs text-gray-600 dark:text-white/70">{dimLabel[dim.name] || dim.name}</span>
           <span className={`text-xs font-bold ${
            dim.score >= 70 ? 'text-emerald-600 dark:text-[#34C759]' : dim.score >= 50 ? 'text-amber-600 dark:text-[#FF9500]' : 'text-red-500'
           }`}>{dim.score}</span>
          </div>
          <div className="w-full h-1.5 bg-gray-200 dark:bg-white/[0.1] rounded-full overflow-hidden">
           <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${dim.score}%` }} />
          </div>
          {/* 问题列表 */}
          {dim.issues.length > 0 && (
           <ul className="mt-1 space-y-0.5">
            {dim.issues.map((issue, i) => (
             <li key={i} className="text-[10px] text-amber-600 dark:text-[#FF9500] pl-2 before:content-['•'] before:mr-1">
              {issue}
             </li>
            ))}
           </ul>
          )}
         </div>
        )
       })}
      </div>

      {/* 操作按钮 */}
      <div className="flex gap-2 mt-3">
       <button
        className="text-xs px-3 py-1.5 rounded bg-indigo-100 dark:bg-[#0A84FF]/[0.1] text-indigo-700 dark:text-[#64D2FF] hover:bg-indigo-200 dark:hover:bg-[#0A84FF]/[0.2] transition-colors"
        onClick={handleReviewChapter}
        disabled={reviewing}
       >
        🔄 重新审核
       </button>
       {!reviewResult.passed && (
        <button
         className="text-xs px-3 py-1.5 rounded bg-amber-100 dark:bg-[#FF9500]/[0.1] text-amber-700 dark:text-[#FF9500] hover:bg-amber-200 dark:hover:bg-[#FF9500]/[0.2] transition-colors"
         onClick={() => {
          // 将审核意见作为导演加戏注入，重新生成
          const issues = reviewResult.dimensions
           .flatMap((d) => d.issues)
           .slice(0, 3)
           .join('；')
          if (issues) {
           setTempInjection(`修正以下问题：${issues}`)
          }
          setReviewResult(null)
          setReviewPanelOpen(false)
         }}
        >
         🔧 带审核意见重新生成
        </button>
       )}
      </div>
     </div>
    )}

    {/* ── 底部按钮组 ── */}
    <div className="flex items-center justify-between mt-6">
     <div className="flex flex-wrap gap-3">
      <button
       className="border border-gray-300 dark:border-white/[0.1] text-gray-600 dark:text-white/70 px-5 py-2.5 rounded-lg font-medium hover:bg-gray-50 dark:hover:bg-white/[0.04] transition-colors"
       onClick={onBack}
      >
       ← 返回
      </button>

      {/* 确认并保存本章（有内容即可点击，保存到 chapterNum 对应章节） */}
      <button
       className="bg-emerald-600 text-white px-5 py-2.5 rounded-lg font-medium hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
       disabled={savingMemory || locked || !editorContent || streaming}
       onClick={handleSaveAndExtractMemory}
      >
       {savingMemory
        ? <Loading mini text="AI 正在提取记忆…" />
        : chapterSaved
         ? '💾 重新保存本章'
         : '💾 确认并保存本章'}
      </button>

      {/* 生成下一章 */}
      {chapterContentSaved && (
       <button
        className="bg-amber-500 text-white px-5 py-2.5 rounded-lg font-medium hover:bg-amber-600 transition-colors animate-fadeIn"
        disabled={locked}
        onClick={handleNextChapter}
       >
        📝 生成下一章（第 {chapterNum + 1} 章）
       </button>
      )}
     </div>

     {/* 🧹 清空本页输入：清空当前页输入内容，不触碰已生成章节 */}
     {!locked && !isCompleted && (
      <button
       type="button"
       onClick={() => {
        useGenerationStore.getState().clearCurrentStepData(4)
        setPrevSummary('')
        setError('')
       }}
       className="flex items-center gap-1.5 px-4 py-2 text-sm text-gray-400 dark:text-[#98989D]/70 border border-gray-200 dark:border-white/[0.08] rounded-md hover:text-red-500 hover:border-red-200 dark:border-[#FF3B30]/[0.2] hover:bg-red-50 dark:hover:bg-[#FF3B30]/[0.08] transition-colors shrink-0"
       title="清空当前页面的输入内容"
      >
       🧹 清空本页输入
      </button>
     )}

     {/* ➕ 续写新卷：所有弧完成后可点击 */}
     {arcs.length > 0 && !isCompleted && !isCompleting && (() => {
      const lastArc = arcs[arcs.length - 1]
      const lastArcDone = lastArc.status === 'completed'
      return lastArcDone
     })() && (
      <button
       type="button"
       onClick={() => navigate('/arc-continuation')}
       className="flex items-center gap-1.5 px-4 py-2 text-sm font-medium text-purple-700 dark:text-purple-300 border border-purple-300 dark:border-purple-500/30 rounded-md hover:bg-purple-100 dark:hover:bg-purple-500/[0.1] transition-colors shrink-0"
       title="续写新卷（超出大纲）"
      >
       ➕ 续写新卷
      </button>
     )}

     {/* 🏁 正式完结 */}
     {arcs.length > 0 && !isCompleted && (() => {
      const lastArc = arcs[arcs.length - 1]
      const arcChapter = chapterNum - lastArc.start_chapter + 1
      const arcProgress = arcChapter / lastArc.planned_chapters
      const nearEnd = arcProgress >= 0.8 || lastArc.status === 'completed'
      return nearEnd
     })() && (
      <button
       type="button"
       onClick={() => {
        setCompleting(true)
        // 设置 target_total_chapters 为当前章+5，触发 90% 收束节奏
        setGenerationConfig({ target_total_chapters: chapterNum + 5 })
       }}
       disabled={isCompleting}
       className={`flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded-md transition-colors shrink-0 ${
        isCompleting
         ? 'bg-green-600 text-white cursor-default'
         : 'bg-green-600 text-white hover:bg-green-700 animate-pulse'
       }`}
       title="进入完结收束阶段，继续写到剧情自然结束"
      >
       🏁 {isCompleting ? '收束写作中...' : '正式完结'}
      </button>
     )}
    </div>
   </div>

   {/* ── 🎉 完结状态展示 ── */}
   {isCompleted && (
    <div className="mb-4 p-6 border-2 border-green-300 dark:border-green-500/40 rounded-xl bg-green-50 dark:bg-green-500/[0.08] text-center">
     <p className="text-2xl font-bold text-green-700 dark:text-green-300 mb-2">🎉 本书已完结</p>
     <p className="text-sm text-green-600 dark:text-green-400">
      共 {chapters.length} 章 · {volumes.length > 0 ? `${volumes.length} 卷 · ` : ''}{arcs.length} 弧
     </p>
     {volumes.length > 0 ? (
      <div className="mt-3 flex flex-wrap justify-center gap-2">
       {volumes.map((vol) => (
        <span
         key={vol.id}
         className="text-xs px-2 py-1 rounded-full bg-green-100 dark:bg-green-500/20 text-green-700 dark:text-green-300"
        >
         ✅ 第{vol.order}卷：{vol.title}
        </span>
       ))}
      </div>
     ) : arcs.length > 0 && (
      <div className="mt-3 flex flex-wrap justify-center gap-2">
       {arcs.map((arc) => (
        <span
         key={arc.id}
         className="text-xs px-2 py-1 rounded-full bg-green-100 dark:bg-green-500/20 text-green-700 dark:text-green-300"
        >
         ✅ {arc.title}
        </span>
       ))}
      </div>
     )}
    </div>
   )}

   {/* ── 移动端：Tab 内容区 ── */}
   <div className={`md:hidden ${mobileTab === 'timeline' ? '' : 'hidden'}`}>
    <div className="bg-white dark:bg-[#2C2C2E] dark:bg-[#2C2C2E]/60 backdrop-blur-sm rounded-2xl border border-white/50 shadow-lg p-4 max-h-[70vh] overflow-y-auto">
     <TimelinePanel locked={locked} mobileInline />
    </div>
   </div>
   <div className={`md:hidden ${mobileTab === 'review' ? '' : 'hidden'}`}>
    <div className="bg-white dark:bg-[#2C2C2E] dark:bg-[#2C2C2E]/60 backdrop-blur-sm rounded-2xl border border-white/50 shadow-lg p-4 max-h-[70vh] overflow-y-auto">
     <ChaptersReviewPanel mobileInline />
    </div>
   </div>

   {/* ── PC 端：右侧面板组 ── */}
   <div className="hidden md:flex shrink-0 h-full flex-col gap-4">
    <TimelinePanel locked={locked} />
    <ChaptersReviewPanel />
   </div>
  </div>
  </>
 )
}
