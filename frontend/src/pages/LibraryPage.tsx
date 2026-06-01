import { useNavigate } from 'react-router-dom'
import { useGenerationStore } from '../stores/generationStore'
import { BookOpen, PenTool, FileText, Clock } from 'lucide-react'

const cardCls = 'bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.2)]'

export default function LibraryPage() {
  const navigate = useNavigate()
  const novelTitle = useGenerationStore((s) => s.novel_title)
  const style = useGenerationStore((s) => s.style)
  const chapters = useGenerationStore((s) => s.chapters)
  const step = useGenerationStore((s) => s.step)
  const setStep = useGenerationStore((s) => s.setStep)
  const setNavigatedBack = useGenerationStore((s) => s.setNavigatedBack)

  const totalWords = chapters.reduce((sum, ch) => sum + (ch.word_count ?? 0), 0)
  const hasWork = style !== null || chapters.length > 0
  const STEP_LABELS = ['风格设定', '世界设定', '角色生成', '剧情生成', '章节生成']

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#1D1D1F] dark:text-white">小说库</h1>
        <p className="text-sm text-[#86868B] dark:text-[#98989D] mt-1">管理你的创作作品</p>
      </div>

      {hasWork ? (
        <div className={`${cardCls} p-6`}>
          <div className="flex items-start gap-4">
            <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-[#007AFF] to-[#5856D6] dark:from-[#0A84FF] dark:to-[#5E5CE6] flex items-center justify-center text-white flex-shrink-0">
              <BookOpen className="w-6 h-6" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-[#1D1D1F] dark:text-white truncate">{novelTitle || '未命名小说'}</h2>
                <span className="text-xs bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF] px-2.5 py-0.5 rounded-full font-medium">进行中</span>
              </div>
              {style && <p className="text-sm text-[#86868B] dark:text-[#98989D] mt-1">{style.genre}</p>}
              <div className="flex items-center gap-4 mt-3 text-xs text-[#86868B] dark:text-[#98989D]">
                <span className="flex items-center gap-1"><FileText className="w-3.5 h-3.5" />{chapters.length} 章</span>
                <span className="flex items-center gap-1"><PenTool className="w-3.5 h-3.5" />{totalWords.toLocaleString()} 字</span>
                <span className="flex items-center gap-1"><Clock className="w-3.5 h-3.5" />进行到：{STEP_LABELS[step] || '未开始'}</span>
              </div>
              <button
                onClick={() => { setStep(step); setNavigatedBack(false); navigate('/workbench') }}
                className="mt-4 px-4 py-2 bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white text-sm rounded-xl shadow-sm transition-colors"
              >继续创作</button>
            </div>
          </div>
        </div>
      ) : (
        <div className={`${cardCls} p-12 flex flex-col items-center justify-center text-center`}>
          <div className="w-16 h-16 rounded-2xl bg-black/[0.03] dark:bg-white/[0.06] flex items-center justify-center mb-4">
            <BookOpen className="w-8 h-8 text-[#86868B]/50 dark:text-[#98989D]/50" />
          </div>
          <h3 className="text-lg font-semibold text-[#1D1D1F] dark:text-white mb-2">还没有作品</h3>
          <p className="text-sm text-[#86868B] dark:text-[#98989D] mb-4">前往创作台开始你的第一部小说</p>
          <button
            onClick={() => { setStep(0); setNavigatedBack(false); navigate('/workbench') }}
            className="px-4 py-2 bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white text-sm rounded-xl shadow-sm transition-colors"
          >开始创作</button>
        </div>
      )}

      <div>
        <h2 className="text-base font-semibold text-[#1D1D1F] dark:text-white mb-3">已完结作品</h2>
        <div className={`${cardCls} p-8 flex flex-col items-center justify-center text-center`}>
          <p className="text-sm text-[#86868B] dark:text-[#98989D]">已完结的小说将展示在这里</p>
          <p className="text-xs text-[#86868B]/60 dark:text-[#98989D]/50 mt-1">完成创作后点击"完结"即可归档</p>
        </div>
      </div>
    </div>
  )
}
