import { useState, useMemo } from 'react'
import { generateWorld } from '../../services/api'
import { useGenerationStore } from '../../stores/generationStore'
import { useReadOnlyToast } from '../useReadOnlyToast'
import ReadOnlyBanner from '../ReadOnlyBanner'
import NovelTitleBanner from '../NovelTitleBanner'
import Loading from '../common/Loading'
import type { WorldSetting } from '../../types'


interface Props {
 onConfirm: () => void
 onBack?: () => void
}

/* ── 风格 → 图标 + 引导词映射 ──────────── */
const STYLE_GUIDE: Record<string, { emoji: string; placeholder: string }> = {
 '番茄无脑爽文': {
  emoji: '🍅',
  placeholder: '例：一位废材少年在宗门大比中意外觉醒太古血脉，从此踏上一路碾压、逆天改命的爽文之路…',
 },
 '起点硬核玄幻': {
  emoji: '⚔️',
  placeholder: '例：一个以「灵气」为根基的浩瀚修仙世界，万族林立、宗门争霸，古老的禁忌埋藏在九天之上…',
 },
 '脑洞无限流': {
  emoji: '🧠',
  placeholder: '例：全球突然被拉入一个名为「深渊游戏」的死亡副本世界，每个副本都有致命的规则和诡异的怪物…',
 },
 '男频网文': {
  emoji: '📚',
  placeholder: '例：废柴主角偶得奇遇，从此一飞冲天，在玄幻/都市/科幻世界中不断打脸升级…',
 },
 '女频言情': {
  emoji: '💕',
  placeholder: '例：她本是丞相嫡女，一朝家道中落，却在命运的纠葛中与宿命之人展开一段虐恋情深…',
 },
 '日系轻小说': {
  emoji: '🎌',
  placeholder: '例：平凡的高中生某天突然收到了异世界的召唤，在这个剑与魔法的奇幻世界里开始了冒险…',
 },
 '无限流': {
  emoji: '🌀',
  placeholder: '例：一个个与世隔绝的致命副本不断出现，主角必须在极端规则下用智慧求生并破局而出…',
 },
 '悬疑惊悚': {
  emoji: '🔍',
  placeholder: '例：一座与世隔绝的古镇流传着诡异的传说，每一个深夜都有不可名状的恐怖在暗中窥伺…',
 },
 '史诗奇幻': {
  emoji: '🐉',
  placeholder: '例：一个被古老的龙族与诸神遗弃的大陆，濒临灭亡的王国需要一位天命之人重新点燃希望之火…',
 },
 '通用': {
  emoji: '🌐',
  placeholder: '例：由你自己定义的世界——请描述任何你想要的设定、世界观或故事背景…',
 },
}

/* ── 获取默认引导词 ────────────────────── */
function getGenreGuide(genre: string): { emoji: string; placeholder: string } {
 return STYLE_GUIDE[genre] ?? {
  emoji: '🌍',
  placeholder: '例：一个由元素精灵守护的奇幻大陆，古老的预言预示着黑暗时代的降临…',
 }
}

