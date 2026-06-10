/* ──────────────────────────────────────────────
  CharacterStep — 智能主角初始化 + 可编辑网格卡片 + 动态配角追加
  ────────────────────────────────────────────── */

import { useState, useEffect } from 'react'
import { generateBatchCharacters, generateCharacter, generateExtraCharacter, preseedRegistries } from '../../services/api'
import { useGenerationStore } from '../../stores/generationStore'
import { useReadOnlyToast } from '../useReadOnlyToast'
import ReadOnlyBanner from '../ReadOnlyBanner'
import Loading from '../common/Loading'
import type { Character } from '../../types'
import NovelTitleBanner from '../NovelTitleBanner'
import { safeParseJson, looksLikeJsonBlob, stripJsonMarkers } from '../../utils/safeParseJson'
import { Input } from '../ui/input'
import { Textarea } from '../ui/textarea'

/* ── 强力角色数据清洗 ─────────────────────────
  核心原则：
  1. 先尝试将整个原始字段当作 JSON 对象/数组解析（因为后端偶尔直接把 LLM
   原始文本塞进 background_story / motivation 等字段）
  2. 如果解析成功，用解构字段一一赋值给对应的输入框
  3. 如果解析失败（返回 null），绝不把原始字符串倒进 Textarea——
   而是将字段置空，并统一在页面上报错提示用户重新生成
  ───────────────────────────────────────────── */
function sanitizeCharacter(raw: Character): Character {
 // ── 第 1 步：清洗所有字符串字段中的 ```json / ``` 标记 ──
 const name = stripJsonMarkers(raw.name) ?? raw.name
 const gender = stripJsonMarkers(raw.gender) ?? raw.gender
 const occupation = stripJsonMarkers(raw.occupation) ?? raw.occupation
 const background_story = stripJsonMarkers(raw.background_story) ?? raw.background_story
 const appearance = stripJsonMarkers(raw.appearance) ?? raw.appearance
 const motivation = stripJsonMarkers(raw.motivation) ?? raw.motivation
 const faction = stripJsonMarkers(raw.faction) ?? raw.faction

 const cleanArr = (a: string[] | null | undefined): string[] => {
  if (!Array.isArray(a)) return []
  return a.map((s) => stripJsonMarkers(s) ?? '').filter(Boolean)
 }

 let cleanPersonality = cleanArr(raw.personality)
 let cleanAbilities = cleanArr(raw.abilities)

 // ── 第 2 步：检查关键字段中是否嵌入了整坨未解析的 JSON ──
 //  关注 background_story 和 motivation，因为它们是高频污染字段
 const dirtyFields = [
  { value: background_story, key: 'background_story' as const },
  { value: motivation, key: 'motivation' as const },
  { value: occupation, key: 'occupation' as const },
  { value: name, key: 'name' as const },
 ]

 let parsedName = name
 let parsedGender = gender
 let parsedOccupation = occupation
 let parsedPersonality = cleanPersonality
 let parsedAbilities = cleanAbilities
 let parsedBackground = background_story
 let parsedAppearance = appearance
 let parsedMotivation = motivation
 let parsedFaction = faction
 let parsedAge = raw.age

 for (const { value: fieldVal, key } of dirtyFields) {
  if (!looksLikeJsonBlob(fieldVal)) continue

  // 尝试用强力提取解析 JSON
  const parsed = safeParseJson<Record<string, unknown>>(fieldVal!)
  if (!parsed || typeof parsed !== 'object') continue

  // 解析成功！用解构字段覆盖对应属性
  if (parsed.name && typeof parsed.name === 'string') parsedName = parsed.name
  if (parsed.age != null) parsedAge = Number(parsed.age)
  if (parsed.gender && typeof parsed.gender === 'string') parsedGender = parsed.gender
  if (parsed.occupation && typeof parsed.occupation === 'string') parsedOccupation = parsed.occupation
  if (Array.isArray(parsed.personality)) parsedPersonality = parsed.personality.map(String)
  if (Array.isArray(parsed.abilities)) parsedAbilities = parsed.abilities.map(String)
  if (parsed.background_story && typeof parsed.background_story === 'string') parsedBackground = parsed.background_story
  if (parsed.appearance && typeof parsed.appearance === 'string') parsedAppearance = parsed.appearance
  if (parsed.motivation && typeof parsed.motivation === 'string') parsedMotivation = parsed.motivation
  if (parsed.faction && typeof parsed.faction === 'string') parsedFaction = parsed.faction

  // 如果当前字段的值经过 JSON 解构后被提取走了，就不再保留原始脏文本
  // 例如：background_story = "```json{\"name\":\"张三\"}```"
  // 解构后 name 被提取，但 background_story 不应该还是那坨 JSON 文本
  if (key === 'background_story' && parsed.background_story) {
   parsedBackground = String(parsed.background_story)
  } else if (key === 'motivation' && parsed.motivation) {
   parsedMotivation = String(parsed.motivation)
  }
 }

 // ── 第 3 步：最终兜底——如果某字段仍然是 JSON blob 形态（说明解析失败），
 //  绝对不能让它进入输入框！置为 null 并标记后续报错 ──
 const finalName = looksLikeJsonBlob(parsedName) ? null : parsedName
 const finalGender = looksLikeJsonBlob(parsedGender) ? null : parsedGender
 const finalOccupation = looksLikeJsonBlob(parsedOccupation) ? null : parsedOccupation
 const finalBackground = looksLikeJsonBlob(parsedBackground) ? null : parsedBackground
 const finalAppearance = looksLikeJsonBlob(parsedAppearance) ? null : parsedAppearance
 const finalMotivation = looksLikeJsonBlob(parsedMotivation) ? null : parsedMotivation
 const finalFaction = looksLikeJsonBlob(parsedFaction) ? null : parsedFaction

 return {
  id: raw.id,
  world_id: raw.world_id,
  name: finalName ?? '',
  age: parsedAge,
  gender: finalGender,
  occupation: finalOccupation,
  personality: parsedPersonality,
  abilities: parsedAbilities,
  background_story: finalBackground ?? '',
  appearance: finalAppearance,
  motivation: finalMotivation,
  faction: finalFaction,
  status: raw.status,
  first_appearance_chapter: raw.first_appearance_chapter ?? null,
  first_appearance_reason: raw.first_appearance_reason ?? null,
  version: raw.version,
  created_at: raw.created_at,
  updated_at: raw.updated_at,
 }
}


