/* ──────────────────────────────────────────────
   useAutoSaveDraft — 后端物理草稿箱自动存/取 Hook

   职责：
   1. 页面首次加载时，从后端 GET /api/archive/load 读取草稿
   2. 订阅 Store 状态变化，防抖 2s 后自动写入后端草稿箱
   3. 仅在有实际小说数据（world 存在）时写入，避免空状态覆盖
   4. 增量存档：检测变化字段，只传输差异（PATCH）

   增量策略：
   - 首次保存或 world 变更 → 全量 POST
   - 后续变更 → 对比 prevSnapshot，只 PATCH 变化字段
   ────────────────────────────────────────────── */

import { useEffect, useRef } from 'react'
import {
  loadDraftFromBackend,
  saveDraftToBackend,
  saveDraftIncremental,
} from '../services/api'
import { useGenerationStore } from '../stores/generationStore'

const AUTO_SAVE_DEBOUNCE_MS = 2000

/* ── 保存状态类型（供 UI 展示） ── */
export type SaveStatus = 'idle' | 'saving' | 'saved' | 'error'

/* ── 后端 snake_case → 前端 camelCase 字段映射表 ── */
const SNAKE_TO_CAMEL: Record<string, string> = {
  max_unlocked_step: 'maxUnlockedStep',
  chapter_outline: 'chapterOutline',
  generation_config: 'generationConfig',
  male_lead_name: 'male_lead_name',
  female_lead_name: 'female_lead_name',
  temp_injection: 'temp_injection',
  world_style_hint: 'world_style_hint',
  character_extra_hint: 'character_extra_hint',
  plot_hint: 'plot_hint',
  chapter_prev_summary: 'chapter_prev_summary',
  novel_title: 'novel_title',
  world_description: 'world_description',
  plot_idea: 'plot_idea',
  source_inspiration_id: 'sourceInspirationId',
}

function toCamelCaseKeys(obj: Record<string, unknown>): Record<string, unknown> {
  const result: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(obj)) {
    const camelKey = SNAKE_TO_CAMEL[key] ?? key
    result[camelKey] = value
  }
  return result
}

const CAMEL_TO_SNAKE: Record<string, string> = Object.fromEntries(
  Object.entries(SNAKE_TO_CAMEL).map(([snake, camel]) => [camel, snake]),
)

function toSnakeCaseKeys(obj: Record<string, unknown>): Record<string, unknown> {
  const result: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(obj)) {
    const snakeKey = CAMEL_TO_SNAKE[key] ?? key
    result[snakeKey] = value
  }
  return result
}

function diffSnapshots(
  prev: Record<string, unknown>,
  next: Record<string, unknown>,
): Record<string, unknown> {
  const changed: Record<string, unknown> = {}
  for (const [key, nextVal] of Object.entries(next)) {
    const prevVal = prev[key]
    if (JSON.stringify(prevVal) !== JSON.stringify(nextVal)) {
      changed[key] = nextVal
    }
  }
  return changed
}

function snapshotFromState(state: Record<string, unknown>): Record<string, unknown> {
  const snap: Record<string, unknown> = {}
  const persistKeys = [
    'step', 'style', 'world', 'world_description', 'characters', 'plot',
    'plot_idea', 'chapter', 'chapters', 'timeline', 'novel_title',
    'maxUnlockedStep', 'chapterOutline', 'generationConfig',
    'male_lead_name', 'female_lead_name', 'temp_injection',
    'world_style_hint', 'character_extra_hint', 'plot_hint',
    'chapter_prev_summary', 'sourceInspirationId',
    'volumeSummaries', 'novelSummary',
    'arcs', 'arcSummaries', 'currentArcIndex',
    'book_description', 'volumes', 'foreshadowing',
  ]
  for (const key of persistKeys) {
    if (key in state) {
      let val = state[key]
      if (key === 'chapter' && val && typeof val === 'object') {
        val = { ...(val as Record<string, unknown>), content: '' }
      }
      snap[key] = val
    }
  }
  return snap
}

