import { useState, useRef, useEffect } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, PenTool, BookOpen, Settings,
  Palette, Globe, Users, ScrollText, FileText,
  RotateCcw, Sun, Moon,
  Plus, ChevronDown, Trash2, Check, Pencil,
} from 'lucide-react'
import { useGenerationStore } from '../stores/generationStore'
import { useTheme } from '../lib/useTheme'
import { confirmAsync } from './ui/ConfirmDialog'
import { useNovels } from '../lib/useNovels'

const NAV_ITEMS = [
  { to: '/overview', label: '概览', icon: LayoutDashboard },
  { to: '/workbench', label: '创作台', icon: PenTool },
  { to: '/library', label: '小说库', icon: BookOpen },
  { to: '/settings', label: '本地设置', icon: Settings },
]

const STEP_ITEMS = [
  { step: 0, label: '风格设定', icon: Palette },
  { step: 1, label: '世界设定', icon: Globe },
  { step: 2, label: '角色生成', icon: Users },
  { step: 3, label: '剧情生成', icon: ScrollText },
  { step: 4, label: '章节生成', icon: FileText },
]

export default function Sidebar() {
  const navigate = useNavigate()
  const currentStep = useGenerationStore((s) => s.step)
  const maxUnlockedStep = useGenerationStore((s) => s.maxUnlockedStep)
  const setStep = useGenerationStore((s) => s.setStep)
  const setNavigatedBack = useGenerationStore((s) => s.setNavigatedBack)
  const novelTitle = useGenerationStore((s) => s.novel_title)
  const { theme, toggleTheme } = useTheme()
  const { projects, activeId, createProject, switchProject, renameProject, deleteProject } = useNovels()

  const [showProjectList, setShowProjectList] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editDraft, setEditDraft] = useState('')
  const editRef = useRef<HTMLInputElement>(null)

  const activeProject = projects.find(p => p.id === activeId)
  const displayName = novelTitle || activeProject?.name || '新建小说'

  useEffect(() => {
    if (editingId && editRef.current) { editRef.current.focus(); editRef.current.select() }
  }, [editingId])

  const handleCreate = () => {
    const name = prompt('请输入新小说名称：')
    if (name?.trim()) {
      createProject(name.trim())
      window.location.reload()
    }
  }

  const handleRename = (id: string) => {
    if (editDraft.trim()) {
      renameProject(id, editDraft.trim())
    }
    setEditingId(null)
  }

  const handleDelete = async (id: string, name: string) => {
    const ok = await confirmAsync({
      title: '删除项目',
      message: `确定删除「${name}」？此操作不可恢复。`,
      confirmText: '删除',
      destructive: true,
    })
    if (ok) deleteProject(id)
  }

  const handleStepClick = (targetStep: number) => {
    if (targetStep > maxUnlockedStep) return
    setStep(targetStep); setNavigatedBack(targetStep < maxUnlockedStep); navigate('/workbench')
  }

  return (
    <aside className="w-64 flex flex-col flex-shrink-0 bg-white/70 dark:bg-[#252525]/80 backdrop-blur-xl border-r border-black/[0.06] dark:border-white/[0.08]">
      {/* ── 当前小说项目 ── */}
      <div className="px-3 pt-4 pb-2">
        <button
          type="button"
          onClick={() => setShowProjectList(!showProjectList)}
          className="w-full flex items-center gap-3 p-3 rounded-2xl bg-white dark:bg-[#2C2C2E] border border-black/[0.12] dark:border-white/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.2)] hover:border-[#007AFF]/30 dark:hover:border-[#64D2FF]/30 transition-all"
        >
          <div className="w-9 h-9 rounded-full bg-gradient-to-br from-[#007AFF] to-[#5856D6] dark:from-[#0A84FF] dark:to-[#5E5CE6] flex items-center justify-center text-white text-sm font-bold flex-shrink-0">
            {displayName.charAt(0)}
          </div>
          <div className="flex-1 min-w-0 text-left">
            <p className="text-sm font-semibold text-[#1D1D1F] dark:text-white truncate">{displayName}</p>
            <p className="text-[11px] text-[#86868B] dark:text-[#98989D]">{projects.length} 个项目</p>
          </div>
          <ChevronDown className={`w-4 h-4 text-[#86868B] dark:text-[#98989D] transition-transform ${showProjectList ? 'rotate-180' : ''}`} />
        </button>

        {/* ── 项目列表下拉 ── */}
        {showProjectList && (
          <div className="mt-2 rounded-xl border border-black/[0.08] dark:border-white/[0.08] bg-white dark:bg-[#2C2C2E] shadow-md overflow-hidden animate-fadeIn">
            <div className="max-h-48 overflow-y-auto">
              {projects.map((p) => (
                <div
                  key={p.id}
                  className={`flex items-center gap-2 px-3 py-2 cursor-pointer transition-colors ${
                    p.id === activeId
                      ? 'bg-[#007AFF]/[0.06] dark:bg-[#64D2FF]/[0.08]'
                      : 'hover:bg-black/[0.02] dark:hover:bg-white/[0.04]'
                  }`}
                  onClick={() => { if (p.id !== activeId) switchProject(p.id) }}
                >
                  {editingId === p.id ? (
                    <div className="flex-1 flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                      <input
                        ref={editRef} value={editDraft}
                        onChange={(e) => setEditDraft(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter') handleRename(p.id); if (e.key === 'Escape') setEditingId(null) }}
                        onBlur={() => handleRename(p.id)}
                        className="flex-1 min-w-0 bg-black/[0.02] dark:bg-[#1C1C1E] border border-black/[0.12] dark:border-white/[0.1] rounded px-2 py-0.5 text-xs text-[#1D1D1F] dark:text-white focus:outline-none focus:border-[#007AFF] dark:focus:border-[#64D2FF]"
                      />
                      <button onClick={() => handleRename(p.id)} className="p-0.5 text-[#34C759]"><Check className="w-3 h-3" /></button>
                    </div>
                  ) : (
                    <>
                      <span className={`flex-1 text-xs truncate ${p.id === activeId ? 'font-semibold text-[#007AFF] dark:text-[#64D2FF]' : 'text-[#1D1D1F]/70 dark:text-white/60'}`}>
                        {p.name}
                      </span>
                      {p.id === activeId && <span className="w-1.5 h-1.5 rounded-full bg-[#007AFF] dark:bg-[#64D2FF] flex-shrink-0" />}
                      <button
                        onClick={(e) => { e.stopPropagation(); setEditDraft(p.name); setEditingId(p.id) }}
                        className="p-0.5 text-[#86868B]/50 dark:text-[#98989D]/50 hover:text-[#86868B] dark:hover:text-[#98989D] transition-colors"
                        title="重命名"
                      >
                        <Pencil className="w-3 h-3" />
                      </button>
                      {projects.length > 1 && (
                        <button
                          onClick={(e) => { e.stopPropagation(); handleDelete(p.id, p.name) }}
                          className="p-0.5 text-[#86868B]/30 dark:text-[#98989D]/30 hover:text-[#FF3B30] transition-colors"
                          title="删除项目"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      )}
                    </>
                  )}
                </div>
              ))}
            </div>
            <button
              type="button"
              onClick={handleCreate}
              className="w-full flex items-center gap-2 px-3 py-2 text-xs font-medium text-[#007AFF] dark:text-[#64D2FF] hover:bg-[#007AFF]/[0.04] dark:hover:bg-[#64D2FF]/[0.06] border-t border-black/[0.04] dark:border-white/[0.06] transition-colors"
            >
              <Plus className="w-3.5 h-3.5" /> 新建小说项目
            </button>
          </div>
        )}
      </div>

      {/* ── 通用导航 ── */}
      <nav className="px-3 pb-2 space-y-0.5">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] font-medium transition-all ${
                isActive
                  ? 'bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF]'
                  : 'text-[#1D1D1F]/70 dark:text-white/60 hover:bg-black/[0.03] dark:hover:bg-white/[0.06]'
              }`
            }
          >
            <Icon className="w-4 h-4 flex-shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="mx-4 my-2 border-t border-black/[0.06] dark:border-white/[0.08]" />

      {/* ── 创作步骤 ── */}
      <div className="px-3 pb-2">
        <p className="px-3 py-1.5 text-[11px] font-semibold text-[#86868B] dark:text-[#98989D] uppercase tracking-wider">创作流程</p>
        <div className="space-y-0.5">
          {STEP_ITEMS.map(({ step, label, icon: Icon }) => {
            const isActive = step === currentStep
            const isLocked = step > maxUnlockedStep
            const isDone = step < currentStep
            return (
              <button key={step} type="button" disabled={isLocked}
                onClick={() => handleStepClick(step)}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] font-medium transition-all
                  ${isActive ? 'bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF]' : isLocked ? 'text-[#1D1D1F]/25 dark:text-white/20 cursor-not-allowed' : 'text-[#1D1D1F]/70 dark:text-white/60 hover:bg-black/[0.03] dark:hover:bg-white/[0.06]'}
                `}
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                <span className="flex-1 text-left">{label}</span>
                {isDone && !isActive && <span className="w-5 h-5 flex items-center justify-center rounded-full bg-[#34C759] text-white text-[10px]">✓</span>}
                {isLocked && <span className="text-[10px] text-[#1D1D1F]/20 dark:text-white/20">🔒</span>}
              </button>
            )
          })}
        </div>
      </div>

      {/* ── 底部操作 ── */}
      <div className="mt-auto px-3 py-3 border-t border-black/[0.06] dark:border-white/[0.08] space-y-1">
        <button type="button" onClick={toggleTheme}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] text-[#1D1D1F]/70 dark:text-white/60 hover:bg-black/[0.03] dark:hover:bg-white/[0.06] transition-all"
        >
          {theme === 'light' ? <Moon className="w-4 h-4 flex-shrink-0" /> : <Sun className="w-4 h-4 flex-shrink-0" />}
          {theme === 'light' ? '深色模式' : '浅色模式'}
        </button>
        <button type="button" onClick={async () => {
          const ok = await confirmAsync({
            title: '重置创作',
            message: '确定要重置当前创作吗？此操作将清除所有进度且不可恢复。',
            confirmText: '重置',
            destructive: true,
          })
          if (ok) useGenerationStore.getState().finalizeNovel()
        }}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] text-[#1D1D1F]/70 dark:text-white/60 hover:text-[#FF3B30] hover:bg-[#FF3B30]/[0.05] transition-all"
        >
          <RotateCcw className="w-4 h-4 flex-shrink-0" /> 重置当前创作
        </button>
      </div>
    </aside>
  )
}
