/* ──────────────────────────────────────────────
   NovelTitleBanner — 浮层式书名横幅
   展示当前 AI 智能生成/用户修改的书名
   ────────────────────────────────────────────── */

import { useState } from 'react'
import { useGenerationStore } from '../stores/generationStore'
import { generateNovelTitle } from '../services/api'

export default function NovelTitleBanner() {
  const novel_title = useGenerationStore((s) => s.novel_title)
  const world = useGenerationStore((s) => s.world)
  const style = useGenerationStore((s) => s.style)
  const characters = useGenerationStore((s) => s.characters)
  const plot = useGenerationStore((s) => s.plot)
  const setNovelTitle = useGenerationStore((s) => s.setNovelTitle)
  const updateWorld = useGenerationStore((s) => s.updateWorld)

  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const [regenerating, setRegenerating] = useState(false)

  if (!novel_title) return null

  const handleEdit = () => {
    setDraft(novel_title)
    setEditing(true)
  }

  const handleConfirm = () => {
    const trimmed = draft.trim()
    if (trimmed) {
      setNovelTitle(trimmed)
      // 同步回 world.novel_title，防止 WorldStep 回显不一致
      if (world) {
        updateWorld('novel_title', trimmed)
      }
    }
    setEditing(false)
  }

  const handleCancel = () => {
    setEditing(false)
  }

  const handleRegenerate = async () => {
    if (!world || characters.length === 0) return
    setRegenerating(true)
    try {
      const res = await generateNovelTitle(
        world,
        style,
        characters,
        plot,
      )
      const newTitle = res.title.trim()
      if (newTitle) {
        setNovelTitle(newTitle)
        updateWorld('novel_title', newTitle)
      }
    } catch {
      // 静默失败，保留原标题
    } finally {
      setRegenerating(false)
    }
  }

  return (
    <div className="mb-5 bg-gradient-to-r from-yellow-50 to-orange-50 dark:from-[#FF9500]/[0.08] dark:to-[#FF2D55]/[0.06] border border-yellow-200 dark:border-[#FF9500]/20 rounded-xl p-3 flex items-center gap-3">
      <span className="text-2xl shrink-0">📖</span>
      {editing ? (
        <div className="flex-1 flex items-center gap-2">
          <input
            className="flex-1 border border-yellow-300 rounded-lg px-3 py-1.5 text-sm font-bold text-gray-800 dark:text-white focus:ring-2 focus:ring-yellow-400 focus:outline-none bg-white dark:bg-[#2C2C2E]"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleConfirm()
              if (e.key === 'Escape') handleCancel()
            }}
            autoFocus
          />
          <button
            onClick={handleConfirm}
            className="bg-yellow-500 text-white px-3 py-1.5 rounded-lg text-xs font-medium hover:bg-yellow-600 transition-colors"
          >
            ✓ 确定
          </button>
          <button
            onClick={handleCancel}
            className="text-gray-400 dark:text-[#98989D]/70 hover:text-gray-600 dark:text-white/70 text-xs px-2 transition-colors"
          >
            取消
          </button>
        </div>
      ) : (
        <>
          <span className="text-lg text-yellow-700 font-bold shrink-0">书名：</span>
          <span className="text-xl font-bold text-gray-800 dark:text-white flex-1 break-all">
            {novel_title}
          </span>
          <button
            onClick={handleRegenerate}
            disabled={regenerating || !world || characters.length === 0}
            className="text-xs text-indigo-600 hover:text-indigo-800 border border-indigo-300 hover:border-indigo-400 rounded-lg px-2.5 py-1 transition-colors shrink-0 disabled:opacity-40 disabled:cursor-not-allowed"
            title="AI 重新生成书名"
          >
            {regenerating ? <span className="inline-block animate-spin">⏳</span> : '🔄 重新生成'}
          </button>
          <button
            onClick={handleEdit}
            className="text-xs text-yellow-600 hover:text-yellow-800 border border-yellow-300 hover:border-yellow-400 rounded-lg px-2.5 py-1 transition-colors shrink-0"
          >
            ✏️ 修改
          </button>
        </>
      )}
    </div>
  )
}
