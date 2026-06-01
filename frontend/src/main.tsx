import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import { getApiBase } from './lib/tauri'
import { getActiveProjectId, setActiveProjectId, getDeletedProjectIds } from './lib/useNovels'

interface WorkspaceInfo {
  passkey: string
  novel_title: string
  genre: string
  step: number
  characters: number
  chapters: number
}

async function fetchWorkspaces(): Promise<WorkspaceInfo[]> {
  try {
    const res = await fetch(`${getApiBase()}/api/config/workspaces`)
    if (!res.ok) return []
    const data = await res.json()
    return data.workspaces ?? []
  } catch {
    return []
  }
}

async function ensureActiveProject() {
  let activeId = getActiveProjectId()
  let projects: { id: string; name: string; createdAt: string; updatedAt: string; genre?: string; chapterCount?: number }[] =
    JSON.parse(localStorage.getItem('novel_projects') ?? '[]')

  // 从后端同步已有工作区到项目列表（跳过用户已删除的）
  const workspaces = await fetchWorkspaces()
  const deletedIds = getDeletedProjectIds()
  let changed = false
  for (const ws of workspaces) {
    if (deletedIds.has(ws.passkey)) continue
    if (!projects.some(p => p.id === ws.passkey)) {
      const now = new Date().toISOString()
      projects.unshift({
        id: ws.passkey,
        name: ws.novel_title || ws.genre || '未命名小说',
        createdAt: now,
        updatedAt: now,
        genre: ws.genre,
        chapterCount: ws.chapters,
      })
      changed = true
    }
  }

  // 如果没有活跃项目，自动选择第一个
  if (!activeId || !projects.some(p => p.id === activeId)) {
    activeId = projects.length > 0 ? projects[0].id : ''
    if (!activeId) {
      const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
      const now = new Date().toISOString()
      projects.unshift({ id, name: '新建小说', createdAt: now, updatedAt: now })
      activeId = id
      changed = true
    }
  }

  if (changed || !getActiveProjectId()) {
    localStorage.setItem('novel_projects', JSON.stringify(projects))
    if (activeId) setActiveProjectId(activeId)
  }
}

function bootstrap() {
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
}

ensureActiveProject().then(bootstrap)