export function useAutoSaveDraft() {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const prevSnapshotRef = useRef<Record<string, unknown> | null>(null)
  const isFirstSaveRef = useRef(true)
  const saveStatusRef = useRef<SaveStatus>('idle')
  const savedAtRef = useRef<number>(0)

  /* ── 1. 页面首次加载：从后端草稿箱恢复进度 ── */
  useEffect(() => {
    const doLoad = async () => {
      // 无论后端结果如何，先用当前 Store 快照初始化 prevSnapshot
      // （Zustand persist 已在 Store 创建时同步恢复 localStorage）
      prevSnapshotRef.current = snapshotFromState(
        useGenerationStore.getState() as unknown as Record<string, unknown>,
      )

      try {
        const res = await loadDraftFromBackend()
        if (res.draft) {
          const draft = toCamelCaseKeys(res.draft as Record<string, unknown>)
          delete draft.isGenerating

          // 仅当 localStorage 无有效数据时才用后端草稿覆盖
          // 避免后端旧数据覆盖用户最新编辑
          const currentWorld = useGenerationStore.getState().world
          if (!currentWorld) {
            useGenerationStore.setState(draft)
          }

          // 用合并后的最新状态更新快照
          prevSnapshotRef.current = snapshotFromState(
            useGenerationStore.getState() as unknown as Record<string, unknown>,
          )
          isFirstSaveRef.current = false
        } else {
          // 后端无数据 — 保留 localStorage 已恢复的数据，不做 reset
          isFirstSaveRef.current = false
        }
      } catch {
        // 后端不可用 — 保留 localStorage 数据
        isFirstSaveRef.current = false
      }
    }
    doLoad()
  }, [])

  /* ── 2. 订阅 Store 变化，防抖写入后端草稿箱（增量） ── */
  useEffect(() => {
    const unsub = useGenerationStore.subscribe((state) => {
      if (!state.world) return

      if (timerRef.current) clearTimeout(timerRef.current)
      timerRef.current = setTimeout(() => {
        const currentSnap = snapshotFromState(state as unknown as Record<string, unknown>)

        if (isFirstSaveRef.current || !prevSnapshotRef.current) {
          isFirstSaveRef.current = false
          saveStatusRef.current = 'saving'
          const stateForSave = {
            ...state,
            chapter: state.chapter ? { ...state.chapter, content: '' } : null,
          }
          saveDraftToBackend(stateForSave as typeof state)
            .then(() => { saveStatusRef.current = 'saved'; savedAtRef.current = Date.now() })
            .catch(() => { saveStatusRef.current = 'error' })
          prevSnapshotRef.current = currentSnap
          return
        }

        const changed = diffSnapshots(prevSnapshotRef.current, currentSnap)
        const changedKeys = Object.keys(changed)
        if (changedKeys.length === 0) return

        const changedSnake = toSnakeCaseKeys(changed)

        if (changedKeys.length <= 3) {
          saveStatusRef.current = 'saving'
          saveDraftIncremental(changedSnake)
            .then(() => { saveStatusRef.current = 'saved'; savedAtRef.current = Date.now() })
            .catch(() => {
              saveStatusRef.current = 'error'
              const stateForSave = {
                ...state,
                chapter: state.chapter ? { ...state.chapter, content: '' } : null,
              }
              saveDraftToBackend(stateForSave as typeof state)
                .then(() => { saveStatusRef.current = 'saved'; savedAtRef.current = Date.now() })
                .catch(() => { saveStatusRef.current = 'error' })
            })
        } else {
          saveStatusRef.current = 'saving'
          const stateForSave = {
            ...state,
            chapter: state.chapter ? { ...state.chapter, content: '' } : null,
          }
          saveDraftToBackend(stateForSave as typeof state)
            .then(() => { saveStatusRef.current = 'saved'; savedAtRef.current = Date.now() })
            .catch(() => { saveStatusRef.current = 'error' })
        }

        prevSnapshotRef.current = currentSnap
      }, AUTO_SAVE_DEBOUNCE_MS)
    })

    return () => {
      unsub()
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [])

  return { saveStatusRef, savedAtRef }
}
