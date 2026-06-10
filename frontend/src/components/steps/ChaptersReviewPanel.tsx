/* ──────────────────────────────────────────────
   已生成章节回顾面板 — Chapters Review Console
   毛玻璃 + 水平滑动卡片流 + 可展开查看全文

   响应式策略：
   - PC 端 (md+)：右侧可折叠侧边栏（水平滑动，不虚拟化）
   - 移动端 (<md)：底部 FAB 浮动按钮 + 全屏 Modal（垂直虚拟滚动）

   百万字优化：
   - 移动端 Modal 内使用 @tanstack/react-virtual 虚拟滚动
   - ChapterCard 按需加载正文（不预加载）
   ────────────────────────────────────────────── */

import { useCallback, useRef, useState } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'
import { useGenerationStore, restoreChapterBackup } from '../../stores/generationStore'
import { deleteChapterApi, fetchChapterContent } from '../../services/api'
import type { Chapter } from '../../types'

interface ChaptersReviewPanelProps {
  mobileInline?: boolean
}

const CARD_HEIGHT = 100 // 预估单卡片高度（px）

export default function ChaptersReviewPanel({ mobileInline = false }: ChaptersReviewPanelProps) {
  const chapters = useGenerationStore((s) => s.chapters)
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  /* ── 移动端内联模式：虚拟化垂直列表 ── */
  if (mobileInline) {
    return (
      <>
        <div className="flex items-center gap-2 mb-4">
          <span className="text-lg">📚</span>
          <div>
            <h3 className="font-semibold text-sm text-gray-800 dark:text-white">已生成章节</h3>
            <p className="text-[10px] text-gray-400 dark:text-[#98989D]/70">共 {chapters.length} 章</p>
          </div>
        </div>
        {chapters.length === 0 ? (
          <div className="text-center py-10 text-gray-400 dark:text-[#98989D]/70 text-xs">
            <p className="text-2xl mb-2">📭</p>
            <p>暂无已保存章节</p>
            <p className="mt-1">生成并保存后，可在此随时回顾</p>
          </div>
        ) : (
          <VirtualChapterList chapters={chapters} />
        )}
      </>
    )
  }

  return (
    <>
      {/* ═══ 移动端：FAB 浮动按钮 ═══ */}
      <button
        onClick={() => setMobileOpen(true)}
        className="
          md:hidden fixed bottom-6 right-6 z-40
          w-14 h-14 rounded-full
          bg-emerald-600 text-white shadow-lg
          flex items-center justify-center
          text-lg
          hover:bg-emerald-700 active:scale-95
          transition-all
        "
        title="章节回顾"
      >
        📚
        {chapters.length > 0 && (
          <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 text-white text-[10px] font-bold rounded-full flex items-center justify-center">
            {chapters.length}
          </span>
        )}
      </button>

      {/* ═══ 移动端：全屏 Modal（虚拟化） ═══ */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-50 flex flex-col">
          {/* 遮罩 */}
          <div
            className="absolute inset-0 bg-black/40 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          {/* 内容面板 */}
          <div className="relative mt-auto bg-white dark:bg-[#2C2C2E] rounded-t-2xl max-h-[85vh] flex flex-col shadow-2xl">
            {/* 拖拽条 */}
            <div className="flex justify-center py-3">
              <div className="w-10 h-1 rounded-full bg-gray-300 dark:bg-white/[0.15]" />
            </div>

            {/* 标题栏 */}
            <div className="flex items-center justify-between px-5 pb-3 border-b border-gray-100 dark:border-white/[0.06]">
              <div className="flex items-center gap-2">
                <span className="text-lg">📚</span>
                <div>
                  <h3 className="font-semibold text-sm text-gray-800 dark:text-white">已生成章节</h3>
                  <p className="text-[10px] text-gray-500 dark:text-[#98989D]">共 {chapters.length} 章</p>
                </div>
              </div>
              <button
                onClick={() => setMobileOpen(false)}
                className="w-8 h-8 rounded-full bg-gray-100 dark:bg-white/[0.06] flex items-center justify-center text-gray-500 dark:text-[#98989D] hover:bg-gray-200 dark:bg-white/[0.08]"
              >
                ✕
              </button>
            </div>

            {/* 可滚动内容区（虚拟化） */}
            <div className="flex-1 overflow-hidden p-5">
              {chapters.length === 0 ? (
                <div className="text-center py-16 text-gray-400 dark:text-[#98989D]/70 text-xs">
                  <p className="text-3xl mb-3">📭</p>
                  <p>暂无已保存章节</p>
                  <p className="mt-1">生成并保存后，可在此随时回顾</p>
                </div>
              ) : (
                <VirtualChapterList chapters={chapters} />
              )}
            </div>
          </div>
        </div>
      )}

      {/* ═══ PC 端：原有可折叠侧边栏（水平滑动） ═══ */}
      <div
        className={`
          hidden md:block
          relative transition-all duration-300 ease-in-out
          ${collapsed ? 'w-14' : 'w-80'}
        `}
      >
        {/* 折叠/展开触发器 */}
        <button
          onClick={() => setCollapsed((v) => !v)}
          className="
            absolute -left-3 top-6 z-10
            w-6 h-6 rounded-full
            bg-white dark:bg-[#2C2C2E]/80 backdrop-blur border border-gray-200
            flex items-center justify-center
            text-xs text-gray-500 dark:text-[#98989D] hover:text-gray-800
            shadow-sm hover:shadow-md
            transition-all
          "
          title={collapsed ? '展开章节回顾' : '折叠章节回顾'}
        >
          {collapsed ? '▶' : '◀'}
        </button>

        {/* 面板主体 */}
        <div
          className={`
            h-full overflow-y-auto rounded-2xl
            bg-white dark:bg-[#2C2C2E]/40 backdrop-blur-xl
            border border-white/50 shadow-lg
            transition-all duration-300
            ${collapsed ? 'opacity-0 pointer-events-none p-0' : 'opacity-100 p-4'}
          `}
        >
          {!collapsed && (
            <>
              {/* 标题 */}
              <div className="flex items-center gap-2 mb-4">
                <span className="text-lg">📚</span>
                <div>
                  <h3 className="font-semibold text-sm text-gray-800 dark:text-white">已生成章节</h3>
                  <p className="text-[10px] text-gray-400 dark:text-[#98989D]/70 leading-tight">共 {chapters.length} 章</p>
                </div>
              </div>

              {chapters.length === 0 ? (
                <div className="text-center py-10 text-gray-400 dark:text-[#98989D]/70 text-xs">
                  <p className="text-2xl mb-2">📭</p>
                  <p>暂无已保存章节</p>
                  <p className="mt-1">生成并保存后，</p>
                  <p>可在此随时回顾</p>
                </div>
              ) : (
                /* ── 章节卡片流（水平滑动） ── */
                <div className="flex gap-3 overflow-x-auto pb-2 snap-x snap-mandatory scrollbar-thin scrollbar-thumb-gray-300 scrollbar-track-transparent">
                  {chapters.map((ch) => (
                    <ChapterCard key={`${ch.chapter_number}-${ch.id ?? ch.title}`} chapter={ch} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </>
  )
}

/* ── 虚拟化垂直列表（移动端 300+ 章节流畅滚动） ── */

function VirtualChapterList({ chapters }: { chapters: Chapter[] }) {
  const parentRef = useRef<HTMLDivElement>(null)

  const virtualizer = useVirtualizer({
    count: chapters.length,
    getScrollElement: () => parentRef.current,
    estimateSize: () => CARD_HEIGHT,
    overscan: 5,
  })

  const items = virtualizer.getVirtualItems()

  return (
    <div ref={parentRef} className="h-full overflow-auto">
      <div
        style={{
          height: `${virtualizer.getTotalSize()}px`,
          width: '100%',
          position: 'relative',
        }}
      >
        <div
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            width: '100%',
            transform: `translateY(${items[0]?.start ?? 0}px)`,
          }}
        >
          {items.map((virtualRow) => {
            const ch = chapters[virtualRow.index]
            return (
              <div
                key={`${ch.chapter_number}-${ch.id ?? ch.title}`}
                data-index={virtualRow.index}
                ref={virtualizer.measureElement}
                className="pb-3"
              >
                <ChapterCard chapter={ch} />
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

/* ── 章节卡片（可展开查看正文，按需加载） ──────── */

function ChapterCard({ chapter }: { chapter: Chapter }) {
  const [expanded, setExpanded] = useState(false)
  const [loadedContent, setLoadedContent] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const handleToggle = useCallback(async () => {
    if (expanded) {
      setExpanded(false)
      return
    }
    setExpanded(true)
    // 如果已有 content 或已加载过，直接显示
    if (chapter.content || loadedContent !== null) return
    // 优先从 localStorage 备份恢复（防止异步保存未完成时丢失）
    const backup = restoreChapterBackup(chapter.chapter_number)
    if (backup && backup.content) {
      setLoadedContent(backup.content)
      return
    }
    // 备份不存在，从后端按需加载正文
    setLoading(true)
    try {
      const data = await fetchChapterContent(chapter.chapter_number)
      if (data) {
        setLoadedContent((data as Record<string, unknown>).content as string || '')
      }
    } catch {
      setLoadedContent('')
    } finally {
      setLoading(false)
    }
  }, [expanded, chapter.content, chapter.chapter_number, loadedContent])

  const handleDelete = useCallback(async () => {
    setDeleting(true)
    try {
      await deleteChapterApi(chapter.chapter_number)
      useGenerationStore.getState().removeChapter(chapter.chapter_number)
      useGenerationStore.getState().removeTimelineEntry(chapter.chapter_number)
      useGenerationStore.getState().removeForeshadowingByChapter(chapter.chapter_number)
    } catch (err) {
      console.error('删除章节失败:', err)
      alert('删除失败，请重试')
    } finally {
      setDeleting(false)
      setConfirmDelete(false)
    }
  }, [chapter.chapter_number])

  const displayContent = chapter.content || loadedContent || ''

  return (
    <div className="bg-white dark:bg-[#2C2C2E]/60 backdrop-blur-sm rounded-xl shadow-sm border border-white/70 hover:shadow-md transition-all w-full md:shrink-0 md:w-64 md:snap-start">
      {/* 点击展开/折叠 */}
      <div
        role="button"
        tabIndex={0}
        className="w-full text-left p-3 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 rounded-t-xl"
        onClick={handleToggle}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); handleToggle() } }}
      >
        {/* 章序号 + 标题 + 删除按钮 */}
        <div className="flex items-start justify-between gap-2">
          <span className="text-[10px] font-bold text-indigo-500 bg-indigo-50 dark:bg-[#0A84FF]/[0.08] px-2 py-0.5 rounded-full shrink-0 mt-0.5">
            第 {chapter.chapter_number} 章
          </span>
          <div className="flex items-center gap-1 shrink-0">
            <span className="text-[9px] text-gray-300 dark:text-white/30">
              {chapter.word_count || 0} 字
            </span>
            {!confirmDelete ? (
              <button
                onClick={(e) => {
                  e.stopPropagation()
                  setConfirmDelete(true)
                }}
                className="w-5 h-5 flex items-center justify-center rounded-full text-gray-300 dark:text-white/20 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-500/10 transition-colors"
                title="删除此章"
              >
                ✕
              </button>
            ) : (
              <div className="flex items-center gap-0.5" onClick={(e) => e.stopPropagation()}>
                <button
                  onClick={handleDelete}
                  disabled={deleting}
                  className="text-[9px] px-1.5 py-0.5 rounded bg-red-500 text-white hover:bg-red-600 disabled:opacity-50 transition-colors"
                >
                  {deleting ? '...' : '确认'}
                </button>
                <button
                  onClick={() => setConfirmDelete(false)}
                  className="text-[9px] px-1.5 py-0.5 rounded bg-gray-200 dark:bg-white/10 text-gray-500 dark:text-[#98989D] hover:bg-gray-300 dark:hover:bg-white/20 transition-colors"
                >
                  取消
                </button>
              </div>
            )}
          </div>
        </div>
        <p className="text-xs font-semibold text-gray-700 dark:text-white/80 mt-1 leading-relaxed line-clamp-1">
          {chapter.title || `第 ${chapter.chapter_number} 章`}
        </p>
        <p className="text-[10px] text-gray-400 dark:text-[#98989D]/70 mt-1">
          {expanded ? '▲ 收起' : '▼ 点击查看全文'}
        </p>
      </div>

      {/* 展开后的正文 */}
      {expanded && (
        <div className="px-3 pb-3">
          <div className="bg-white dark:bg-[#2C2C2E]/80 rounded-lg p-3 border border-gray-100 dark:border-white/[0.06] max-h-80 overflow-y-auto">
            {loading ? (
              <p className="text-xs text-gray-400 dark:text-[#98989D]/70 italic">加载中...</p>
            ) : (
              <p className="text-xs text-gray-700 dark:text-white/80 leading-relaxed whitespace-pre-wrap">
                {displayContent || <span className="text-gray-300 dark:text-white/30 italic">暂无正文</span>}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
