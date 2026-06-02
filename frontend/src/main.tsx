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

/** 立即渲染 loading 界面，后台完成项目初始化后再挂载 App */
function showLoading() {
  const root = document.getElementById('root')!
  root.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:center;height:100vh;
      font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
      background:#F5F5F7;">
      <div style="text-align:center">
        <img src="/icon.png" alt="NovelForge" style="width:64px;height:64px;margin-bottom:16px;
          animation:pulse 2s ease-in-out infinite;" />
        <p style="font-size:13px;color:#86868B;margin:0 0 12px;">正在启动 NovelForge…</p>
        <div style="width:160px;height:2px;background:#E5E5E5;border-radius:1px;margin:0 auto;overflow:hidden;">
          <div style="width:100%;height:100%;background:linear-gradient(90deg,#007AFF,#5856D6);
            animation:loading 2s ease-in-out infinite;transform-origin:left;"></div>
        </div>
      </div>
      <style>
        @keyframes pulse {
          0%, 100% { transform: scale(1); opacity: 0.9; }
          50% { transform: scale(1.02); opacity: 0.7; }
        }
        @keyframes loading {
          0% { transform: translateX(-100%); }
          50% { transform: translateX(0); }
          100% { transform: translateX(100%); }
        }
      </style>
    </div>
  `
}

function bootstrap() {
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
}

// 先显示 loading，再异步初始化项目，最后挂载 App
showLoading()
ensureActiveProject().then(bootstrap).catch(() => {
  // 即使初始化失败也挂载 App，避免永久白屏
  bootstrap()
})
