import { useState } from 'react'
import { generatePlot, generateBookDescription, generateArcsForVolume, splitVolume, preseedRegistries, generatePhasesForArc } from '../../services/api'
import { useGenerationStore } from '../../stores/generationStore'
import { useReadOnlyToast } from '../useReadOnlyToast'
import ReadOnlyBanner from '../ReadOnlyBanner'
import Loading from '../common/Loading'
import type { PlotOutline, StoryArc, Volume } from '../../types'
import NovelTitleBanner from '../NovelTitleBanner'
import { Input } from '../ui/input'
import { Textarea } from '../ui/textarea'


interface Props {
 onConfirm: () => void
 onBack: () => void
}

export default function PlotStep({ onConfirm, onBack }: Props) {
 const {
  world,
  characters,
  style,
  plot,
  isGenerating,
  plot_idea,
  book_description,
  setPlot,
  setPlotIdea,
  setBookDescription,
  updatePlot,
  plot_hint,
  setPlotHint,
  isNavigatedBack,
  targetTotalChapters,
  setTargetTotalChapters,
  arcs, addArc, setCurrentArcIndex,
  generationConfig,
  setVolumes,
  updateVolume,
  updateArcById,
 } = useGenerationStore()

 /* ── 只读模式：顶栏穿梭回看 ──────────── */
 const readOnly = isNavigatedBack

 /* ── 兼容层：acts → volumes ──────────── */
 const effectiveVolumes: Volume[] = (() => {
  if (plot?.volumes && plot.volumes.length > 0) return plot.volumes
  if (plot?.acts && plot.acts.length > 0) {
   return plot.acts.map((act, i) => ({
    id: `act-${act.order}`,
    title: act.title.replace(/^第[一二三四五六七八九十\d]+幕[：:]\s*/, '') || act.title,
    summary: act.summary,
    order: act.order,
    estimated_chapters: act.planned_chapters || 200,
    division_criteria: '',
    arcs: [],
    status: i === 0 ? 'active' as const : 'planned' as const,
   }))
  }
  return []
 })()

 /* ── 只读 Toast 拦截 ───────────────────── */
 const { readOnlyCaptureHandler, ToastContainer } = useReadOnlyToast()


 const [error, setError] = useState('')
 const [ideaLoading, setIdeaLoading] = useState(false)
 const [descLoading, setDescLoading] = useState(false)

 /* ── 弧线生成状态 ── */
 const [generatingArcs, setGeneratingArcs] = useState(false)
 const [generatingArcVolume, setGeneratingArcVolume] = useState<number | null>(null)

 /* ── 卷拆分状态 ── */
 const [splittingVolume, setSplittingVolume] = useState<number | null>(null)

 /* ── 阶段里程碑生成状态 ── */
 const [generatingPhases, setGeneratingPhases] = useState<string | null>(null)

 /** 拆分大卷为子卷 */
 const handleSplitVolume = async (vol: Volume) => {
  if (!plot) return

  // 如果该卷已有弧线，确认后清除
  const volArcs = arcs.filter((a) => a.volume_order === vol.order)
  if (volArcs.length > 0) {
   const ok = window.confirm(`第${vol.order}卷已有 ${volArcs.length} 条弧线，拆分后这些弧线将被清除。确认拆分？`)
   if (!ok) return
   // 清除该卷的弧线
   const remainingArcs = arcs.filter((a) => a.volume_order !== vol.order)
   useGenerationStore.setState({ arcs: remainingArcs })
  }

  setSplittingVolume(vol.order)
  setError('')
  try {
   const maxChapters = targetTotalChapters
    ? Math.ceil(targetTotalChapters / Math.max(3, Math.floor(targetTotalChapters / 200)))
    : 200
   const result = await splitVolume(vol.title, vol.summary, vol.estimated_chapters, maxChapters)
   const subs = result.sub_volumes
   if (!subs || subs.length < 2) {
    setError('拆分失败：AI 未返回有效子卷')
    return
   }
   // 用子卷替换原卷，重新编号
   const oldVolumes = effectiveVolumes
   const newVolumes: Volume[] = []
   let order = 1
   for (const v of oldVolumes) {
    if (v.order === vol.order) {
     // 替换为子卷
     for (const sv of subs) {
      newVolumes.push({
       ...v,
       id: crypto.randomUUID(),
       title: sv.title,
       summary: sv.summary,
       estimated_chapters: sv.estimated_chapters,
       division_criteria: sv.division_criteria || '',
       order: order++,
      })
     }
    } else {
     newVolumes.push({ ...v, order: order++ })
    }
   }
   setVolumes(newVolumes)
   updatePlot('volumes', newVolumes)
  } catch (e) {
   setError(e instanceof Error ? e.message : '卷拆分失败')
  } finally {
   setSplittingVolume(null)
  }
 }

 /** 下一步解锁条件：一键推演内容 或 手动输入内容，满足其一即可 */
 const canUnlock = plot_idea.trim() !== '' || plot_hint.trim() !== ''



 /** 确认并合并数据到 Store */
 const handleConfirm = () => {
  const mergedIdea = [plot_idea, plot_hint].filter(Boolean).join('\n\n')
  if (plot) {
   if (plot_idea.trim()) {
    updatePlot('core_conflict', mergedIdea)
   } else if (mergedIdea.trim()) {
    updatePlot('core_conflict', plot.core_conflict
     ? `${plot.core_conflict}\n\n${mergedIdea}`
     : mergedIdea,
    )
   }
  } else {
   setPlot({
    id: `plot-${Date.now()}`,
    world_id: world?.id ?? '',
    main_characters: characters.map((c) => c.name),
    core_conflict: mergedIdea,
    volumes: [],
    acts: [],
    arcs: [],
    current_arc_index: 0,
    theme: null,
    narrative_perspective: null,
    version: 1,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
   })
  }
  onConfirm()
 }

 /** 计算下一个需要生成弧线的卷 */
 const nextVolumeToGenerate = (() => {
  if (effectiveVolumes.length === 0) return null
  for (const vol of effectiveVolumes) {
   const volArcs = arcs.filter((a) => a.volume_order === vol.order)
   if (volArcs.length === 0) return vol
  }
  return null
 })()

 /** 已生成弧线的卷数 */
 const volumesWithArcs = effectiveVolumes.filter((v) => arcs.some((a) => a.volume_order === v.order)).length

 /** 🎲 为指定卷生成弧线 */
 const handleGenerateArcs = async (volume: Volume) => {
  if (!world || !characters) return
  setGeneratingArcs(true)
  setGeneratingArcVolume(volume.order)
  setError('')
  try {
   const estimatedChapters = volume.estimated_chapters || 200
   // 读取最新 store 状态（重新生成时外部可能已清除该卷弧线）
   const store = useGenerationStore.getState()
   const currentArcs = store.arcs

   // ── 仅使用前序卷的弧线数据，禁止后面的卷污染当前卷 ──
   const prevVolumeArcs = currentArcs.filter((a) => a.volume_order < volume.order)
   // 起始章节号 = 前序卷所有弧的 planned_chapters 之和 + 1
   let startCh = prevVolumeArcs.reduce((sum, a) => sum + a.planned_chapters, 0) + 1
   // 弧线序号 = 前序卷弧线数 + 1 开始
   const baseOrder = prevVolumeArcs.length
   // 弧线摘要：只传前序卷的，不传后面卷的
   const prevArcIds = new Set(prevVolumeArcs.map((a) => a.id))
   const filteredSummaries = store.arcSummaries.filter((s) => prevArcIds.has(s.arc_id))

   const result = await generateArcsForVolume(
    volume,
    world, characters,
    generationConfig.target_total_chapters || 300,
    store.novelSummary,
    filteredSummaries,
    store.timeline.map((t) => ({ chapter_number: t.chapter_number, summary: t.summary })),
    volume.order,
    estimatedChapters,
    startCh,
    effectiveVolumes.map((v) => ({
     order: v.order,
     title: v.title,
     summary: v.summary,
     estimated_chapters: v.estimated_chapters,
    })),
   )
   // 从 store 重新读取（API 调用期间可能有变化）
   const freshArcs = useGenerationStore.getState().arcs
   const newArcs: StoryArc[] = result.arcs.map((arcData, ai) => {
    const arc: StoryArc = {
     id: crypto.randomUUID(),
     title: arcData.title,
     summary: arcData.summary,
     order: baseOrder + ai + 1,
     volume_order: volume.order,
     planned_chapters: arcData.planned_chapters,
     start_chapter: startCh,
     end_chapter: null,
     status: ai === 0 && volume.order === 1 ? 'active' : 'planned',
     core_conflict: arcData.core_conflict,
     key_characters: arcData.key_characters,
     resolution: arcData.resolution,
     phases: arcData.phases || [],
     emotional_arc: arcData.emotional_arc || '',
    }
    startCh += arcData.planned_chapters
    return arc
   })
   newArcs.forEach((arc) => addArc(arc))
   // 同步弧线到 plot.arcs，确保 PlotOutline 包含最新弧线数据
   const allArcs = [...freshArcs, ...newArcs]
   updatePlot('arcs', allArcs)
   // 同步弧线到对应卷的 Volume.arcs
   if (effectiveVolumes.length > 0) {
    const updatedVolumes = effectiveVolumes.map((v) =>
     v.order === volume.order
      ? { ...v, arcs: newArcs, status: 'active' as const }
      : v
    )
    updatePlot('volumes', updatedVolumes)
   }
   if (volume.order === 1 && freshArcs.length === 0 && newArcs.length > 0) {
    setCurrentArcIndex(0)
   }
  } catch (e) {
   setError(e instanceof Error ? e.message : `第${volume.order}卷弧线生成失败`)
  } finally {
   setGeneratingArcs(false)
   setGeneratingArcVolume(null)
  }
 }

 /** 📖 AI 一键生成本书简介 */
 const handleGenerateDescription = async () => {
  if (!world || characters.length === 0) return
  setError('')
  setDescLoading(true)
  try {
   const result = await generateBookDescription(
    world,
    style,
    characters,
    plot,
   )
   setBookDescription(result.description)
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '简介生成失败')
  } finally {
   setDescLoading(false)
  }
 }

 /** 🎲 一键推演剧情大纲 — 直接生成结构化大纲（含弧线） */
 const handleIdeaPush = async () => {
  if (!world || characters.length === 0) return
  setError('')
  setIdeaLoading(true)
  try {
   // 合并 plot_hint（如果有）作为额外剧情诉求
   const hint = plot_hint.trim()
    ? `\n\n用户额外要求：${plot_hint.trim()}`
    : ''

   // 如果没设目标章数，默认 300（触发卷结构生成）
   const chapters = targetTotalChapters ?? 300

   const result = await generatePlot(
    world, characters,
    `请基于世界观和角色推演全书剧情架构${hint}`,
    style ?? undefined,
    chapters,
   )
   // 同步回写 targetTotalChapters（如果之前是 null）
   if (!targetTotalChapters) {
    setTargetTotalChapters(chapters)
   }
   setPlot(result)
   // 同步设置 plot_idea 用于展示
   setPlotIdea(result.core_conflict)

   // Registry 冷启动：预填充故事结构数据
   try {
    const characters = useGenerationStore.getState().characters
    await preseedRegistries(characters, result)
   } catch {
    // 预填充失败不影响主流程
   }
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '推演失败')
  } finally {
   setIdeaLoading(false)
  }
 }

 const handleChange = (key: keyof PlotOutline, value: PlotOutline[keyof PlotOutline]) => {
  updatePlot(key, value)
 }

 return (
  <div
   onClickCapture={(e) => readOnlyCaptureHandler(readOnly, e)}
  >
   {/* ── 只读 Alert ──────────────────────────────── */}
   <ReadOnlyBanner />

   {/* ── 只读 Toast 容器 ─────────────────────────── */}
   <ToastContainer />

   <NovelTitleBanner />
   <h2 className="text-xl font-bold mb-4">📜 剧情大纲</h2>

   {world && (
    <p className="text-sm text-gray-500 dark:text-[#98989D] mb-1">
     世界：<span className="font-medium text-gray-700 dark:text-white/80">{world.name}</span>
    </p>
   )}
   <p className="text-sm text-gray-500 dark:text-[#98989D] mb-4">
    角色数：<span className="font-medium text-gray-700 dark:text-white/80">{characters.length}</span>
   </p>

   {/* ── 🎲 一键推演区域 ─────────────────────────────── */}
   <div className="mb-6 p-4 border border-dashed border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-lg bg-indigo-50 dark:bg-[#0A84FF]/[0.08]">
    <div className="flex items-start justify-between gap-4">
     <div className="flex-1">
      <label className="block text-sm font-medium text-indigo-700 dark:text-[#64D2FF] mb-1.5">
       🎲 一键智能推演大纲
      </label>
      <p className="text-xs text-indigo-600 dark:text-[#64D2FF]/80 leading-relaxed">
       ✨ AI 将深度融合世界观与角色，按目标章数推演全书弧线级剧情架构（卷 → 弧二层结构）。
      </p>
     </div>
     <button
      className="shrink-0 flex items-center gap-1.5 bg-indigo-600 text-white px-4 py-2 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
      disabled={ideaLoading || isGenerating || characters.length === 0 || readOnly}
      onClick={handleIdeaPush}
     >
      {ideaLoading ? (
       <Loading mini text="天道推演中，AI 正在架构弧线级剧情大纲…" />
      ) : (
       <>
        <span className="text-lg">🎲</span>
        一键推演
       </>
      )}
     </button>
    </div>

    {/* 预期总章数 + 补充诉求 */}
    <div className="mt-3 space-y-2">
     <div className="flex items-center gap-3">
      <label className="text-sm font-medium text-indigo-700 dark:text-[#64D2FF] shrink-0">
       预期总章数
      </label>
      <Input
       inputSize="sm"
       type="number"
       className="w-28"
       placeholder="留空不限"
       min={1}
       value={targetTotalChapters ?? ''}
       onChange={(e) => {
        const v = e.target.value
        setTargetTotalChapters(v ? Math.max(1, parseInt(v, 10)) : null)
       }}
       readOnly={readOnly}
      />
      <span className="text-xs text-indigo-600/70 dark:text-[#64D2FF]/60">
       设值后 AI 自动规划弧线，留空则自由发挥
      </span>
     </div>
     <Textarea
      rows={2}
      placeholder="可选：补充特殊剧情要求（如「前三章加入退婚情节」「主角是反派私生子」等）"
      value={plot_hint}
      onChange={(e) => setPlotHint(e.target.value)}
      disabled={ideaLoading}
      readOnly={readOnly}
     />
    </div>

    {/* AI 推演结果 — 可编辑 */}
    {plot_idea && (
     <Textarea
      rows={5}
      placeholder="推演结果..."
      value={plot_idea}
      onChange={(e) => setPlotIdea(e.target.value)}
      disabled={ideaLoading}
      readOnly={readOnly}
     />
    )}
   </div>

   {error && <p className="text-red-500 text-sm mt-2">{error}</p>}

   {/* 结果展示 — 可编辑 */}
   {plot && (
    <div className="mt-6 space-y-3">
     <div className="border border-gray-200 dark:border-white/[0.08] rounded-lg p-4 bg-gray-50 dark:bg-white/[0.04] ">
      <EditableArea
       label="核心冲突"
       value={plot.core_conflict}
       onChange={(v) => handleChange('core_conflict', v)}
       readOnly={readOnly}
      />
      <div className="grid grid-cols-2 gap-2 mt-2">
       <EditableField
        label="主题"
        value={plot.theme ?? ''}
        onChange={(v) => handleChange('theme', v || null)}
        readOnly={readOnly}
       />
       <EditableField
        label="叙事视角"
        value={plot.narrative_perspective ?? ''}
        onChange={(v) => handleChange('narrative_perspective', v || null)}
        readOnly={readOnly}
       />
      </div>
     </div>

     {/* ── 卷+弧两层结构展示 ── */}
     {effectiveVolumes.length > 0 ? (
      <div className="space-y-3">
       <p className="text-sm font-medium text-indigo-700 dark:text-[#64D2FF]">
        📚 卷结构（{effectiveVolumes.length} 卷 · {arcs.length} 弧）
       </p>
       {effectiveVolumes.map((vol) => {
        const volArcs = arcs.filter((a) => a.volume_order === vol.order)
        const totalChapters = volArcs.length > 0
         ? volArcs.reduce((sum, a) => sum + a.planned_chapters, 0)
         : vol.estimated_chapters || 200
        return (
         <div
          key={vol.id || vol.order}
          className="border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-lg p-4 bg-indigo-50/30 dark:bg-[#0A84FF]/[0.04] space-y-2"
         >
          <div className="flex items-center justify-between">
           <span className="text-sm font-medium text-indigo-700 dark:text-[#64D2FF]">
            📖 第{vol.order}卷：
            <ClickToEdit
             value={vol.title}
             onChange={(v) => updateVolume(vol.order, { title: v })}
             readOnly={readOnly}
            >
             {vol.title}
            </ClickToEdit>
           </span>
           <span className="text-xs text-gray-400 dark:text-[#98989D]/70">
            约 {totalChapters} 章
           </span>
          </div>
          {vol.division_criteria && (
           <ClickToEditArea
            value={vol.division_criteria}
            onChange={(v) => updateVolume(vol.order, { division_criteria: v })}
            readOnly={readOnly}
            className="text-xs text-indigo-600/70 dark:text-[#64D2FF]/60"
           >
            分卷理由：{vol.division_criteria}
           </ClickToEditArea>
          )}
          {vol.summary && (
           <ClickToEditArea
            value={vol.summary}
            onChange={(v) => updateVolume(vol.order, { summary: v })}
            readOnly={readOnly}
            className="text-xs text-gray-600 dark:text-white/60"
           >
            {vol.summary}
           </ClickToEditArea>
          )}
          {/* 卷内弧线 */}
          {volArcs.length > 0 && (
           <div className="ml-3 mt-2 space-y-2 border-l-2 border-purple-200 dark:border-purple-500/30 pl-3">
            {volArcs.map((arc, ai) => {
             const statusIcon = ai === 0 && vol.order === 1 ? '🔥' : '⏳'
             return (
              <div key={arc.id || ai} className="space-y-1">
               <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-purple-700 dark:text-purple-300">
                 {statusIcon} 弧{arc.order}：
                 <ClickToEdit
                  value={arc.title}
                  onChange={(v) => updateArcById(arc.id, { title: v })}
                  readOnly={readOnly}
                 >
                  {arc.title}
                 </ClickToEdit>
                </span>
                <span className="text-xs text-gray-400 dark:text-[#98989D]/70">
                 {arc.planned_chapters} 章
                </span>
               </div>
               {/* 弧线进度条（大纲阶段：第一卷第一弧显示初始进度，其余待开始） */}
               <div className="mt-1 w-full bg-gray-200 dark:bg-white/[0.1] rounded-full h-1.5">
                <div
                 className={`h-1.5 rounded-full transition-all ${
                  ai === 0 && vol.order === 1
                   ? 'bg-purple-500'
                   : 'bg-gray-300 dark:bg-white/20'
                 }`}
                 style={{
                  width: ai === 0 && vol.order === 1 ? '5%' : '0%',
                 }}
                />
               </div>
               {arc.core_conflict && (
                <ClickToEditArea
                 value={arc.core_conflict}
                 onChange={(v) => updateArcById(arc.id, { core_conflict: v })}
                 readOnly={readOnly}
                 className="text-xs text-gray-500 dark:text-white/50"
                >
                 冲突：{arc.core_conflict}
                </ClickToEditArea>
               )}
               {arc.resolution && (
                <ClickToEditArea
                 value={arc.resolution}
                 onChange={(v) => updateArcById(arc.id, { resolution: v })}
                 readOnly={readOnly}
                 className="text-xs text-gray-400 dark:text-[#98989D]/60"
                >
                 收束：{arc.resolution}
                </ClickToEditArea>
               )}
               {/* 阶段里程碑 */}
               {arc.phases && arc.phases.length > 0 && (
                <div className="ml-2 mt-1 space-y-0.5">
                 {arc.phases.map((phase) => (
                  <div key={phase.phase_order} className="flex items-start gap-1.5">
                   <span className="text-[10px] text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5">
                    ▸ {phase.title}
                   </span>
                   <span className="text-[10px] text-gray-400 dark:text-[#98989D]/60">
                    第{arc.start_chapter + phase.start_offset}-{arc.start_chapter + phase.end_offset - 1}章
                   </span>
                  </div>
                 ))}
                </div>
               )}
               {/* 生成阶段里程碑按钮 */}
               {(!arc.phases || arc.phases.length === 0) && (
                <button
                 className="mt-1 px-3 py-1 text-xs font-medium text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-500/10 border border-emerald-200 dark:border-emerald-500/20 rounded hover:bg-emerald-100 dark:hover:bg-emerald-500/20 transition-colors disabled:opacity-50"
                 disabled={generatingPhases === arc.id || readOnly}
                 onClick={async () => {
                  if (!world) return
                  setGeneratingPhases(arc.id)
                  setError('')
                  try {
                   const phases = await generatePhasesForArc(
                    arc,
                    world,
                    characters,
                    style ?? undefined,
                   )
                   updateArcById(arc.id, { phases })
                  } catch (e) {
                   setError(e instanceof Error ? e.message : '生成阶段里程碑失败')
                  } finally {
                   setGeneratingPhases(null)
                  }
                 }}
                >
                 {generatingPhases === arc.id ? '生成中...' : '🎯 生成阶段里程碑'}
                </button>
               )}
              </div>
             )
            })}
           </div>
          )}
         </div>
        )
       })}
      </div>
     ) : (
      /* 向后兼容：无 volumes 时显示旧格式 acts */
      plot.acts && plot.acts.length > 0 && (
       <div className="space-y-2">
        {plot.acts.map((act) => (
         <div key={act.order} className="border border-gray-200 dark:border-white/[0.08] rounded-lg p-3">
          <p className="text-xs text-gray-400 dark:text-[#98989D]/70 font-mono">第 {act.order} 卷</p>
          <p className="text-sm font-medium text-gray-700 dark:text-white/80">{act.title}</p>
          {act.summary && <p className="text-xs text-gray-500 dark:text-white/50 mt-1">{act.summary}</p>}
         </div>
        ))}
       </div>
      )
     )}
    </div>
   )}

   {/* ── 🎯 卷+弧结构管理（剧情大纲与本书简介之间） ── */}
   {plot && (
    <div className="mt-8 pt-6 border-t-2 border-dashed border-indigo-200 dark:border-[#0A84FF]/[0.2]">
     <div className="flex items-center justify-between mb-3">
      <label className="block text-sm font-medium text-indigo-700 dark:text-[#64D2FF]">
       🎯 卷+弧结构
      </label>
      {effectiveVolumes.length > 0 && (
       <span className="text-xs text-indigo-500 dark:text-[#64D2FF]/70">
        {effectiveVolumes.length} 卷 · 已生成 {volumesWithArcs} 卷弧线 · 共 {arcs.length} 弧
       </span>
      )}
     </div>

     {/* 无卷结构：显示一键生成卷结构按钮 */}
     {effectiveVolumes.length === 0 && (
      <div className="p-4 border border-dashed border-indigo-300 dark:border-[#0A84FF]/[0.3] rounded-lg bg-indigo-50/50 dark:bg-[#0A84FF]/[0.06]">
       <p className="text-sm text-indigo-700 dark:text-[#64D2FF] mb-2 text-center">
        尚未生成卷结构
       </p>
       <p className="text-xs text-gray-500 dark:text-[#98989D] mb-3 text-center">
        AI 将基于当前剧情大纲自动规划卷结构，之后可为每卷生成弧线。
       </p>
       <div className="flex items-center justify-center gap-3 mb-3">
        <label className="text-xs font-medium text-indigo-700 dark:text-[#64D2FF] shrink-0">
         预期总章数
        </label>
        <Input
         inputSize="sm"
         type="number"
         className="w-28"
         placeholder="默认300"
         min={1}
         value={targetTotalChapters ?? ''}
         onChange={(e) => {
          const v = e.target.value
          setTargetTotalChapters(v ? Math.max(1, parseInt(v, 10)) : null)
         }}
         disabled={ideaLoading || readOnly}
        />
        <span className="text-xs text-indigo-600/70 dark:text-[#64D2FF]/60">
         留空默认 300 章
        </span>
       </div>
       <div className="text-center">
        <button
         className="bg-indigo-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
         disabled={ideaLoading || !world || characters.length === 0 || readOnly}
         onClick={handleIdeaPush}
        >
         {ideaLoading
         ? <Loading mini text="AI 正在生成卷结构…" />
         : '🎲 一键生成卷结构'}
        </button>
       </div>
      </div>
     )}

     {/* 有卷结构：显示卷+弧面板 */}
     {effectiveVolumes.length > 0 && (
      <>
       <p className="text-xs text-gray-500 dark:text-[#98989D] mb-3">
        为每卷生成弧线后，进入章节生成页即可按弧线节奏写书。
       </p>

       <div className="space-y-3">
        {effectiveVolumes.map((vol) => {
         const volArcs = arcs.filter((a) => a.volume_order === vol.order)
         const hasArcs = volArcs.length > 0
         const isCompleted = hasArcs && volArcs.every((a) => a.status === 'completed')
         return (
          <div
           key={vol.id}
           className={`p-4 rounded-lg border ${
            isCompleted
             ? 'border-green-200 dark:border-green-500/30 bg-green-50/50 dark:bg-green-500/[0.04]'
             : hasArcs
              ? 'border-indigo-200 dark:border-[#0A84FF]/[0.2] bg-indigo-50/30 dark:bg-[#0A84FF]/[0.04]'
              : 'border-gray-200 dark:border-white/[0.08] bg-gray-50 dark:bg-white/[0.02]'
           }`}
          >
           <div className="flex items-center justify-between mb-1">
            <span className="text-sm font-medium text-gray-800 dark:text-white/90">
             {isCompleted ? '✅' : hasArcs ? '📖' : '📚'} 第{vol.order}卷：{vol.title}
            </span>
            <div className="flex items-center gap-2">
             <span className="text-xs text-gray-400 dark:text-[#98989D]/70">
              约 {vol.estimated_chapters} 章
             </span>
             {vol.estimated_chapters > 200 && (
              <button
               className="text-xs text-amber-600 dark:text-[#FF9500] hover:text-amber-700 border border-amber-300 dark:border-[#FF9500]/[0.3] rounded px-2 py-0.5 hover:bg-amber-50 dark:hover:bg-[#FF9500]/[0.08] transition-colors disabled:opacity-50"
               disabled={splittingVolume === vol.order || generatingArcs}
               onClick={() => handleSplitVolume(vol)}
              >
               {splittingVolume === vol.order ? '拆分中…' : '✂️ 拆分'}
              </button>
             )}
            </div>
           </div>
           {vol.division_criteria && (
            <p className="text-xs text-gray-500 dark:text-white/50 mb-2">{vol.division_criteria}</p>
           )}

           {/* 已生成的弧线 */}
           {hasArcs && (
            <div className="ml-2 mt-2 space-y-2 border-l-2 border-purple-200 dark:border-purple-500/30 pl-3">
             {volArcs.map((arc) => (
              <div key={arc.id} className="space-y-0.5">
               <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-purple-700 dark:text-purple-300">
                 {arc.status === 'completed' ? '✅' : arc.status === 'active' ? '🔥' : '⏳'} 弧{arc.order}：{arc.title}
                </span>
                <span className="text-xs text-gray-400 dark:text-[#98989D]/70">
                 {arc.planned_chapters} 章
                </span>
               </div>
               {arc.core_conflict && (
                <p className="text-xs text-gray-500 dark:text-white/50">冲突：{arc.core_conflict}</p>
               )}
               {/* 阶段里程碑 */}
               {arc.phases && arc.phases.length > 0 && (
                <div className="ml-2 mt-1 space-y-0.5">
                 {arc.phases.map((phase) => (
                  <div key={phase.phase_order} className="flex items-start gap-1.5">
                   <span className="text-[10px] text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5">
                    ▸ {phase.title}
                   </span>
                   <span className="text-[10px] text-gray-400 dark:text-[#98989D]/60">
                    第{arc.start_chapter + phase.start_offset}-{arc.start_chapter + phase.end_offset - 1}章
                   </span>
                  </div>
                 ))}
                </div>
               )}
              </div>
             ))}
            </div>
           )}

           {/* 弧线生成/重新生成按钮 */}
           <div className="mt-2">
            <button
             className={`w-full px-4 py-2 rounded-lg text-xs font-medium disabled:opacity-50 disabled:cursor-not-allowed transition-colors ${
              hasArcs
               ? 'border border-amber-300 dark:border-[#FF9500]/[0.3] text-amber-600 dark:text-[#FF9500] hover:bg-amber-50 dark:hover:bg-[#FF9500]/[0.08]'
               : 'bg-indigo-600 text-white hover:bg-indigo-700'
             }`}
             disabled={generatingArcs || readOnly || (!hasArcs && !!nextVolumeToGenerate && nextVolumeToGenerate.order !== vol.order)}
             onClick={() => {
              if (hasArcs) {
               const ok = window.confirm(`重新生成将覆盖第${vol.order}卷的现有弧线和阶段里程碑，确认？`)
               if (!ok) return
               // 彻底清除该卷旧弧线 + 对应摘要 + plot.arcs
               const remainingArcs = arcs.filter((a) => a.volume_order !== vol.order)
               const removedArcIds = new Set(volArcs.map((a) => a.id))
               const remainingSummaries = useGenerationStore.getState().arcSummaries.filter(
                (s) => !removedArcIds.has(s.arc_id),
               )
               useGenerationStore.setState({
                arcs: remainingArcs,
                arcSummaries: remainingSummaries,
               })
               // 同步清除 plot.arcs
               if (plot) {
                updatePlot('arcs', remainingArcs)
               }
              }
              handleGenerateArcs(vol)
             }}
            >
             {generatingArcVolume === vol.order
             ? <Loading mini text={`AI 正在为第${vol.order}卷生成弧线结构…`} />
             : hasArcs
              ? `🔄 重新生成第${vol.order}卷弧线`
              : `🎲 为第${vol.order}卷生成弧线`}
            </button>
            {!hasArcs && nextVolumeToGenerate && nextVolumeToGenerate.order !== vol.order && (
             <p className="text-xs text-gray-400 dark:text-[#98989D]/60 mt-1 text-center">
              请先为第{nextVolumeToGenerate.order}卷生成弧线
             </p>
            )}
           </div>
          </div>
         )
        })}
       </div>
      </>
     )}
    </div>
   )}

   {/* ── 📖 本书简介区域（剧情大纲与书名之间） ──────────────── */}
   <div className="mt-8 pt-6 border-t-2 border-dashed border-indigo-200 dark:border-[#0A84FF]/[0.2]">
    <div className="flex items-center justify-between mb-3">
     <label className="block text-sm font-medium text-indigo-700 dark:text-[#64D2FF]">
      📖 本书简介（封底文案）
     </label>
     <button
      className="shrink-0 flex items-center gap-1.5 bg-indigo-600 text-white px-4 py-2 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm"
      disabled={descLoading || !world || characters.length === 0 || readOnly}
      onClick={handleGenerateDescription}
     >
      {descLoading ? (
       <Loading mini text="AI 生成本书简介中…" />
      ) : (
       <>
        <span>✨</span>
        AI 生成简介
       </>
      )}
     </button>
    </div>
    <p className="text-xs text-gray-500 dark:text-[#98989D] mb-2">
     AI 将基于世界观、风格、角色和剧情大纲，生成一段 150~300 字的封底文案风格的本书简介。
    </p>
    <Textarea
     rows={3}
     placeholder="点击「AI 生成简介」按钮，AI 将自动生成本书封底文案风格的简介…"
     value={book_description}
     onChange={(e) => setBookDescription(e.target.value)}
     disabled={descLoading}
     readOnly={readOnly}
    />
   </div>

   {/* 底部按钮 */}
   <div className="flex items-center justify-between mt-6">
    <div className="flex gap-3">
     <button
      className="border border-gray-300 dark:border-white/[0.1] text-gray-600 dark:text-white/70 px-5 py-2.5 rounded-lg font-medium hover:bg-gray-50 dark:hover:bg-white/[0.04] "
      onClick={onBack}
     >
      ← 返回
     </button>
     {canUnlock && (
      <button
       className="bg-green-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-green-700"
       onClick={handleConfirm}
      >
       🚀 确认，下一步
      </button>
     )}
    </div>

    {/* 🧹 清空本页输入：只清空手动补充剧情诉求 + 一键推演文本，不触碰已生成 plot */}
    {!readOnly && (
     <button
      type="button"
      onClick={() => {
       useGenerationStore.getState().clearCurrentStepData(3)
       setError('')
      }}
      className="flex items-center gap-1.5 px-4 py-2 text-sm text-gray-400 dark:text-[#98989D]/70 border border-gray-200 dark:border-white/[0.08] rounded-md hover:text-red-500 hover:border-red-200 dark:border-[#FF3B30]/[0.2] hover:bg-red-50 dark:hover:bg-[#FF3B30]/[0.08] transition-colors"
      title="清空当前页面的输入内容"
     >
      🧹 清空本页输入
     </button>
    )}
   </div>

  </div>
 )
}