export default function WorldStep({ onConfirm, onBack }: Props) {
 const { world, style, isGenerating, world_description, setWorld, setGenerating, updateWorld, setWorldDescription, male_lead_name, female_lead_name, world_style_hint, setWorldStyleHint, setNovelTitle, isNavigatedBack } = useGenerationStore()

 /* ── 只读模式：顶栏穿梭回看 ──────────── */
 const readOnly = isNavigatedBack

 /* ── 只读 Toast 拦截 ───────────────────── */
 const { readOnlyCaptureHandler, ToastContainer } = useReadOnlyToast()

 const [error, setError] = useState('')


 /* ── 根据已选风格动态计算图标 & 引导词 ── */
 const genreName = style?.genre ?? ''
 const genreGuide = useMemo(() => getGenreGuide(genreName), [genreName])

 /* ── 风格详情折叠面板状态（默认关闭） ──── */
 const [showStyleDetail, setShowStyleDetail] = useState(false)


 const handleGenerate = async () => {
  if (!world_description.trim()) return
  setError('')
  setGenerating(true)
  try {
   const result = await generateWorld(world_description.trim(), world_style_hint.trim(), style ?? undefined)
   setWorld(result)
   // 同步书名到顶层 Store（供后续页面横幅显示）
   if (result.novel_title) {
    setNovelTitle(result.novel_title)
   }
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '生成失败')
  } finally {
   setGenerating(false)
  }
 }

 const handleChange = (
  key: keyof WorldSetting,
  value: WorldSetting[keyof WorldSetting],
 ) => {
  updateWorld(key, value)
  // 同步书名字段到全局 novel_title 状态
  if (key === 'novel_title' && typeof value === 'string') {
   setNovelTitle(value)
  }
 }

 return (
  <div
   className="max-w-3xl mx-auto"
   onClickCapture={(e) => readOnlyCaptureHandler(readOnly, e)}
  >
   {/* ── 只读 Alert ──────────────────────────────── */}
   <ReadOnlyBanner />

   {/* ── 书名横幅（同步自 NovelTitleBanner 修改） ── */}
   <NovelTitleBanner />

   {/* ── 只读 Toast 容器 ─────────────────────────── */}
   <ToastContainer />

   {/* ── 顶部：风格大标签 ──────────────────────── */}

   {genreName && (
    <div className="mb-6 bg-gradient-to-r from-indigo-50 to-purple-50 dark:from-[#0A84FF]/[0.08] dark:to-[#AF52DE]/[0.06] border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-2xl p-4">
     <div className="flex items-center gap-4">
      <span className="text-5xl">{genreGuide.emoji}</span>
      <div className="flex-1 min-w-0">
       <p className="text-xs text-indigo-400 dark:text-[#64D2FF]/60 font-medium mb-0.5">已选风格</p>
       <h2 className="text-xl font-bold text-indigo-800 dark:text-[#64D2FF] truncate">
        {genreName}
       </h2>
       {style?.custom_style_input && (
        <p className="text-xs text-indigo-500 dark:text-[#64D2FF]/50 mt-1 truncate">
         ✏️ 自定义微调：{style.custom_style_input.slice(0, 80)}…
        </p>
       )}
      </div>
     </div>
    </div>
   )}

   {/* ── 📋 风格详情折叠面板 ────────────────────── */}
   {genreName && style && (style.style_prompt || style.custom_style_input || style.analysis.writing_style) && (
    <div className="mb-5 border border-indigo-100 dark:border-[#0A84FF]/[0.15] rounded-xl overflow-hidden">
     <button
      type="button"
      onClick={() => setShowStyleDetail(!showStyleDetail)}
      className="w-full flex items-center justify-between px-4 py-2.5 bg-indigo-50 dark:bg-[#0A84FF]/[0.08] hover:bg-indigo-100 dark:hover:bg-[#0A84FF]/[0.12] transition-colors rounded-t-lg"
     >
      <div className="flex items-center gap-2">
       <span>📋</span>
       <span className="text-sm font-medium text-indigo-700 dark:text-[#64D2FF]">风格详情</span>
       <span className="text-xs text-indigo-400 dark:text-[#64D2FF]/60 font-normal">
        {style.style_prompt?.length ? `共 ${style.style_prompt.length} 字` : ''}
       </span>

      </div>
      <svg
       className={`w-4 h-4 text-indigo-400 transition-transform duration-200 ${
        showStyleDetail ? 'rotate-180' : ''
       }`}
       fill="none" stroke="currentColor" viewBox="0 0 24 24"
      >
       <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
      </svg>
     </button>

     {showStyleDetail && (
      <div className="p-4 border-t border-indigo-100 dark:border-[#0A84FF]/[0.15] space-y-3 bg-white dark:bg-[#2C2C2E] animate-fadeIn">
       {/* 爆款风格指令 / 核心风格底座 */}
       {style.style_prompt && (
        <div>
         <p className="text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
          {style.genre === '通用' ? '🎯 核心风格底座' : '🔥 爆款风格指令'}
         </p>
         <div className="text-xs text-gray-600 dark:text-white/70 font-mono bg-gray-50 dark:bg-white/[0.04] rounded-lg p-3 border border-gray-100 dark:border-white/[0.06] whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto">
          {style.style_prompt}
         </div>
        </div>
       )}

       {/* 自定义微调 */}
       {style.custom_style_input && (
        <div>
         <p className="text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">✏️ 自定义风格微调</p>
         <div className="text-xs text-gray-600 dark:text-white/70 bg-amber-50 dark:bg-[#FF9500]/[0.08] rounded-lg p-3 border border-amber-100 whitespace-pre-wrap leading-relaxed max-h-32 overflow-y-auto">
          {style.custom_style_input}
         </div>
        </div>
       )}

       {/* 分析结果 */}
       {(style.analysis.writing_style || style.analysis.pacing || style.analysis.characteristics) && (
        <div>
         <p className="text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">🔍 AI 风格分析</p>
         <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          {style.analysis.writing_style && (
           <div className="text-xs text-gray-600 dark:text-white/70 bg-blue-50 dark:bg-[#0A84FF]/[0.08] rounded-lg p-2.5 border border-blue-100">
            <span className="font-medium text-blue-700">文风</span>
            <p className="mt-0.5 text-gray-500 dark:text-[#98989D]">{style.analysis.writing_style}</p>
           </div>
          )}
          {style.analysis.pacing && (
           <div className="text-xs text-gray-600 dark:text-white/70 bg-green-50 dark:bg-[#34C759]/[0.08] rounded-lg p-2.5 border border-green-100">
            <span className="font-medium text-green-700">节奏</span>
            <p className="mt-0.5 text-gray-500 dark:text-[#98989D]">{style.analysis.pacing}</p>
           </div>
          )}
          {style.analysis.characteristics && (
           <div className="text-xs text-gray-600 dark:text-white/70 bg-purple-50 dark:bg-[#AF52DE]/[0.08] rounded-lg p-2.5 border border-purple-100">
            <span className="font-medium text-purple-700">行文特点</span>
            <p className="mt-0.5 text-gray-500 dark:text-[#98989D]">{style.analysis.characteristics}</p>
           </div>
          )}
         </div>
        </div>
       )}
      </div>
     )}
    </div>
   )}

   {/* 表单 */}
   <div className="space-y-3 mb-6">
    <div>
     <label className="block text-sm font-medium text-gray-700 dark:text-white/80 mb-1">
      世界描述 <span className="text-red-500">*</span>
     </label>
     <textarea
      className="w-full border border-gray-300 dark:border-white/[0.1] rounded-lg p-3 bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none"
      rows={3}
      placeholder={genreGuide.placeholder}
      value={world_description}
      onChange={(e) => setWorldDescription(e.target.value)}
      readOnly={readOnly}
     />
    </div>
    <div>
     <label className="block text-sm font-medium text-gray-700 dark:text-white/80 mb-1">
      风格补充
     </label>
     <input
      className="w-full border border-gray-300 dark:border-white/[0.1] rounded-lg p-2.5 bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none"
      placeholder="补充额外的风格要求，如：西方奇幻 + 东方玄幻混搭、克苏鲁元素…"
      value={world_style_hint}
      onChange={(e) => setWorldStyleHint(e.target.value)}
      readOnly={readOnly}
     />
    </div>
   </div>

   {/* ── 🧑 自定义主角名字 ──────────────── */}
   <div className="mb-6 p-4 border border-gray-200 dark:border-white/[0.08] rounded-lg bg-gray-50 dark:bg-white/[0.04] /50">
    <h3 className="text-sm font-semibold text-gray-700 dark:text-white/80 mb-3 flex items-center gap-1.5">
     <span>🧑</span> 主角设定（可选）
    </h3>
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       自定义男主名字（可选）
      </label>
      <input
       className="w-full border border-gray-300 dark:border-white/[0.1] rounded-lg p-2.5 bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none text-sm"
       placeholder="例如：林尘、叶凡"
       value={male_lead_name ?? ''}
       onChange={(e) =>
        useGenerationStore.setState({
         male_lead_name: e.target.value || null,
         generationConfig: {
          ...useGenerationStore.getState().generationConfig,
          male_lead_name: e.target.value || null,
         },
        })
       }
      />
     </div>
     <div>
      <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-1">
       自定义女主名字（可选）
      </label>
      <input
       className="w-full border border-gray-300 dark:border-white/[0.1] rounded-lg p-2.5 bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none text-sm"
       placeholder="例如：苏沐雪、姜月瑶"
       value={female_lead_name ?? ''}
       onChange={(e) =>
        useGenerationStore.setState({
         female_lead_name: e.target.value || null,
         generationConfig: {
          ...useGenerationStore.getState().generationConfig,
          female_lead_name: e.target.value || null,
         },
        })
       }
      />
     </div>
    </div>
    <p className="text-gray-400 dark:text-[#98989D]/70 text-xs mt-2">
     若不填写，将由 AI 根据世界观自动生成
    </p>
   </div>

   <button
    className="bg-indigo-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
    disabled={!world_description.trim() || isGenerating || readOnly}
    onClick={handleGenerate}
   >
    {isGenerating ? <Loading mini text="正在生成中…" /> : '🚀 生成世界观'}
   </button>

   {error && <p className="text-red-500 text-sm mt-2">{error}</p>}

   {/* 结果展示 — 可编辑 */}
   {world && <WorldEditor world={world} onChange={handleChange} />}

   {/* 底部按钮 */}
   <div className="flex items-center justify-between mt-6">
    <div className="flex gap-3">
     {onBack && (
      <button
       className="border border-gray-300 dark:border-white/[0.1] text-gray-600 dark:text-white/70 px-5 py-2.5 rounded-lg font-medium hover:bg-gray-50 dark:hover:bg-white/[0.04] "
       onClick={onBack}
      >
       ← 返回
      </button>
     )}
     {world && (
      <button
       className="bg-green-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-green-700"
       onClick={onConfirm}
      >
       ✓ 确认，进入下一步
      </button>
     )}
    </div>

    {/* 🧹 清空本页输入：只清空世界描述输入框、风格补充、主角名字，不触碰已生成世界观 */}
    {!readOnly && (
     <button
      type="button"
      onClick={() => {
       useGenerationStore.getState().clearCurrentStepData(1)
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

function WorldEditor({
 world,
 onChange,
}: {
 world: WorldSetting
 onChange: (key: keyof WorldSetting, value: WorldSetting[keyof WorldSetting]) => void
}) {
 return (
  <div className="mt-6 border border-gray-200 dark:border-white/[0.08] rounded-lg p-4 bg-gray-50 dark:bg-white/[0.04] space-y-3">
   <h3 className="font-semibold text-lg mb-2">✏️ 编辑世界观</h3>

   <EditableField label="📖 书名" value={world.novel_title} onChange={(v) => onChange('novel_title', v)} />
   <EditableField label="世界名称" value={world.name} onChange={(v) => onChange('name', v)} />
   <EditableArea
    label="核心规则"
    value={world.core_rules}
    onChange={(v) => onChange('core_rules', v)}
   />
   <EditableArea
    label="历史背景"
    value={world.historical_background}
    onChange={(v) => onChange('historical_background', v)}
   />
   <EditableTags
    label="力量体系"
    values={world.power_system}
    onChange={(v) => onChange('power_system', v)}
   />
   <EditableTags
    label="地理环境"
    values={world.geography}
    onChange={(v) => onChange('geography', v)}
   />
   <EditableField
    label="科技水平"
    value={world.technological_level ?? ''}
    onChange={(v) => onChange('technological_level', v || null)}
   />
   <EditableTags
    label="文化特征"
    values={world.cultural_features}
    onChange={(v) => onChange('cultural_features', v)}
   />
   <EditableField
    label="世界基调"
    value={world.world_tone ?? ''}
    onChange={(v) => onChange('world_tone', v || null)}
   />
  </div>
 )
}

/* ── 小型辅助编辑组件 ─────────────────── */

function EditableField({
 label,
 value,
 onChange,
}: {
 label: string
 value: string
 onChange: (v: string) => void
}) {
 return (
  <div>
   <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">{label}</label>
   <input
    className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none"
    value={value}
    onChange={(e) => onChange(e.target.value)}
   />
  </div>
 )
}

function EditableArea({
 label,
 value,
 onChange,
}: {
 label: string
 value: string
 onChange: (v: string) => void
}) {
 return (
  <div>
   <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">{label}</label>
   <textarea
    className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none"
    rows={2}
    value={value}
    onChange={(e) => onChange(e.target.value)}
   />
  </div>
 )
}

function EditableTags({
 label,
 values,
 onChange,
}: {
 label: string
 values: string[]
 onChange: (v: string[]) => void
}) {
 const [text, setText] = useState(values.join('、'))

 const handleBlur = () => {
  onChange(text.split(/[、,，]/).map((s) => s.trim()).filter(Boolean))
 }

 return (
  <div>
   <label className="block text-xs font-medium text-gray-500 dark:text-[#98989D] mb-0.5">
    {label}
    <span className="text-gray-400 dark:text-[#98989D]/70 font-normal">（用顿号或逗号分隔）</span>
   </label>
   <input
    className="w-full border border-gray-300 dark:border-white/[0.1] rounded px-2 py-1 text-sm bg-black/[0.02] dark:bg-[#1C1C1E] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] focus:ring-2 focus:ring-indigo-400 focus:outline-none"
    value={text}
    onChange={(e) => setText(e.target.value)}
    onBlur={handleBlur}
   />
  </div>
 )
}
