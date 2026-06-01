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

/** 将后端 JSON 的蛇形 key 转为前端 Store 驼峰 key */
function toCamelCaseKeys(obj: Record<string, unknown>): Record<string, unknown> {
  const result: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(obj)) {
    const camelKey = SNAKE_TO_CAMEL[key] ?? key
    result[camelKey] = value
  }
  return result
}

/* ── 增量 diff 工具 ─────────────────────────── */

/** 需要从前端 camelCase 转回后端 snake_case 的字段 */
const CAMEL_TO_SNAKE: Record<string, string> = Object.fromEntries(
  Object.entries(SNAKE_TO_CAMEL).map(([snake, camel]) => [camel, snake]),
)

/** 将前端 camelCase key 转回后端 snake_case */
function toSnakeCaseKeys(obj: Record<string, unknown>): Record<string, unknown> {
  const result: Record<string, unknown> = {}
  for (const [key, value] of Object.entries(obj)) {
    const snakeKey = CAMEL_TO_SNAKE[key] ?? key
    result[snakeKey] = value
  }
  return result
}

/** 比较两个快照，返回变化的字段（snake_case key） */
function diffSnapshots(
  prev: Record<string, unknown>,
  next: Record<string, unknown>,
): Record<string, unknown> {
  const changed: Record<string, unknown> = {}
  // 检查 next 中与 prev 不同的字段
  for (const [key, nextVal] of Object.entries(next)) {
    const prevVal = prev[key]
    if (JSON.stringify(prevVal) !== JSON.stringify(nextVal)) {
      changed[key] = nextVal
    }
  }
  return changed
}

/** 将 Store state 转为可序列化的快照（剥离运行时字段 + 章节 content） */
function snapshotFromState(state: Record<string, unknown>): Record<string, unknown> {
  const snap: Record<string, unknown> = {}
  // 只保留需要持久化的字段
  const persistKeys = [
    'step', 'style', 'world', 'world_description', 'characters', 'plot',
    'plot_idea', 'chapter', 'chapters', 'timeline', 'novel_title',
    'maxUnlockedStep', 'chapterOutline', 'generationConfig',
    'male_lead_name', 'female_lead_name', 'temp_injection',
    'world_style_hint', 'character_extra_hint', 'plot_hint',
    'chapter_prev_summary', 'sourceInspirationId',
    'volumeSummaries', 'novelSummary',
    'arcs', 'arcSummaries', 'currentArcIndex',
  ]
  for (const key of persistKeys) {
    if (key in state) {
      let val = state[key]
      // 章节正文已通过 saveChapterContent 单独保存，剥离 content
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

  /* ── 1. 页面首次加载：从后端草稿箱恢复进度 ── */
  useEffect(() => {
    const doLoad = async () => {
      try {
        const res = await loadDraftFromBackend()
        if (res.draft) {
          // 将后端 snake_case 转为前端 camelCase
          const draft = toCamelCaseKeys(res.draft as Record<string, unknown>)

          // 过滤掉运行时字段（isGenerating 不应从草稿恢复）
          delete draft.isGenerating

          // 合并到 Store，触发 persist 中间件同步到 localStorage
          useGenerationStore.setState(draft)

          // 初始化 prevSnapshot（标记已加载状态，后续走增量）
          prevSnapshotRef.current = snapshotFromState(draft)
          isFirstSaveRef.current = false
        } else {
          // 后端无数据（新通行证），清除 localStorage 残留的旧通行证数据
          useGenerationStore.getState().reset()
        }
      } catch {
        // 后端草稿读取失败不做干扰，前端继续使用 localStorage 存档
      }
    }
    doLoad()
  }, [])

  /* ── 2. 订阅 Store 变化，防抖写入后端草稿箱（增量） ── */
  useEffect(() => {
    const unsub = useGenerationStore.subscribe((state) => {
      // 仅当有实际小说数据时才存
      if (!state.world) return

      if (timerRef.current) clearTimeout(timerRef.current)
      timerRef.current = setTimeout(() => {
        const currentSnap = snapshotFromState(state as unknown as Record<string, unknown>)

        if (isFirstSaveRef.current || !prevSnapshotRef.current) {
          // 首次保存 → 全量 POST
          isFirstSaveRef.current = false
          const stateForSave = {
            ...state,
            chapter: state.chapter ? { ...state.chapter, content: '' } : null,
          }
          saveDraftToBackend(stateForSave as typeof state).catch(() => {})
          prevSnapshotRef.current = currentSnap
          return
        }

        // 增量：计算变化字段
        const changed = diffSnapshots(prevSnapshotRef.current, currentSnap)
        const changedKeys = Object.keys(changed)

        if (changedKeys.length === 0) return // 无变化

        // 转为 snake_case 后发送
        const changedSnake = toSnakeCaseKeys(changed)

        if (changedKeys.length <= 3) {
          // 少量字段变化 → PATCH 增量
          saveDraftIncremental(changedSnake).catch(() => {
            // 增量失败降级为全量
            const stateForSave = {
              ...state,
              chapter: state.chapter ? { ...state.chapter, content: '' } : null,
            }
            saveDraftToBackend(stateForSave as typeof state).catch(() => {})
          })
        } else {
          // 大量变化 → 全量 POST
          const stateForSave = {
            ...state,
            chapter: state.chapter ? { ...state.chapter, content: '' } : null,
          }
          saveDraftToBackend(stateForSave as typeof state).catch(() => {})
        }

        prevSnapshotRef.current = currentSnap
      }, AUTO_SAVE_DEBOUNCE_MS)
    })

    return () => {
      unsub()
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [])
}