/* ── 辅助编辑组件 ──────────────────── */

function EditableField({
 label,
 value,
 onChange,
 readOnly,
}: {
 label: string
 value: string
 onChange: (v: string) => void
 readOnly?: boolean
}) {
 return (
  <div>
   <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">{label}</label>
   <Input
    inputSize="sm"
    value={value}
    onChange={(e) => onChange(e.target.value)}
    readOnly={readOnly}
   />
  </div>
 )
}

function EditableArea({
 label,
 value,
 onChange,
 readOnly,
}: {
 label: string
 value: string
 onChange: (v: string) => void
 readOnly?: boolean
}) {
 return (
  <div>
   <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">{label}</label>
   <Textarea
    rows={2}
    value={value}
    onChange={(e) => onChange(e.target.value)}
    readOnly={readOnly}
   />
  </div>
 )
}

/* ── 点击编辑组件 ──────────────────── */

function ClickToEdit({
 value,
 onChange,
 readOnly,
 className = '',
 children,
}: {
 value: string
 onChange: (v: string) => void
 readOnly?: boolean
 className?: string
 children: React.ReactNode
}) {
 const [isEditing, setIsEditing] = useState(false)
 const [tempValue, setTempValue] = useState(value)

 const handleClick = () => {
  if (readOnly) return
  setTempValue(value)
  setIsEditing(true)
 }

 const handleConfirm = () => {
  onChange(tempValue)
  setIsEditing(false)
 }

 const handleCancel = () => {
  setTempValue(value)
  setIsEditing(false)
 }

 const handleKeyDown = (e: React.KeyboardEvent) => {
  if (e.key === 'Enter') {
   handleConfirm()
  } else if (e.key === 'Escape') {
   handleCancel()
  }
 }

 if (isEditing) {
  return (
   <Input
    inputSize="sm"
    value={tempValue}
    onChange={(e) => setTempValue(e.target.value)}
    onBlur={handleConfirm}
    onKeyDown={handleKeyDown}
    autoFocus
    className={className}
   />
  )
 }

 return (
  <span
   className={`${className} ${readOnly ? '' : 'cursor-pointer hover:bg-indigo-50 dark:hover:bg-[#0A84FF]/[0.08] rounded px-1 -mx-1 transition-colors'}`}
   onClick={handleClick}
   title={readOnly ? '' : '点击编辑'}
  >
   {children}
  </span>
 )
}