interface Props {
 onConfirm: () => void
 onBack: () => void
}

export default function CharacterStep({ onConfirm, onBack }: Props) {
 const {
  world,
  characters,
  style,
  plot,
  isGenerating,
  male_lead_name,
  female_lead_name,
  setCharacters,
  setGenerating,
  updateCharacter,
  removeCharacter,
  addCharacter,
  character_extra_hint,
  setCharacterExtraHint,
  isNavigatedBack,
 } = useGenerationStore()

 /* ── 只读模式：顶栏穿梭回看 ──────────── */
 const readOnly = isNavigatedBack

 /* ── 只读 Toast 拦截 ───────────────────── */
 const { readOnlyCaptureHandler, ToastContainer } = useReadOnlyToast()

 const [error, setError] = useState('')
 const [parseErrors, setParseErrors] = useState<string[]>([])

 /* ── 配角追加状态 ────────────────────────── */
 const [extraLoading, setExtraLoading] = useState(false)
 const [extraError, setExtraError] = useState('')

 /* ── 局部重新构思状态：记录正在reroll的角色index ── */
 const [rerollingMap, setRerollingMap] = useState<Record<number, boolean>>({})

 /* ── 总字数计算：所有角色的背景+外貌+动机 ── */
 const CHAR_BUDGET = 5000
 const totalCharCount = characters.reduce((sum, ch) => {
  return sum + (ch.background_story?.length || 0) + (ch.appearance?.length || 0) + (ch.motivation?.length || 0)
 }, 0)
 const overBudget = totalCharCount > CHAR_BUDGET

 /* ── 组装 Payload：从 Store 捞男主/女主名字 ── */
 const assembleNames = (): string[] => {
  const names: string[] = []
  if (male_lead_name?.trim()) names.push(male_lead_name.trim())
  if (female_lead_name?.trim()) names.push(female_lead_name.trim())
  return names
 }

 const handleGenerate = async () => {
  if (!world) return
  setError('')
  setParseErrors([])
  setGenerating(true)
  try {
   const names = assembleNames()
   const result = await generateBatchCharacters(
    world, names, style ?? undefined,
    plot ?? undefined,
    characters.length > 0 ? characters : undefined,
   )
   const sanitized = result.map(sanitizeCharacter)

   // 检查是否有字段被置空（说明解析失败）
   const failures: string[] = []
   sanitized.forEach((ch, i) => {
    const name = ch.name || `角色 #${i + 1}`
    if (!ch.background_story) failures.push(`${name}·背景故事`)
    if (ch.motivation === null) failures.push(`${name}·核心动机`)
    if (ch.occupation === null) failures.push(`${name}·职业/身份`)
    if (!ch.name) failures.push(`角色 #${i + 1}·姓名`)
   })
   if (failures.length > 0) {
    setParseErrors(failures)
   }

   setCharacters(sanitized)

   // Registry 冷启动：预填充关系数据
   try {
    const plot = useGenerationStore.getState().plot
    await preseedRegistries(sanitized, plot)
   } catch {
    // 预填充失败不影响主流程
   }
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '批量生成角色失败')
  } finally {
   setGenerating(false)
  }
 }

 const handleCharChange = (index: number, key: keyof Character, value: Character[keyof Character]) => {
  updateCharacter(index, key, value)
 }

 /* ── 局部重新构思 ──────────────────────────── */
 const handleRerollCharacter = async (index: number) => {
  if (!world || !characters[index]) return
  setRerollingMap((prev) => ({ ...prev, [index]: true }))
  setParseErrors([])
  try {
   const oldChar = characters[index]
   const genderHint = oldChar.gender ? `性别：${oldChar.gender}` : ''
   const typeHint = oldChar.occupation ? `身份：${oldChar.occupation}` : ''
   const hint = [genderHint, typeHint].filter(Boolean).join('，') || `角色 ${oldChar.name}`
   const result = sanitizeCharacter(await generateCharacter(
    world, hint, style ?? undefined,
    plot ?? undefined,
    characters.length > 0 ? characters : undefined,
   ))
   // preserve the original id so the card key stays stable
   updateCharacter(index, 'name', result.name)
   updateCharacter(index, 'age', result.age)
   updateCharacter(index, 'gender', result.gender)
   updateCharacter(index, 'personality', result.personality)
   updateCharacter(index, 'occupation', result.occupation)
   updateCharacter(index, 'abilities', result.abilities)
   updateCharacter(index, 'background_story', result.background_story)
   updateCharacter(index, 'appearance', result.appearance)
   updateCharacter(index, 'motivation', result.motivation)
   updateCharacter(index, 'faction', result.faction)
   updateCharacter(index, 'status', result.status)
   updateCharacter(index, 'first_appearance_chapter', result.first_appearance_chapter)
   updateCharacter(index, 'first_appearance_reason', result.first_appearance_reason)

   // reroll 后检查解析失败
   const failures: string[] = []
   if (!result.background_story) failures.push(`${result.name || `角色 #${index + 1}`}·背景故事`)
   if (result.motivation === null) failures.push(`${result.name || `角色 #${index + 1}`}·核心动机`)
   if (result.occupation === null) failures.push(`${result.name || `角色 #${index + 1}`}·职业/身份`)
   if (!result.name) failures.push(`角色 #${index + 1}·姓名`)
   if (failures.length > 0) setParseErrors(failures)
  } catch (e: unknown) {
   setError(e instanceof Error ? e.message : '重新构思角色失败')
  } finally {
   setRerollingMap((prev) => ({ ...prev, [index]: false }))
  }
 }

 /* ── 追加配角 ──────────────────────────── */
 const handleGenerateExtra = async () => {
  if (!character_extra_hint.trim() || !world) return
  setExtraError('')
  setParseErrors([])
  setExtraLoading(true)
  try {
   const result = sanitizeCharacter(await generateExtraCharacter(
    world, character_extra_hint.trim(), style ?? undefined,
    plot ?? undefined,
    characters.length > 0 ? characters : undefined,
   ))
   addCharacter(result)
   setCharacterExtraHint('')

   // 检查配角解析失败
   const failures: string[] = []
   const name = result.name || '新追加配角'
   if (!result.background_story) failures.push(`${name}·背景故事`)
   if (result.motivation === null) failures.push(`${name}·核心动机`)
   if (result.occupation === null) failures.push(`${name}·职业/身份`)
   if (!result.name) failures.push('新追加配角·姓名')
   if (failures.length > 0) setParseErrors(failures)

  } catch (e: unknown) {
   setExtraError(e instanceof Error ? e.message : '追加配角失败')
  } finally {
   setExtraLoading(false)
  }
 }

 const canConfirm = characters.length > 0

 return (
  <div
   className="max-w-5xl mx-auto"
   onClickCapture={(e) => readOnlyCaptureHandler(readOnly, e)}
  >
   {/* ── 只读 Alert ──────────────────────────────── */}
   <ReadOnlyBanner />

   {/* ── 只读 Toast 容器 ─────────────────────────── */}
   <ToastContainer />

   {/* ── 顶部标题 ────────────────────────────── */}
   <NovelTitleBanner />
   <div className="mb-6">
    <h2 className="text-xl font-bold flex items-center gap-2 text-gray-800 dark:text-white">
     <span>🧙</span> 核心角色生成
    </h2>
    {world && (
     <p className="text-sm text-gray-500 dark:text-[#98989D] mt-1">
      当前世界：<span className="font-medium text-gray-700 dark:text-white/80">{world.name}</span>
     </p>
    )}
   </div>

   {/* ── 主角名字预览提示条 ──────────────────── */}
   {(male_lead_name || female_lead_name) && (
    <div className="mb-5 p-3 bg-indigo-50 dark:bg-[#0A84FF]/[0.08] border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-xl flex items-center gap-2 text-sm text-indigo-700">
     <span>📋</span>
     <span>
      已读取上一页主角设定：
      {male_lead_name && <span className="font-semibold ml-1">男主「{male_lead_name}」</span>}
      {female_lead_name && <span className="font-semibold ml-1">女主「{female_lead_name}」</span>}
      ，将作为名字约束传给 AI。
     </span>
    </div>
   )}

   {/* ── 解析失败警告横幅 ────────────────────── */}
   {parseErrors.length > 0 && (
    <div className="mb-4 flex items-start gap-2 text-amber-700 text-sm bg-amber-50 dark:bg-[#FF9500]/[0.08] border border-amber-200 dark:border-[#FF9500]/[0.2] rounded-lg px-4 py-3">
     <svg className="w-5 h-5 shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
      <path fillRule="evenodd" d="M8.257 3.099c.765-1.36 2.722-1.36 3.486 0l5.58 9.92c.75 1.334-.213 2.98-1.742 2.98H4.42c-1.53 0-2.493-1.646-1.743-2.98l5.58-9.92zM11 13a1 1 0 11-2 0 1 1 0 012 0zm-1-8a1 1 0 00-1 1v3a1 1 0 002 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
     </svg>
     <div>
      <p className="font-semibold mb-1">⚠️ 部分字段解析失败，已清空显示</p>
      <p className="text-amber-600">
       以下字段因 AI 返回格式异常已被安全置空：
       <span className="font-medium ml-1">{parseErrors.join('、')}</span>
      </p>
      <p className="text-amber-500 mt-1">
       建议点击「🎲 重新构思该角色」按钮让 AI 重新生成，或直接手动编辑输入框。
      </p>
     </div>
    </div>
   )}

   {/* ── 生成按钮 ────────────────────────────── */}
   <button
    className="w-full mb-6 bg-gradient-to-r from-indigo-600 to-purple-600 text-white px-6 py-3 rounded-xl font-semibold hover:from-indigo-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md shadow-indigo-200 flex items-center justify-center gap-2"
    disabled={!world || isGenerating || readOnly}
    onClick={handleGenerate}
   >
    {isGenerating ? (
     <Loading mini text="灵感沙漏倒流中，AI 正在构思核心角色…" />
    ) : characters.length > 0 ? (
     '🔄 重新生成核心角色'
    ) : (
     '🚀 生成核心角色'
    )}
   </button>

   {error && (
    <div className="mb-4 flex items-center gap-2 text-red-500 text-sm bg-red-50 dark:bg-[#FF3B30]/[0.08] border border-red-100 rounded-lg px-4 py-2.5">
     <svg className="w-4 h-4 shrink-0" fill="currentColor" viewBox="0 0 20 20">
      <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
     </svg>
     {error}
    </div>
   )}

   {/* ── 角色网格卡片阵列 ──────────────────── */}
   {characters.length > 0 && (
    <div className="mb-8">
     <div className="flex items-center justify-between mb-4">
      <h3 className="text-base font-semibold text-gray-700 dark:text-white/80 flex items-center gap-1.5">
       <span>📇</span> 角色列表
       <span className="text-xs bg-indigo-100 text-indigo-600 font-medium px-2 py-0.5 rounded-full">
        {characters.length} 位
       </span>
      </h3>
      <p className="text-xs text-gray-400 dark:text-[#98989D]/70">点击字段可直接编辑</p>
     </div>
     {/* ── 推演截断提示（仅超限时显示） ──────── */}
     {overBudget && (
      <div className="mb-4 px-3 py-2 bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-700/30 rounded-lg text-[11px] text-amber-700 dark:text-amber-400/80 leading-relaxed">
       ⚠️ 角色信息已超出 5000 字符预算（当前 {totalCharCount} 字）。
       超出后将启动截断：<span className="font-medium">背景故事 300 字</span>、
       <span className="font-medium">外貌 100 字</span>、
       <span className="font-medium">核心动机 200 字</span>，
       超出部分不会发送给 AI。请精简描述以获得最佳推演效果。
      </div>
     )}
     <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
      {characters.map((ch, i) => (
       <CharacterCard
        key={ch.id}
        index={i}
        character={ch}
        onChange={handleCharChange}
        onRemove={removeCharacter}
        onReroll={handleRerollCharacter}
        isRerolling={!!rerollingMap[i]}
        readOnly={readOnly}
        showLimits={overBudget}
       />
      ))}
     </div>
    </div>
   )}

   {/* ── ═══ 动态配角追加控制台 ═══ ──────────── */}
   {characters.length > 0 && (
    <div className="mb-6 p-5 border-2 border-dashed border-amber-200 dark:border-[#FF9500]/[0.2] rounded-2xl bg-amber-50 dark:bg-[#FF9500]/10">
     <h3 className="text-sm font-semibold text-amber-800 flex items-center gap-1.5 mb-3">
      <span>➕</span> 临时追加配角 / 强敌反派
     </h3>
     <div className="flex gap-3">
      <Input
       placeholder="例如：王铁柱，一个在末世倒卖军火的独眼龙，性格贪婪但极其讲义气"
       value={character_extra_hint}
       onChange={(e) => {
        setCharacterExtraHint(e.target.value)
        setExtraError('')
       }}
       onKeyDown={(e) => e.key === 'Enter' && handleGenerateExtra()}
      />
      <button
       className="bg-amber-500 text-white px-5 py-2.5 rounded-xl font-medium hover:bg-amber-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all whitespace-nowrap flex items-center gap-1.5 shadow-sm"
       disabled={!character_extra_hint.trim() || extraLoading || isGenerating || readOnly}
       onClick={handleGenerateExtra}
      >
       {extraLoading ? (
        <Loading mini text="追加中…" />
       ) : (
        '➕ 追加角色'
       )}
      </button>
     </div>
     {extraError && (
      <p className="mt-2 text-xs text-red-500 flex items-center gap-1">
       <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
        <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clipRule="evenodd" />
       </svg>
       {extraError}
      </p>
     )}
    </div>
   )}

   {/* ── 底部按钮 ────────────────────────────── */}
   <div className="flex items-center justify-between">
    <div className="flex gap-3">
     <button
      className="border border-gray-300 dark:border-white/[0.1] text-gray-600 dark:text-white/70 px-5 py-2.5 rounded-lg font-medium hover:bg-gray-50 dark:hover:bg-white/[0.04] transition-colors"
      onClick={onBack}
     >
      ← 返回
     </button>
     {canConfirm && (
      <button
       className="bg-green-600 text-white px-6 py-2.5 rounded-lg font-medium hover:bg-green-700 transition-colors shadow-sm"
       onClick={onConfirm}
      >
       ✓ 确认，进入下一步
      </button>
     )}
    </div>

    {/* 🧹 清空本页输入：只清空配角追加输入框 + 字符缓存，不触碰已生成角色列表 */}
    {!readOnly && (
     <button
      type="button"
      onClick={() => {
       useGenerationStore.getState().clearCurrentStepData(2)
       setExtraError('')
       setParseErrors([])
      }}
      className="flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-gray-500 dark:text-[#98989D] bg-white dark:bg-[#2C2C2E] border-black/[0.12] dark:border-white/[0.06] border border-gray-200 dark:border-white/[0.08] rounded-xl hover:text-red-500 hover:border-red-200 dark:border-[#FF3B30]/[0.2] hover:bg-red-50 dark:hover:bg-[#FF3B30]/[0.08] transition-all duration-200 shadow-sm"
      title="清空当前页面的输入内容（仅清空配角追加输入框，不影响已生成角色）"
     >
      <span className="text-base leading-none">🧹</span>
      <span>清空本页输入</span>
     </button>
    )}
   </div>
  </div>
 )
}

/* ═══════════════════════════════════════════
  角色卡片组件 — 精美网格卡片 + 内联编辑 + 全能控制区
  ═══════════════════════════════════════════ */

function CharacterCard({
 index,
 character,
 onChange,
 onRemove,
 onReroll,
 isRerolling,
 readOnly,
 showLimits,
}: {
 index: number
 character: Character
 onChange: (index: number, key: keyof Character, value: Character[keyof Character]) => void
 onRemove: (index: number) => void
 onReroll: (index: number) => void
 isRerolling: boolean
 readOnly: boolean
 showLimits: boolean
}) {
 const set = (key: keyof Character) => (v: string | string[] | number | null) =>
  onChange(index, key, v as Character[keyof Character])

 /* ── 性别标识 ────────────────────────── */
 const isMale = character.gender === '男' || character.gender === '男性'
 const isFemale = character.gender === '女' || character.gender === '女性'

 const genderColor = isMale ? 'text-blue-500' : isFemale ? 'text-pink-500' : 'text-gray-400 dark:text-[#98989D]/70'
 const genderTooltip = isMale ? '男性角色' : isFemale ? '女性角色' : character.gender ?? '未知性别'

 return (
  <div className="group relative bg-white dark:bg-[#2C2C2E] border-black/[0.12] dark:border-white/[0.06] border border-gray-200 dark:border-white/[0.08] rounded-2xl shadow-sm hover:shadow-md hover:border-indigo-200 dark:border-[#0A84FF]/[0.2] transition-all duration-200 overflow-hidden">
   {/* ── 顶部色条 ─────────────────────── */}
   <div className="h-1.5 bg-gradient-to-r from-indigo-500 to-purple-500" />

   {/* ── 右上角绝对定位全能控制区 ──────────── */}
   <div className="absolute top-2 right-2 flex items-center space-x-2 z-10">
    {/* 左侧·智能性别标识（粗体 Mars/Venus 图标） */}
    {isMale && (
     <span
      className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-base font-black ${genderColor} bg-white dark:bg-[#2C2C2E]/80 backdrop-blur-sm shadow-sm cursor-default transition-transform hover:scale-110`}
      title={genderTooltip}
     >
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
       <circle cx="12" cy="7" r="4.5" />
       <line x1="12" y1="11.5" x2="12" y2="21" strokeLinecap="round" />
       <line x1="8.5" y1="18" x2="15.5" y2="18" strokeLinecap="round" />
      </svg>
     </span>
    )}
    {isFemale && (
     <span
      className={`inline-flex items-center justify-center w-6 h-6 rounded-full text-base font-black ${genderColor} bg-white dark:bg-[#2C2C2E]/80 backdrop-blur-sm shadow-sm cursor-default transition-transform hover:scale-110`}
      title={genderTooltip}
     >
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
       <circle cx="12" cy="6" r="4.5" />
       <line x1="12" y1="10.5" x2="12" y2="21" strokeLinecap="round" />
       <line x1="8" y1="16" x2="16" y2="16" strokeLinecap="round" />
      </svg>
     </span>
    )}

    {/* 右侧·精准斩杀 × 按钮（加粗大号） */}
    {!readOnly && (
     <button
      type="button"
      onClick={(e) => { e.stopPropagation(); onRemove(index) }}
      className="inline-flex items-center justify-center w-7 h-7 rounded-full text-sm text-gray-400 dark:text-[#98989D]/70 bg-white dark:bg-[#2C2C2E]/70 backdrop-blur-sm border border-gray-200 dark:border-white/10 hover:bg-red-500 hover:text-white hover:border-red-400 transition-all duration-200 shadow-sm"
      title="删除此角色"
     >
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
       <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
      </svg>
     </button>
    )}
   </div>

   <div className="p-5 pt-7">
    {/* 左上角序号 */}
    <div className="flex items-center justify-between mb-3">
     <span className="text-xs font-mono text-gray-400 dark:text-[#98989D]/70 bg-gray-100 dark:bg-white/[0.06] px-2 py-0.5 rounded-full">
      #{(index + 1).toString().padStart(2, '0')}
     </span>
    </div>

    {/* 姓名 */}
    <div className="grid grid-cols-2 gap-2 mb-3">
     <InlineField
      label="姓名"
      value={character.name}
      onChange={set('name')}
      className="col-span-2"
      large
      maxLength={showLimits ? 50 : undefined}
     />
    </div>

    {/* 性别 + 年龄 */}
    <div className="grid grid-cols-2 gap-2 mb-3">
     <InlineField
      label="性别"
      value={character.gender ?? ''}
      onChange={(v) => set('gender')(v || null)}
      maxLength={showLimits ? 10 : undefined}
     />
     <InlineField
      label="年龄"
      value={character.age?.toString() ?? ''}
      onChange={(v) => set('age')(v ? Number(v) : null)}
      maxLength={showLimits ? 5 : undefined}
     />
    </div>

    {/* 职业 */}
    <div className="mb-3">
     <InlineField
      label="职业/身份"
      value={character.occupation ?? ''}
      onChange={(v) => set('occupation')(v || null)}
      maxLength={showLimits ? 30 : undefined}
     />
    </div>

    {/* 性格标签 */}
    <div className="mb-3">
     <InlineTags
      label="性格"
      values={character.personality}
      onChange={set('personality')}
      maxLength={showLimits ? 100 : undefined}
     />
    </div>

    {/* 能力标签 */}
    <div className="mb-3">
     <InlineTags
      label="核心能力"
      values={character.abilities}
      onChange={set('abilities')}
      maxLength={showLimits ? 100 : undefined}
     />
    </div>

    {/* 所属势力 */}
    <div className="mb-3">
     <InlineField
      label="所属势力"
      value={character.faction ?? ''}
      onChange={(v) => set('faction')(v || null)}
      maxLength={showLimits ? 30 : undefined}
     />
    </div>

    {/* 核心动机 */}
    <div className="mb-3">
     <InlineArea
      label="核心动机"
      value={character.motivation ?? ''}
      onChange={(v) => set('motivation')(v || null)}
      maxLength={showLimits ? 200 : undefined}
     />
    </div>

    {/* 背景故事 */}
    <div className="mb-2">
     <InlineArea
      label="背景故事"
      value={character.background_story}
      onChange={set('background_story')}
      rows={3}
      maxLength={showLimits ? 300 : undefined}
     />
    </div>

    {/* 外貌描述 */}
    <div className="mb-3">
     <InlineArea
      label="外貌描述"
      value={character.appearance ?? ''}
      onChange={(v) => set('appearance')(v || null)}
      rows={2}
      maxLength={showLimits ? 100 : undefined}
     />
    </div>

    {/* 首次出场章节 */}
    <div className="mb-3">
     <label className="block text-xs font-medium text-gray-500 dark:text-white/50 mb-1">
      首次出场章节
     </label>
     <div className="flex items-center gap-2">
      <Input inputSize="sm" type="number"
       min={1}
       className="w-24"
       value={character.first_appearance_chapter ?? ''}
       placeholder="第 1 章"
       onChange={(e) => {
        const v = e.target.value ? parseInt(e.target.value, 10) : null
        set('first_appearance_chapter')(v && v > 0 ? v : null)
       }}
      />
      <span className="text-xs text-gray-400">
       {character.first_appearance_chapter
        ? `第 ${character.first_appearance_chapter} 章出场`
        : '默认第 1 章出场'}
      </span>
      {character.first_appearance_chapter && (
       <button
        className="text-xs text-gray-400 hover:text-red-400"
        onClick={() => set('first_appearance_chapter')(null)}
       >
        清除
       </button>
      )}
     </div>
     {character.first_appearance_reason && (
      <p className="text-xs text-gray-400 dark:text-white/40 mt-1 italic">
       {character.first_appearance_reason}
      </p>
     )}
     <p className="text-xs text-gray-400 mt-1">设置后该角色在指定章节之前不会出现在生成内容中</p>
    </div>

    {/* ── 🎲 局部重新构思按钮 ─────────────── */}
    {!readOnly && (
     <button
      type="button"
      onClick={() => onReroll(index)}
      disabled={isRerolling}
      className="w-full mt-2 flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-medium text-indigo-500 dark:text-indigo-400 bg-indigo-50 dark:bg-[#0A84FF]/10 border border-indigo-200 dark:border-[#0A84FF]/[0.2] rounded-xl hover:bg-indigo-100 dark:hover:bg-[#0A84FF]/20 hover:text-indigo-600 dark:hover:text-indigo-300 disabled:opacity-50 disabled:cursor-wait transition-all"
     >
      {isRerolling ? (
       <>
        <span className="inline-block animate-spin">⌛</span>
        <span>AI 重新构思中…</span>
       </>
      ) : (
       <>
        <span>🎲</span>
        <span>重新构思该角色</span>
       </>
      )}
     </button>
    )}
   </div>
  </div>
 )
}

/* ── 内联编辑字段（单行输入框） ──────────── */

function InlineField({
 label,
 value,
 onChange,
 large,
 className = '',
 maxLength,
}: {
 label: string
 value: string
 onChange: (v: string) => void
 large?: boolean
 className?: string
 maxLength?: number
}) {
 const count = value.length
 const over = maxLength ? count > maxLength : false

 return (
  <div className={className}>
   <label className="block text-[10px] font-medium text-gray-400 dark:text-[#98989D]/70 mb-0.5 uppercase tracking-wide">
    <span>{label}</span>
    {maxLength && (
     <span className={`float-right normal-case tracking-normal ${over ? 'text-red-500 dark:text-red-400 font-semibold' : ''}`}>
      {count}/{maxLength}
     </span>
    )}
   </label>
   <Input inputSize="sm"
    className={large ? 'font-semibold text-gray-800 dark:text-white' : 'text-gray-600 dark:text-white/70'}
    value={value}
    onChange={(e) => onChange(e.target.value)}
   />
   {over && (
    <p className="text-[10px] text-red-500 dark:text-red-400 mt-0.5">⚠️ 超出部分不会发送给 AI</p>
   )}
  </div>
 )
}

/* ── 内联编辑字段（多行文本框） ──────────── */

function InlineArea({
 label,
 value,
 onChange,
 rows = 2,
 maxLength,
}: {
 label: string
 value: string
 onChange: (v: string) => void
 rows?: number
 maxLength?: number
}) {
 const count = value.length
 const over = maxLength ? count > maxLength : false

 return (
  <div>
   <label className="block text-[10px] font-medium text-gray-400 dark:text-[#98989D]/70 mb-0.5 uppercase tracking-wide">
    <span>{label}</span>
    {maxLength && (
     <span className={`float-right normal-case tracking-normal ${over ? 'text-red-500 dark:text-red-400 font-semibold' : ''}`}>
      {count}/{maxLength}
     </span>
    )}
   </label>
   <Textarea
    rows={rows}
    value={value}
    onChange={(e) => onChange(e.target.value)}
   />
   {over && (
    <p className="text-[10px] text-red-500 dark:text-red-400 mt-0.5">⚠️ 超出部分不会发送给 AI</p>
   )}
  </div>
 )
}

/* ── 标签式编辑（用顿号/逗号分隔） ───────── */

function InlineTags({
 label,
 values,
 onChange,
 maxLength,
}: {
 label: string
 values: string[]
 onChange: (v: string[]) => void
 maxLength?: number
}) {
 const [text, setText] = useState(values.join('、'))

 useEffect(() => {
  setText(values.join('、'))
 }, [values])

 const handleBlur = () => {
  onChange(text.split(/[、,，]/).map((s) => s.trim()).filter(Boolean))
 }

 const handleFocus = () => {
  setText(values.join('、'))
 }

 const count = text.length
 const over = maxLength ? count > maxLength : false

 return (
  <div>
   <label className="block text-[10px] font-medium text-gray-400 dark:text-[#98989D]/70 mb-0.5 uppercase tracking-wide">
    <span>{label}</span>
    <span className="font-normal lowercase ml-1">（顿号分隔）</span>
    {maxLength && (
     <span className={`float-right normal-case tracking-normal ${over ? 'text-red-500 dark:text-red-400 font-semibold' : ''}`}>
      {count}/{maxLength}
     </span>
    )}
   </label>
   <Input inputSize="sm"
    value={text}
    onChange={(e) => setText(e.target.value)}
    onFocus={handleFocus}
    onBlur={handleBlur}
   />
   {over && (
    <p className="text-[10px] text-red-500 dark:text-red-400 mt-0.5">⚠️ 超出部分不会发送给 AI</p>
   )}
  </div>
 )
}
