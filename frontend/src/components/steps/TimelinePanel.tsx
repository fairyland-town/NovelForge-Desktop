/* ──────────────────────────────────────────────
   时间线记忆面板 — Timeline & Memory Console
   毛玻璃 + 水平滑动卡片流 + 可展开编辑

   响应式策略：
   - PC 端 (md+)：右侧可折叠侧边栏（水平滑动）
   - 移动端 (<md)：底部 FAB 浮动按钮 + 全屏 Modal（垂直虚拟滚动）

   百万字优化：
   - 移动端使用 @tanstack/react-virtual 虚拟滚动
   ────────────────────────────────────────────── */

import { useEffect, useRef, useState } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'
import { useGenerationStore } from '../../stores/generationStore'
import type { TimelineEntry } from '../../types'

interface TimelinePanelProps {
  locked?: boolean
  mobileInline?: boolean
}

const CARD_HEIGHT = 120 // 预估单卡片高度（px）

export default function TimelinePanel({ locked = false, mobileInline = false }: TimelinePanelProps) {
  const { timeline, deduplicateTimeline } = useGenerationStore()

  /* ── 挂载时立即清洗已有的重复章节 ── */
  useEffect(() => {
    deduplicateTimeline()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  /* ── 移动端内联模式：虚拟化垂直列表 ── */
  if (mobileInline) {
    return (
      <>
        <div className="flex items-center gap-2 mb-4">
          <span className="text-lg">🧠</span>
          <div>
            <h3 className="font-semibold text-sm text-gray-800 dark:text-white">剧情时间线</h3>
            <p className="text-[10px] text-gray-500 dark:text-[#98989D]">全局记忆库 · {timeline.length} 条记录</p>
          </div>
        </div>
        {timeline.length === 0 ? (
          <div className="text-center py-10 text-gray-400 dark:text-[#98989D]/70 text-xs">
            <p className="text-2xl mb-2">📭</p>
            <p>暂无记忆</p>
            <p className="mt-1">生成章节并保存后，AI 会为你自动提取记忆</p>
          </div>
        ) : (
          <VirtualTimelineList timeline={timeline} locked={locked} />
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
          bg-indigo-600 text-white shadow-lg
          flex items-center justify-center
          text-lg
          hover:bg-indigo-700 active:scale-95
          transition-all
        "
        title="打开时间线"
      >
        🧠
        {timeline.length > 0 && (
          <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 text-white text-[10px] font-bold rounded-full flex items-center justify-center">
            {timeline.length}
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
                <span className="text-lg">🧠</span>
                <div>
                  <h3 className="font-semibold text-sm text-gray-800 dark:text-white">剧情时间线</h3>
                  <p className="text-[10px] text-gray-500 dark:text-[#98989D]">全局记忆库 · {timeline.length} 条记录</p>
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
              {timeline.length === 0 ? (
                <div className="text-center py-16 text-gray-400 dark:text-[#98989D]/70 text-xs">
                  <p className="text-3xl mb-3">📭</p>
                  <p>暂无记忆</p>
                  <p className="mt-1">生成章节并保存后，AI 会为你自动提取记忆</p>
                </div>
              ) : (
                <VirtualTimelineList timeline={timeline} locked={locked} />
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
          title={collapsed ? '展开时间线' : '折叠时间线'}
        >
          {collapsed ? '▶' : '◀'}
        </button>

        {/* 面板主体 */}
        <div
          className={`
            h-full rounded-2xl
            bg-white dark:bg-[#2C2C2E]/40 backdrop-blur-xl
            border border-white/50 shadow-lg
            transition-all duration-300
            ${collapsed ? 'opacity-0 pointer-events-none p-0 overflow-hidden' : 'opacity-100 p-4'}
          `}
        >
          {!collapsed && (
            <>
              {/* 标题 */}
              <div className="flex items-center gap-2 mb-4">
                <span className="text-lg">🧠</span>
                <div>
                  <h3 className="font-semibold text-sm text-gray-800 dark:text-white">剧情时间线</h3>
                  <p className="text-[10px] text-gray-500 dark:text-[#98989D] leading-tight">全局记忆库 · {timeline.length} 条记录</p>
                </div>
              </div>

              {timeline.length === 0 ? (
                <div className="text-center py-10 text-gray-400 dark:text-[#98989D]/70 text-xs">
                  <p className="text-2xl mb-2">📭</p>
                  <p>暂无记忆</p>
                  <p className="mt-1">生成章节并保存后，</p>
                  <p>AI 会为你自动提取记忆</p>
                </div>
              ) : (
                /* ── 水平滑动时间轴 ── */
                <div className="flex gap-3 overflow-x-auto pb-2 snap-x snap-mandatory scrollbar-thin">
                  {timeline.map((entry, idx) => (
                    <TimelineCard
                      key={`${entry.chapter_number}-${idx}`}
                      entry={entry}
                      index={idx}
                      locked={locked}
                    />
                  ))}
                </div>
              )}

              {/* 底部说明 */}
              {timeline.length > 0 && (
                <p className="mt-4 text-[10px] text-gray-500 dark:text-[#98989D] text-center leading-relaxed">
                  左右滑动浏览 · 点击卡片可展开查看完整记忆
                </p>
              )}
            </>
          )}
        </div>
      </div>
    </>
  )
}

/* ── 虚拟化垂直列表（移动端 300+ 条时间线流畅滚动） ── */

function VirtualTimelineList({ timeline, locked }: { timeline: TimelineEntry[]; locked?: boolean }) {
  const parentRef = useRef<HTMLDivElement>(null)

  const virtualizer = useVirtualizer({
    count: timeline.length,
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
            const entry = timeline[virtualRow.index]
            return (
              <div
                key={`${entry.chapter_number}-${virtualRow.index}`}
                data-index={virtualRow.index}
                ref={virtualizer.measureElement}
                className="pb-3"
              >
                <TimelineCard
                  entry={entry}
                  index={virtualRow.index}
                  locked={locked}
                />
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

/* ── 水平滑动记忆卡片（只露一部分 + 可展开编辑） ──────── */

function TimelineCard({ entry, index, locked }: { entry: TimelineEntry; index: number; locked?: boolean }) {
  const { updateTimelineEntry } = useGenerationStore()
  const [expanded, setExpanded] = useState(false)
  const [editing, setEditing] = useState(false)
  const [summary, setSummary] = useState(entry.summary)
  const [stateChanges, setStateChanges] = useState(entry.state_changes)

  // 同步外部 entry 变更
  const [synced, setSynced] = useState(false)
  if (!synced && (entry.summary !== summary || entry.state_changes !== stateChanges)) {
    setSummary(entry.summary)
    setStateChanges(entry.state_changes)
    setSynced(true)
  }

  const handleSave = () => {
    updateTimelineEntry(index, { summary, state_changes: stateChanges })
    setEditing(false)
  }

  const handleCardClick = () => {
    if (locked) return
    if (expanded) {
      setExpanded(false)
      setEditing(false)
    } else {
      setExpanded(true)
    }
  }

  // 预览文本（只露一部分）
  const summaryPreview = summary.length > 25 ? summary.slice(0, 25) + '…' : summary
  const statePreview = stateChanges && stateChanges.length > 18 ? stateChanges.slice(0, 18) + '…' : stateChanges

  return (
    <div className="snap-start shrink-0 w-full md:w-auto">
      {/* 卡片 */}
      <div
        className={`
          bg-white dark:bg-[#2C2C2E]/60 backdrop-blur-sm
          rounded-xl shadow-sm
          border border-white/70
          transition-all duration-200
          ${locked ? 'cursor-default opacity-80' : 'cursor-pointer hover:shadow-md hover:bg-white dark:bg-[#2C2C2E]/80'}
          ${expanded ? 'w-full md:w-64' : 'w-full md:w-44'}
        `}
        onClick={handleCardClick}
      >
        {/* ── 卡片头部（预览区域，始终可见） ── */}
        <div className="p-3">
          {/* 章节号 + 序号 */}
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-bold text-indigo-500 bg-indigo-50 dark:bg-[#0A84FF]/[0.08] px-2 py-0.5 rounded-full">
              第 {entry.chapter_number} 章
            </span>
            <span className="text-[9px] text-gray-500 dark:text-[#98989D]">
              #{index + 1}
            </span>
          </div>

          {/* 剧情摘要（只露一部分） */}
          <div className="mb-1">
            <span className="text-[10px] font-medium text-gray-500 dark:text-[#98989D] block mb-0.5">📝 摘要</span>
            <p className="text-xs text-gray-700 dark:text-white/80 leading-relaxed line-clamp-2">
              {summaryPreview || <span className="text-gray-400 dark:text-[#98989D]/70 italic">暂无</span>}
            </p>
          </div>

          {/* 状态变更（只露一部分） */}
          {stateChanges && (
            <div>
              <span className="text-[10px] font-medium text-amber-500 block mb-0.5">⚡ 状态</span>
              <p className="text-xs text-amber-600/80 leading-relaxed truncate">
                {statePreview}
              </p>
            </div>
          )}

          {/* 展开/折叠指示 */}
          <p className="text-[9px] text-gray-500 dark:text-[#98989D] mt-1.5">
            {expanded ? '▲ 收起' : '▼ 点击展开全文'}
          </p>
        </div>

        {/* ── 展开后的完整内容 + 编辑功能 ── */}
        {expanded && (
          <div className="px-3 pb-3 border-t border-white/60 pt-2">
            {/* 剧情摘要完整版 */}
            <div className="mb-2">
              <span className="text-[10px] font-medium text-gray-500 dark:text-[#98989D] block mb-0.5">📝 剧情摘要</span>
              {editing ? (
                <textarea
                  className="w-full text-xs border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-lg p-1.5 bg-white dark:bg-[#2C2C2E]/80 focus:ring-2 focus:ring-indigo-300 focus:outline-none resize-none"
                  rows={3}
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  onClick={(e) => e.stopPropagation()}
                  autoFocus
                />
              ) : (
                <p className="text-xs text-gray-700 dark:text-white/80 leading-relaxed whitespace-pre-wrap">
                  {summary || <span className="text-gray-400 dark:text-[#98989D]/70 italic">暂无摘要</span>}
                </p>
              )}
            </div>

            {/* 状态变更完整版 */}
            {stateChanges && (
              <div className="mb-2">
                <span className="text-[10px] font-medium text-amber-500 block mb-0.5">⚡ 状态变更</span>
                {editing ? (
                  <textarea
                    className="w-full text-xs border border-amber-200 dark:border-[#FF9500]/[0.2] rounded-lg p-1.5 bg-white dark:bg-[#2C2C2E]/80 focus:ring-2 focus:ring-amber-300 focus:outline-none resize-none"
                    rows={2}
                    value={stateChanges}
                    onChange={(e) => setStateChanges(e.target.value)}
                    onClick={(e) => e.stopPropagation()}
                  />
                ) : (
                  <p className="text-xs text-amber-600/80 leading-relaxed whitespace-pre-wrap">{stateChanges}</p>
                )}
              </div>
            )}

            {/* 编辑状态的操作按钮 */}
            {editing && (
              <div className="flex gap-2 mt-2" onClick={(e) => e.stopPropagation()}>
                <button
                  className="flex-1 text-xs bg-indigo-500 text-white rounded-lg py-1 hover:bg-indigo-600 transition-colors"
                  onClick={handleSave}
                >
                  ✅ 保存
                </button>
                <button
                  className="flex-1 text-xs bg-gray-200 dark:bg-white/[0.08] text-gray-600 dark:text-white/70 rounded-lg py-1 hover:bg-gray-300 dark:bg-white/[0.15] transition-colors"
                  onClick={() => {
                    setSummary(entry.summary)
                    setStateChanges(entry.state_changes)
                    setEditing(false)
                  }}
                >
                  取消
                </button>
              </div>
            )}

            {/* 编辑按钮（非编辑态） */}
            {!editing && !locked && (
              <div className="flex items-center justify-end gap-2 mt-2" onClick={(e) => e.stopPropagation()}>
                <button
                  className="text-[10px] bg-indigo-100 text-indigo-600 rounded-md px-2.5 py-1 hover:bg-indigo-200 transition-colors font-medium"
                  onClick={() => setEditing(true)}
                >
                  ✏️ 编辑
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