function ClickToEditArea({
 value,
 onChange,
 readOnly,
 className = '',
 children,
 rows = 2,
}: {
 value: string
 onChange: (v: string) => void
 readOnly?: boolean
 className?: string
 children: React.ReactNode
 rows?: number
}) {
 const [isEditing, setIsEditing] = useState(false)
 const [tempValue, setTempValue] = useState(value)

 const handleClick = () => {
  if (readOnly) return
  setTempValue(value)
  setIsEditing(true)
 }

 const handleConfirm = () => {
  onChange(tempValue)
  setIsEditing(false)
 }

 const handleCancel = () => {
  setTempValue(value)
  setIsEditing(false)
 }

 const handleKeyDown = (e: React.KeyboardEvent) => {
  if (e.key === 'Escape') {
   handleCancel()
  }
 }

 if (isEditing) {
  return (
   <Textarea
    rows={rows}
    value={tempValue}
    onChange={(e) => setTempValue(e.target.value)}
    onBlur={handleConfirm}
    onKeyDown={handleKeyDown}
    autoFocus
    className={className}
   />
  )
 }

 return (
  <p
   className={`${className} ${readOnly ? '' : 'cursor-pointer hover:bg-indigo-50 dark:hover:bg-[#0A84FF]/[0.08] rounded px-1 -mx-1 transition-colors'}`}
   onClick={handleClick}
   title={readOnly ? '' : '点击编辑'}
  >
   {children}
  </p>
 )
}
