import { useState, useCallback, useEffect } from 'react'
import { deleteWorkspaceBackend, fetchWorkspaces } from '../services/api'

export interface NovelProject {
  id: string
  name: string
  createdAt: string
  updatedAt: string
  genre?: string
  chapterCount?: number
}

const PROJECTS_KEY = 'novel_projects'
const ACTIVE_KEY = 'novel_active_project'
const DELETED_KEY = 'novel_deleted_projects'

/** 获取已删除项目 ID 集合（用于阻止后端同步复活） */
export function getDeletedProjectIds(): Set<string> {
  try {
    return new Set(JSON.parse(localStorage.getItem(DELETED_KEY) ?? '[]'))
  } catch {
    return new Set()
  }
}

function markDeleted(id: string) {
  const set = getDeletedProjectIds()
  set.add(id)
  localStorage.setItem(DELETED_KEY, JSON.stringify([...set]))
}

function loadProjects(): NovelProject[] {
  try {
    let list: NovelProject[] = JSON.parse(localStorage.getItem(PROJECTS_KEY) ?? '[]')
    let dirty = false
    for (const p of list) {
      // id 缺失或不是 string → 生成新 id
      if (typeof p.id !== 'string' || !p.id) {
        p.id = genId()
        dirty = true
      }
      // 补全时间字段
      if (!p.createdAt) { p.createdAt = new Date().toISOString(); dirty = true }
      if (!p.updatedAt) { p.updatedAt = p.createdAt; dirty = true }
    }
    // 有修复则立即写回 localStorage，只执行一次
    if (dirty) localStorage.setItem(PROJECTS_KEY, JSON.stringify(list))
    return list
  } catch {
    return []
  }
}

function saveProjects(projects: NovelProject[]) {
  localStorage.setItem(PROJECTS_KEY, JSON.stringify(projects))
}

function genId(): string {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
}

export function getActiveProjectId(): string {
  return localStorage.getItem(ACTIVE_KEY) ?? ''
}

export function setActiveProjectId(id: string) {
  localStorage.setItem(ACTIVE_KEY, id)
}

/** 同步后端工作区到前端项目列表 — 自动发现新导入的小说。 */
async function syncBackendWorkspaces(): Promise<number> {
  try {
    const workspaces = await fetchWorkspaces()
    if (!workspaces.length) return 0

    const local = loadProjects()
    const localIds = new Set(local.map(p => p.id))
    const deletedIds = getDeletedProjectIds()
    const now = new Date().toISOString()

    let added = 0
    for (const ws of workspaces) {
      if (localIds.has(ws.passkey) || deletedIds.has(ws.passkey)) continue
      local.push({
        id: ws.passkey,
        name: ws.novel_title || ws.passkey,
        createdAt: now,
        updatedAt: now,
        genre: ws.genre || undefined,
        chapterCount: ws.chapters || undefined,
      })
      added++
    }

    if (added > 0) saveProjects(local)
    return added
  } catch {
    return 0
  }
}

export function useNovels() {
  const [projects, setProjects] = useState<NovelProject[]>(loadProjects)
  const [activeId, setActiveIdState] = useState<string>(getActiveProjectId)

  const refresh = useCallback(() => {
    setProjects(loadProjects())
  }, [])

  // 启动时自动同步后端工作区到前端项目列表
  useEffect(() => {
    syncBackendWorkspaces().then((added) => {
      if (added > 0) setProjects(loadProjects())
    })
  }, [])

  const createProject = useCallback((name: string): NovelProject => {
    const now = new Date().toISOString()
    const project: NovelProject = { id: genId(), name, createdAt: now, updatedAt: now }
    const all = [project, ...loadProjects()]
    saveProjects(all)
    setActiveProjectId(project.id)
    setProjects(all)
    setActiveIdState(project.id)
    return project
  }, [])

  const switchProject = useCallback((id: string) => {
    setActiveProjectId(id)
    setActiveIdState(id)
    // 触发页面重载以重新加载 store 数据
    window.location.reload()
  }, [])

  const renameProject = useCallback((id: string, name: string) => {
    const all = loadProjects().map(p => p.id === id ? { ...p, name, updatedAt: new Date().toISOString() } : p)
    saveProjects(all)
    setProjects(all)
  }, [])

  const deleteProject = useCallback(async (id: string) => {
    // 1. 删除后端工作区（物理文件彻底清除）
    try {
      await deleteWorkspaceBackend(id)
    } catch {
      // 后端删除失败不阻塞前端清理
    }
    // 2. 从前端列表移除
    const all = loadProjects().filter(p => p.id !== id)
    saveProjects(all)
    // 3. 标记为已删除，阻止后端同步时复活
    markDeleted(id)
    // 4. 清除该项目的 localStorage 进度数据
    localStorage.removeItem(`novel_factory_progress_${id}`)
    // 5. 如果删除的是当前项目，切换到第一个或创建新项目
    if (getActiveProjectId() === id) {
      if (all.length > 0) {
        setActiveProjectId(all[0].id)
      } else {
        const now = new Date().toISOString()
        const defaultProject: NovelProject = { id: genId(), name: '新建小说', createdAt: now, updatedAt: now }
        saveProjects([defaultProject])
        setActiveProjectId(defaultProject.id)
      }
    }
    window.location.reload()
  }, [])

  return { projects, activeId, createProject, switchProject, renameProject, deleteProject, refresh }
}
