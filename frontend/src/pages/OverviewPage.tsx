import { useNavigate } from 'react-router-dom'
import { useGenerationStore } from '../stores/generationStore'
import { PenTool, BookOpen, Users, ScrollText, FileText, ArrowRight } from 'lucide-react'
import RhythmCurve from '../components/RhythmCurve'

const cardCls = 'bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.2)]'

const STEPS = [
  { label: '风格设定', icon: PenTool, color: 'bg-[#AF52DE]' },
  { label: '世界设定', icon: BookOpen, color: 'bg-[#007AFF] dark:bg-[#0A84FF]' },
  { label: '角色生成', icon: Users, color: 'bg-[#34C759]' },
  { label: '剧情生成', icon: ScrollText, color: 'bg-[#FF9500]' },
  { label: '章节生成', icon: FileText, color: 'bg-[#FF2D55]' },
]

export default function OverviewPage() {
  const navigate = useNavigate()
  const step = useGenerationStore((s) => s.step)
  const maxUnlockedStep = useGenerationStore((s) => s.maxUnlockedStep)
  const novelTitle = useGenerationStore((s) => s.novel_title)
  const style = useGenerationStore((s) => s.style)
  const world = useGenerationStore((s) => s.world)
  const characters = useGenerationStore((s) => s.characters)
  const plot = useGenerationStore((s) => s.plot)
  const chapters = useGenerationStore((s) => s.chapters)
  const timeline = useGenerationStore((s) => s.timeline)
  const setStep = useGenerationStore((s) => s.setStep)
  const setNavigatedBack = useGenerationStore((s) => s.setNavigatedBack)

  const completedSteps = STEPS.filter((_, i) => i < step).length
  const totalWords = chapters.reduce((sum, ch) => sum + (ch.word_count ?? 0), 0)

  const handleGoToStep = (targetStep: number) => {
    if (targetStep > maxUnlockedStep) return
    setStep(targetStep); setNavigatedBack(targetStep < maxUnlockedStep); navigate('/workbench')
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#1D1D1F] dark:text-white">概览</h1>
        <p className="text-sm text-[#86868B] dark:text-[#98989D] mt-1">当前创作进度一览</p>
      </div>

      <div className={`${cardCls} p-6`}>
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-xl font-bold text-[#1D1D1F] dark:text-white">{novelTitle || '未命名小说'}</h2>
            {style && <span className="inline-block mt-2 text-xs bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF] px-2.5 py-0.5 rounded-full font-medium">{style.genre}</span>}
            {world && <p className="text-sm text-[#86868B] dark:text-[#98989D] mt-3 max-w-lg leading-relaxed">{world.core_rules?.slice(0, 120)}{world.core_rules && world.core_rules.length > 120 ? '...' : ''}</p>}
          </div>
          <button onClick={() => handleGoToStep(Math.min(step, 4))}
            className="flex items-center gap-1.5 px-4 py-2 bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white text-sm rounded-xl shadow-sm transition-colors"
          >继续创作 <ArrowRight className="w-4 h-4" /></button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { value: `${completedSteps}/${STEPS.length}`, label: '已完成步骤', color: 'text-[#007AFF] dark:text-[#64D2FF]' },
          { value: characters.length, label: '已生成角色', color: 'text-[#34C759]' },
          { value: chapters.length, label: '已生成章节', color: 'text-[#FF9500]' },
          { value: totalWords.toLocaleString(), label: '总字数', color: 'text-[#FF2D55]' },
        ].map(({ value, label, color }) => (
          <div key={label} className={`${cardCls} p-4 text-center`}>
            <p className={`text-2xl font-bold ${color}`}>{value}</p>
            <p className="text-xs text-[#86868B] dark:text-[#98989D] mt-1">{label}</p>
          </div>
        ))}
      </div>

      {timeline.length > 0 && (
        <div className={cardCls}>
          <div className="px-6 pt-5 pb-3">
            <h3 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">节奏曲线</h3>
            <p className="text-[10px] text-[#86868B] dark:text-[#98989D] mt-0.5">全书张力走势 · 1=日常 5=高潮</p>
          </div>
          <div className="px-6 pb-5">
            <RhythmCurve timeline={timeline} />
          </div>
        </div>
      )}

      <div className={cardCls}>
        <div className="px-6 pt-5 pb-3"><h3 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">创作流程</h3></div>
        <div className="px-6 pb-5 space-y-2">
          {STEPS.map(({ label, icon: Icon, color }, i) => {
            const isDone = i < step; const isCurrent = i === step; const isLocked = i > maxUnlockedStep
            return (
              <button key={i} type="button" disabled={isLocked} onClick={() => handleGoToStep(i)}
                className={`w-full flex items-center gap-4 p-3 rounded-xl transition-all text-left
                  ${isCurrent ? 'bg-[#007AFF]/[0.06] dark:bg-[#0A84FF]/[0.1] border border-[#007AFF]/20 dark:border-[#0A84FF]/25' : isLocked ? 'opacity-35 cursor-not-allowed' : 'hover:bg-black/[0.02] dark:hover:bg-white/[0.04]'}
                `}
              >
                <div className={`w-9 h-9 rounded-xl ${color} flex items-center justify-center text-white flex-shrink-0`}>
                  <Icon className="w-4.5 h-4.5" />
                </div>
                <div className="flex-1">
                  <p className={`text-sm font-medium ${isCurrent ? 'text-[#007AFF] dark:text-[#64D2FF]' : 'text-[#1D1D1F] dark:text-white'}`}>{label}</p>
                  <p className="text-xs text-[#86868B] dark:text-[#98989D]">{isDone ? '已完成' : isCurrent ? '进行中' : isLocked ? '未解锁' : '待开始'}</p>
                </div>
                {isDone && <span className="w-5 h-5 flex items-center justify-center rounded-full bg-[#34C759] text-white text-[10px]">✓</span>}
                {isCurrent && <span className="text-xs bg-[#007AFF] dark:bg-[#0A84FF] text-white px-2 py-0.5 rounded-full font-medium">当前</span>}
                {isLocked && <span className="text-xs text-[#1D1D1F]/20 dark:text-white/20">🔒</span>}
              </button>
            )
          })}
        </div>
      </div>

      {plot && (
        <div className={cardCls}>
          <div className="px-6 pt-5 pb-3">
            <h3 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">剧情大纲</h3>
          </div>
          <div className="px-6 pb-5 space-y-4">
            {/* 核心冲突 */}
            {plot.core_conflict && (
              <div className="text-sm text-[#1D1D1F]/80 dark:text-white/70 leading-relaxed whitespace-pre-wrap break-words">
                {plot.core_conflict}
              </div>
            )}

            {/* 主题 */}
            {plot.theme && (
              <div className="flex items-start gap-2 p-3 rounded-xl bg-black/[0.02] dark:bg-white/[0.04]">
                <span className="text-xs bg-[#AF52DE]/10 text-[#AF52DE] px-2 py-0.5 rounded-full font-medium flex-shrink-0">主题</span>
                <p className="text-sm text-[#1D1D1F]/70 dark:text-white/60 flex-1">{plot.theme}</p>
              </div>
            )}

            {/* 叙事视角 */}
            {plot.narrative_perspective && (
              <div className="flex items-start gap-2 p-3 rounded-xl bg-black/[0.02] dark:bg-white/[0.04]">
                <span className="text-xs bg-[#FF9500]/10 text-[#FF9500] px-2 py-0.5 rounded-full font-medium flex-shrink-0">视角</span>
                <p className="text-sm text-[#1D1D1F]/70 dark:text-white/60 flex-1">{plot.narrative_perspective}</p>
              </div>
            )}

            {/* 卷+弧结构 */}
            {plot.volumes && plot.volumes.length > 0 ? (
              <div className="space-y-3">
                {plot.volumes.map((vol) => {
                  const volArcs = plot.arcs?.filter((a) => a.volume_order === vol.order) ?? []
                  return (
                    <div key={vol.id || vol.order} className="p-3 rounded-xl bg-black/[0.02] dark:bg-white/[0.04] space-y-2">
                      <div className="flex items-center gap-2">
                        <span className="text-xs bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF] px-2 py-0.5 rounded-full font-medium">第{vol.order}卷</span>
                        <span className="text-sm font-medium text-[#1D1D1F] dark:text-white">{vol.title}</span>
                      </div>
                      {vol.division_criteria && (
                        <p className="text-xs text-[#1D1D1F]/50 dark:text-white/40">分卷理由：{vol.division_criteria}</p>
                      )}
                      {vol.summary && (
                        <p className="text-sm text-[#1D1D1F]/60 dark:text-white/50 leading-relaxed whitespace-pre-wrap">{vol.summary}</p>
                      )}
                      {volArcs.length > 0 && (
                        <div className="ml-3 space-y-1 border-l border-gray-200 dark:border-white/[0.08] pl-3">
                          {volArcs.map((arc) => (
                            <div key={arc.id} className="text-xs text-[#1D1D1F]/50 dark:text-white/40">
                              {arc.status === 'completed' ? '✅' : arc.status === 'active' ? '🔥' : '⏳'} {arc.title}（{arc.planned_chapters}章）
                              {arc.core_conflict && <span className="ml-1">— {arc.core_conflict}</span>}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            ) : plot.acts && plot.acts.length > 0 && (
              /* 向后兼容：无 volumes 时显示旧格式 acts */
              <div className="space-y-2">
                {plot.acts.map((act, i) => (
                  <div key={i} className="p-3 rounded-xl bg-black/[0.02] dark:bg-white/[0.04] space-y-1.5">
                    <div className="flex items-center gap-2">
                      <span className="text-xs bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF] px-2 py-0.5 rounded-full font-medium">第{i + 1}卷</span>
                      <span className="text-sm font-medium text-[#1D1D1F] dark:text-white">{act.title}</span>
                    </div>
                    {act.summary && (
                      <p className="text-sm text-[#1D1D1F]/60 dark:text-white/50 leading-relaxed whitespace-pre-wrap">{act.summary}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
