import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { generateArcContinuation } from '../services/api'
import { useGenerationStore } from '../stores/generationStore'
import Loading from '../components/common/Loading'
import type { StoryArc } from '../types'

export default function ArcContinuationPage() {
 const navigate = useNavigate()
 const {
  world, characters, plot,
  arcs, timeline, volumeSummaries, novelSummary,
  volumes, addArc,
 } = useGenerationStore()

 const [title, setTitle] = useState('')
 const [coreConflict, setCoreConflict] = useState('')
 const [plannedChapters, setPlannedChapters] = useState(60)
 const [userDirection, setUserDirection] = useState('')
 const [aiResult, setAiResult] = useState<Partial<StoryArc> | null>(null)
 const [loading, setLoading] = useState(false)
 const [error, setError] = useState('')

 // 计算新弧线的起始章节
 const lastArc = arcs.length > 0 ? arcs[arcs.length - 1] : null
 const nextStartChapter = lastArc
  ? lastArc.start_chapter + (lastArc.planned_chapters || 0)
  : 1

 const handleAiExpand = async () => {
  if (!world || !characters || !plot) return
  setLoading(true)
  setError('')
  try {
   const result = await generateArcContinuation(
    world, characters, plot,
    timeline,
    volumeSummaries,
    novelSummary,
    arcs.map((a) => ({
     order: a.order, title: a.title,
     summary: a.summary, status: a.status,
    })),
    arcs.length + 1,
    nextStartChapter,
    userDirection,
   )
   setAiResult({
    ...result,
    status: result.status as StoryArc['status'] | undefined,
   })
   // 用 AI 结果填充未填写的字段
   if (!title && result.title) setTitle(result.title)
   if (!coreConflict && result.core_conflict) setCoreConflict(result.core_conflict)
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : 'AI 扩写失败')
  } finally {
   setLoading(false)
  }
 }

 const handleConfirm = () => {
  const newArc: StoryArc = {
   id: crypto.randomUUID(),
   title: aiResult?.title || title || `弧线 ${arcs.length + 1}`,
   summary: aiResult?.summary || '',
   order: arcs.length + 1,
   volume_order: (arcs[arcs.length - 1]?.volume_order ?? 0) + 1,
   planned_chapters: aiResult?.planned_chapters || plannedChapters,
   start_chapter: nextStartChapter,
   end_chapter: null,
   status: 'planned',
   core_conflict: aiResult?.core_conflict || coreConflict,
   key_characters: aiResult?.key_characters || [],
   resolution: aiResult?.resolution || '',
   phases: aiResult?.phases || [],
  }
  addArc(newArc)
  navigate('/workbench')
 }

 if (!world || !plot) {
  return (
   <div className="max-w-3xl mx-auto p-6 text-center">
    <p className="text-gray-500">请先完成世界观和剧情大纲的创建。</p>
    <button
     className="mt-4 px-4 py-2 bg-indigo-600 text-white rounded-lg"
     onClick={() => navigate('/workbench')}
    >
     返回工作台
    </button>
   </div>
  )
 }

 return (
  <div className="max-w-5xl mx-auto p-6">
   <h1 className="text-xl font-bold mb-6">➕ 续写新弧线</h1>

   <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
    {/* ── 左侧：已有剧情概览 ── */}
    <div className="space-y-4">
     <h2 className="text-sm font-medium text-gray-700 dark:text-white/80">
      📖 已有剧情概览
     </h2>

     {/* 按卷分组显示弧线 */}
     {volumes.length > 0 ? (
      volumes.map((vol) => {
       const volArcs = arcs.filter((a) => a.volume_order === vol.order)
       if (volArcs.length === 0) return null
       const isCompleted = volArcs.every((a) => a.status === 'completed')
       return (
        <div
         key={vol.id}
         className={`border rounded-lg p-3 text-xs ${
          isCompleted
           ? 'border-green-200 dark:border-green-500/30 bg-green-50/30 dark:bg-green-500/[0.04]'
           : 'border-gray-200 dark:border-white/[0.08]'
         }`}
        >
         <div className="flex items-center justify-between mb-2">
          <span className="font-medium text-gray-800 dark:text-white/90">
           {isCompleted ? '✅' : '📖'} 第{vol.order}卷：{vol.title}
          </span>
          {vol.estimated_chapters > 0 && (
           <span className="text-gray-400 dark:text-[#98989D]/70">
            约 {vol.estimated_chapters} 章
           </span>
          )}
         </div>
         {vol.division_criteria && (
          <p className="text-gray-500 dark:text-white/50 mb-2">
           {vol.division_criteria}
          </p>
         )}
         <div className="ml-2 space-y-2 border-l border-gray-200 dark:border-white/[0.08] pl-2">
          {volArcs.map((arc) => {
           const statusIcon = arc.status === 'completed' ? '✅' : arc.status === 'active' ? '🔥' : '⏳'
           return (
            <div key={arc.id} className="space-y-0.5">
             <div className="flex items-center justify-between">
              <span className="font-medium text-gray-700 dark:text-white/80">
               {statusIcon} 弧{arc.order}：{arc.title}
              </span>
              <span className="text-gray-400 dark:text-[#98989D]/70">
               第{arc.start_chapter}-{arc.end_chapter ?? '?'}章
              </span>
             </div>
             {arc.core_conflict && (
              <p className="text-gray-500 dark:text-white/50">
               冲突：{arc.core_conflict}
              </p>
             )}
             {arc.summary && (
              <p className="text-gray-400 dark:text-white/40 line-clamp-2">
               {arc.summary}
              </p>
             )}
            </div>
           )
          })}
         </div>
        </div>
       )
      })
     ) : (
      /* 无卷结构：向后兼容，平铺显示 */
      arcs.map((arc) => {
       const statusIcon = arc.status === 'completed' ? '✅' : arc.status === 'active' ? '🔥' : '⏳'
       return (
        <div
         key={arc.id}
         className="border border-gray-200 dark:border-white/[0.08] rounded-lg p-3 text-xs"
        >
         <div className="flex items-center justify-between mb-1">
          <span className="font-medium text-gray-800 dark:text-white/90">
           {statusIcon} 弧线 {arc.order}：{arc.title}
          </span>
          <span className="text-gray-400 dark:text-[#98989D]/70">
           第{arc.start_chapter}-{arc.end_chapter ?? '?'}章
          </span>
         </div>
         {arc.core_conflict && (
          <p className="text-gray-600 dark:text-white/60 mt-1">
           冲突：{arc.core_conflict}
          </p>
         )}
         {arc.summary && (
          <p className="text-gray-500 dark:text-white/50 mt-1 line-clamp-3">
           {arc.summary}
          </p>
         )}
        </div>
       )
      })
     )}

     {/* 全书摘要 */}
     {novelSummary && (
      <div className="border-t border-gray-200 dark:border-white/[0.08] pt-3">
       <p className="text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
        全书摘要
       </p>
       <p className="text-xs text-gray-600 dark:text-white/60">
        {novelSummary.summary}
       </p>
      </div>
     )}
    </div>

    {/* ── 右侧：新弧线配置 ── */}
    <div className="space-y-4">
     <h2 className="text-sm font-medium text-gray-700 dark:text-white/80">
      🆕 新弧线配置
     </h2>

     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       弧线标题
      </label>
      <input
       className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1.5 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white focus:ring-2 focus:ring-indigo-400 focus:outline-none"
       value={title}
       onChange={(e) => setTitle(e.target.value)}
       placeholder={aiResult?.title || '输入弧线标题'}
      />
     </div>

     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       核心冲突
      </label>
      <textarea
       className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1.5 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white focus:ring-2 focus:ring-indigo-400 focus:outline-none"
       rows={2}
       value={coreConflict}
       onChange={(e) => setCoreConflict(e.target.value)}
       placeholder={aiResult?.core_conflict || '输入本弧线的核心冲突'}
      />
     </div>

     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       起始章节
      </label>
      <p className="text-sm text-gray-700 dark:text-white/80">
       第 {nextStartChapter} 章
      </p>
     </div>

     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       预计章数
      </label>
      <input
       type="number"
       className="w-28 border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1.5 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white focus:ring-2 focus:ring-indigo-400 focus:outline-none"
       min={10}
       max={200}
       value={plannedChapters}
       onChange={(e) => setPlannedChapters(Math.max(10, parseInt(e.target.value, 10) || 60))}
      />
     </div>

     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       续写方向（用户输入）
      </label>
      <textarea
       className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1.5 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white focus:ring-2 focus:ring-indigo-400 focus:outline-none"
       rows={3}
       value={userDirection}
       onChange={(e) => setUserDirection(e.target.value)}
       placeholder="描述你想在新弧线中写什么内容..."
      />
     </div>

     {/* AI 补充扩写 */}
     <button
      className="w-full bg-indigo-600 text-white px-4 py-2 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
      disabled={loading}
      onClick={handleAiExpand}
     >
      {loading ? <Loading mini text="AI 补充扩写中..." /> : '🤖 AI 补充扩写'}
     </button>

     {error && <p className="text-red-500 text-sm">{error}</p>}

     {/* AI 扩写结果 */}
     {aiResult && (
      <div className="border border-purple-200 dark:border-purple-500/20 rounded-lg p-3 bg-purple-50/50 dark:bg-purple-500/[0.04] text-xs space-y-1">
       <p className="font-medium text-purple-700 dark:text-purple-300">
        AI 扩写结果
       </p>
       {aiResult.summary && (
        <p className="text-gray-600 dark:text-white/60">
         概要：{aiResult.summary}
        </p>
       )}
       {aiResult.resolution && (
        <p className="text-gray-500 dark:text-white/50">
         收束条件：{aiResult.resolution}
        </p>
       )}
       {aiResult.key_characters && aiResult.key_characters.length > 0 && (
        <p className="text-gray-500 dark:text-white/50">
         重点角色：{aiResult.key_characters.join('、')}
        </p>
       )}
      </div>
     )}

     {/* 确认按钮 */}
     <button
      className="w-full bg-green-600 text-white px-4 py-2.5 rounded-lg font-medium hover:bg-green-700"
      onClick={handleConfirm}
     >
      ✅ 确认创建新弧线
     </button>
    </div>
   </div>

   {/* 返回按钮 */}
   <div className="mt-6">
    <button
     className="border border-gray-300 dark:border-white/[0.1] text-gray-600 dark:text-white/70 px-5 py-2.5 rounded-lg font-medium hover:bg-gray-50 dark:hover:bg-white/[0.04]"
     onClick={() => navigate('/workbench')}
    >
     ← 返回工作台
    </button>
   </div>
  </div>
 )
}
