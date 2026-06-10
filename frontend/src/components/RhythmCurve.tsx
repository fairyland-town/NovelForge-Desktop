/* ──────────────────────────────────────────────
   节奏曲线组件 — 全书张力可视化

   基于 TimelineEntry.tension_level 绘制折线图
   X轴：章节号  Y轴：张力等级（1-5）
   ────────────────────────────────────────────── */

import { useMemo, useState } from 'react'
import type { TimelineEntry } from '../types'

interface RhythmCurveProps {
  timeline: TimelineEntry[]
}

const TENSION_LABELS: Record<number, string> = {
  1: '日常',
  2: '铺垫',
  3: '推进',
  4: '冲突',
  5: '高潮',
}

const TENSION_COLORS: Record<number, string> = {
  1: '#34C759',
  2: '#007AFF',
  3: '#FF9500',
  4: '#FF6B35',
  5: '#FF2D55',
}

export default function RhythmCurve({ timeline }: RhythmCurveProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null)

  const data = useMemo(() => {
    if (!timeline || timeline.length === 0) return []
    return timeline
      .filter((t) => t.tension_level >= 1 && t.tension_level <= 5)
      .sort((a, b) => a.chapter_number - b.chapter_number)
      .map((t) => ({
        chapter: t.chapter_number,
        tension: t.tension_level,
        summary: t.summary?.slice(0, 60) || '',
      }))
  }, [timeline])

  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center h-32 text-sm text-[#86868B] dark:text-[#98989D]">
        <p>暂无节奏数据，生成章节后自动显示</p>
      </div>
    )
  }

  const width = 600
  const height = 200
  const padding = { top: 20, right: 20, bottom: 30, left: 40 }
  const chartW = width - padding.left - padding.right
  const chartH = height - padding.top - padding.bottom

  const minCh = data[0].chapter
  const maxCh = data[data.length - 1].chapter
  const chRange = Math.max(maxCh - minCh, 1)

  const xScale = (ch: number) => padding.left + ((ch - minCh) / chRange) * chartW
  const yScale = (t: number) => padding.top + chartH - ((t - 1) / 4) * chartH

  const pathD = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(d.chapter)} ${yScale(d.tension)}`)
    .join(' ')

  const areaD = `${pathD} L ${xScale(data[data.length - 1].chapter)} ${yScale(1)} L ${xScale(data[0].chapter)} ${yScale(1)} Z`

  return (
    <div className="relative">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto"
        onMouseLeave={() => setHoveredIndex(null)}
      >
        {/* 网格线 */}
        {[1, 2, 3, 4, 5].map((t) => (
          <g key={t}>
            <line
              x1={padding.left}
              y1={yScale(t)}
              x2={width - padding.right}
              y2={yScale(t)}
              stroke="currentColor"
              className="text-black/[0.06] dark:text-white/[0.06]"
              strokeDasharray={t === 3 ? '4,4' : '2,4'}
            />
            <text
              x={padding.left - 8}
              y={yScale(t) + 4}
              textAnchor="end"
              className="text-[10px] fill-[#86868B] dark:fill-[#98989D]"
            >
              {t}
            </text>
          </g>
        ))}

        {/* 渐变填充 */}
        <defs>
          <linearGradient id="tensionGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FF9500" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#FF9500" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        <path d={areaD} fill="url(#tensionGradient)" />

        {/* 折线 */}
        <path d={pathD} fill="none" stroke="#FF9500" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />

        {/* 数据点 */}
        {data.map((d, i) => (
          <circle
            key={d.chapter}
            cx={xScale(d.chapter)}
            cy={yScale(d.tension)}
            r={hoveredIndex === i ? 5 : 3}
            fill={TENSION_COLORS[d.tension]}
            stroke="white"
            strokeWidth="1.5"
            className="transition-all cursor-pointer"
            onMouseEnter={() => setHoveredIndex(i)}
          />
        ))}

        {/* X轴标签 */}
        {data.filter((_, i) => {
          if (data.length <= 10) return true
          const step = Math.ceil(data.length / 10)
          return i % step === 0 || i === data.length - 1
        }).map((d) => (
          <text
            key={d.chapter}
            x={xScale(d.chapter)}
            y={height - 5}
            textAnchor="middle"
            className="text-[10px] fill-[#86868B] dark:fill-[#98989D]"
          >
            {d.chapter}
          </text>
        ))}
      </svg>

      {/* Hover 提示 */}
      {hoveredIndex !== null && data[hoveredIndex] && (
        <div className="absolute top-0 left-1/2 -translate-x-1/2 bg-white dark:bg-[#2C2C2E] border border-black/[0.12] dark:border-white/[0.06] rounded-lg px-3 py-2 shadow-lg text-xs z-10 pointer-events-none">
          <p className="font-medium text-[#1D1D1F] dark:text-white">
            第{data[hoveredIndex].chapter}章 · 张力{data[hoveredIndex].tension}（{TENSION_LABELS[data[hoveredIndex].tension]}）
          </p>
          {data[hoveredIndex].summary && (
            <p className="text-[#86868B] dark:text-[#98989D] mt-0.5 max-w-[200px] truncate">
              {data[hoveredIndex].summary}
            </p>
          )}
        </div>
      )}

      {/* 图例 */}
      <div className="flex items-center justify-center gap-3 mt-2">
        {Object.entries(TENSION_LABELS).map(([level, label]) => (
          <div key={level} className="flex items-center gap-1">
            <span
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: TENSION_COLORS[Number(level)] }}
            />
            <span className="text-[10px] text-[#86868B] dark:text-[#98989D]">{label}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
