import { useState } from 'react'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from './ui/card'
import { Button } from './ui/button'
import { Badge } from './ui/badge'
import {
  Plus,
  Edit,
  Trash2,
  CheckCircle,
  XCircle,
  Clock,
  Search,
  Filter,
} from 'lucide-react'
import {
  ForeshadowingData,
  recommendForeshadowingRecovery,
} from '../services/api'
import { PlotOutline } from '../types'
import { Input } from './ui/input'
import { Textarea } from './ui/textarea'
import { Select } from './ui/select'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from './ui/dialog'

interface ForeshadowingPanelProps {
  foreshadowing: ForeshadowingData[]
  onAdd: (fs: ForeshadowingData) => void
  onUpdate: (id: string, updates: Partial<ForeshadowingData>) => void
  onDelete: (id: string) => void
  onResolve: (id: string, chapterNumber: number) => void
  plot: PlotOutline | null
  currentChapter: number
}

const SCALE_LABELS: Record<string, string> = {
  small: '小伏笔',
  medium: '中伏笔',
  large: '大伏笔',
}

const PRIORITY_LABELS: Record<string, string> = {
  high: '高优先级',
  medium: '中优先级',
  low: '低优先级',
}

const STATUS_LABELS: Record<string, string> = {
  open: '进行中',
  partially_resolved: '部分推进',
  resolved: '已回收',
  abandoned: '已放弃',
}

const SCALE_COLORS: Record<string, string> = {
  small: 'bg-blue-100 dark:bg-blue-900/30 text-blue-800 dark:text-blue-300',
  medium: 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300',
  large: 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300',
}

const PRIORITY_COLORS: Record<string, string> = {
  high: 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300',
  medium: 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300',
  low: 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300',
}

const STATUS_COLORS: Record<string, string> = {
  open: 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300',
  partially_resolved: 'bg-orange-100 dark:bg-orange-900/30 text-orange-800 dark:text-orange-300',
  resolved: 'bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300',
  abandoned: 'bg-gray-100 dark:bg-gray-800 text-gray-800 dark:text-gray-300',
}

export function ForeshadowingPanel({
  foreshadowing,
  onAdd,
  onUpdate,
  onDelete,
  onResolve,
  plot,
  currentChapter,
}: ForeshadowingPanelProps) {
  const [filter, setFilter] = useState<'all' | 'open' | 'partially_resolved' | 'resolved' | 'abandoned'>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [isAddDialogOpen, setIsAddDialogOpen] = useState(false)
  const [editingFs, setEditingFs] = useState<ForeshadowingData | null>(null)
  const [isRecommendLoading, setIsRecommendLoading] = useState(false)

  // 新增伏笔表单状态
  const [newFs, setNewFs] = useState({
    content: '',
    scale: 'medium' as 'small' | 'medium' | 'large',
    priority: 'medium' as 'high' | 'medium' | 'low',
    notes: '',
  })

  // 过滤和搜索
  const filteredForeshadowing = foreshadowing
    .filter((fs) => {
      if (filter !== 'all' && fs.status !== filter) return false
      if (searchQuery && !fs.content.toLowerCase().includes(searchQuery.toLowerCase())) return false
      return true
    })
    .sort((a, b) => {
      // 1. 已回收和已放弃沉底
      const statusOrder: Record<string, number> = { open: 0, partially_resolved: 1, resolved: 2, abandoned: 3 }
      const sDiff = (statusOrder[a.status] ?? 0) - (statusOrder[b.status] ?? 0)
      if (sDiff !== 0) return sDiff
      // 2. 进行中的按优先级排序（高→中→低）
      const priOrder: Record<string, number> = { high: 0, medium: 1, low: 2 }
      const pDiff = (priOrder[a.priority] ?? 1) - (priOrder[b.priority] ?? 1)
      if (pDiff !== 0) return pDiff
      // 3. 同优先级按埋设章节倒序（新的在前）
      return b.planted_chapter - a.planted_chapter
    })

  // 获取状态图标
  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'open':
        return <Clock className="h-4 w-4" />
      case 'partially_resolved':
        return <Clock className="h-4 w-4" />
      case 'resolved':
        return <CheckCircle className="h-4 w-4" />
      case 'abandoned':
        return <XCircle className="h-4 w-4" />
      default:
        return null
    }
  }

  // 获取状态颜色
  const getStatusColor = (fs: ForeshadowingData) => {
    if (fs.status === 'resolved') return 'border-green-200 dark:border-green-800 bg-green-50 dark:bg-green-950/30 opacity-60'
    if (fs.status === 'abandoned') return 'border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/30 opacity-60'

    // 进行中：根据是否超期判断
    const chaptersSincePlanted = currentChapter - fs.planted_chapter
    if (fs.scale === 'small' && chaptersSincePlanted > 30) return 'border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950/30'
    if (fs.scale === 'medium' && chaptersSincePlanted > 50) return 'border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950/30'
    if (fs.scale === 'large' && chaptersSincePlanted > 100) return 'border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950/30'

    if (fs.status === 'partially_resolved') return 'border-orange-200 dark:border-orange-800 bg-orange-50 dark:bg-orange-950/30'
    return 'border-yellow-200 dark:border-yellow-800 bg-yellow-50 dark:bg-yellow-950/30'
  }

  // 添加伏笔
  const handleAdd = async () => {
    if (!newFs.content.trim()) {
      alert('伏笔内容不能为空')
      return
    }

    const fs: ForeshadowingData = {
      id: crypto.randomUUID(),
      content: newFs.content,
      planted_chapter: currentChapter,
      planted_text: '',
      status: 'open',
      scale: newFs.scale,
      target_volume: null,
      target_arc: null,
      target_milestone: null,
      target_chapter_hint: null,
      recommend_reason: '',
      resolved_chapter: null,
      priority: newFs.priority,
      related_characters: [],
      source: 'manual',
      notes: newFs.notes,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    }

    // 如果有剧情大纲，自动推荐回收点
    if (plot) {
      setIsRecommendLoading(true)
      try {
        const recommendation = await recommendForeshadowingRecovery(
          newFs.content,
          newFs.scale,
          currentChapter,
          plot,
        )
        fs.target_volume = recommendation.target_volume
        fs.target_arc = recommendation.target_arc
        fs.target_milestone = recommendation.target_milestone
        fs.target_chapter_hint = recommendation.target_chapter_hint
        fs.recommend_reason = recommendation.recommend_reason
      } catch (error) {
        console.error('推荐回收点失败:', error)
      } finally {
        setIsRecommendLoading(false)
      }
    }

    onAdd(fs)
    setNewFs({ content: '', scale: 'medium', priority: 'medium', notes: '' })
    setIsAddDialogOpen(false)
  }

  // 更新伏笔
  const handleUpdate = () => {
    if (!editingFs) return

    onUpdate(editingFs.id, {
      content: editingFs.content,
      scale: editingFs.scale,
      priority: editingFs.priority,
      notes: editingFs.notes,
      target_volume: editingFs.target_volume,
      target_arc: editingFs.target_arc,
      target_milestone: editingFs.target_milestone,
      target_chapter_hint: editingFs.target_chapter_hint,
      related_characters: editingFs.related_characters,
      updated_at: new Date().toISOString(),
    })

    setEditingFs(null)
  }

  // 标记为已回收
  const handleResolve = (fs: ForeshadowingData) => {
    onResolve(fs.id, currentChapter)
  }

  // 删除伏笔
  const handleDelete = (fs: ForeshadowingData) => {
    if (confirm(`确定要删除伏笔「${fs.content.slice(0, 30)}...」吗？`)) {
      onDelete(fs.id)
    }
  }

  return (
    <div className="space-y-4">
      {/* 头部统计和操作 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <h3 className="text-lg font-semibold text-[#1D1D1F] dark:text-white">伏笔追踪</h3>
          <div className="flex gap-2">
            <Badge variant="outline" className="dark:border-gray-600">总计: {foreshadowing.length}</Badge>
            <Badge className="bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300">
              进行中: {foreshadowing.filter((fs) => fs.status === 'open').length}
            </Badge>
            <Badge className="bg-orange-100 dark:bg-orange-900/30 text-orange-800 dark:text-orange-300">
              部分推进: {foreshadowing.filter((fs) => fs.status === 'partially_resolved').length}
            </Badge>
            <Badge className="bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300">
              已回收: {foreshadowing.filter((fs) => fs.status === 'resolved').length}
            </Badge>
          </div>
        </div>

        <Button onClick={() => setIsAddDialogOpen(true)}>
          <Plus className="h-4 w-4 mr-2" />
          添加伏笔
        </Button>
      </div>

      {/* 筛选和搜索 */}
      <div className="flex items-center gap-4">
        <div className="flex-1">
          <div className="relative">
            <Search className="absolute left-2 top-2.5 h-4 w-4 text-[#86868B] dark:text-[#98989D]" />
            <Input
              type="text"
              placeholder="搜索伏笔..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-8"
            />
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-[#86868B] dark:text-[#98989D]" />
          <Select
            value={filter}
            onChange={(e) => setFilter(e.target.value as any)}
          >
            <option value="all">全部</option>
            <option value="open">进行中</option>
            <option value="partially_resolved">部分推进</option>
            <option value="resolved">已回收</option>
            <option value="abandoned">已放弃</option>
          </Select>
        </div>
      </div>

      {/* 伏笔列表 */}
      <div className="space-y-3 max-h-[500px] overflow-y-auto">
        {filteredForeshadowing.length === 0 ? (
          <div className="text-center py-8 text-[#86868B] dark:text-[#98989D]">
            {filter === 'all'
              ? '暂无伏笔，点击上方按钮添加'
              : `暂无${STATUS_LABELS[filter]}的伏笔`}
          </div>
        ) : (
          filteredForeshadowing.map((fs) => (
            <Card key={fs.id} className={`${getStatusColor(fs)} transition-colors`}>
              <CardHeader className="pb-2">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <CardTitle className="text-sm font-medium text-[#1D1D1F] dark:text-white">
                      {fs.content}
                    </CardTitle>
                    <CardDescription className="mt-1 text-[#86868B] dark:text-[#98989D]">
                      第{fs.planted_chapter}章埋设 · 来源: {fs.source === 'ai_detected' ? 'AI检测' : '手动添加'}
                    </CardDescription>
                  </div>

                  <div className="flex items-center gap-2">
                    <Badge className={SCALE_COLORS[fs.scale]}>
                      {SCALE_LABELS[fs.scale]}
                    </Badge>
                    <Badge className={PRIORITY_COLORS[fs.priority]}>
                      {PRIORITY_LABELS[fs.priority]}
                    </Badge>
                    <Badge className={STATUS_COLORS[fs.status]}>
                      <span className="flex items-center gap-1">
                        {getStatusIcon(fs.status)}
                        {STATUS_LABELS[fs.status]}
                      </span>
                    </Badge>
                  </div>
                </div>
              </CardHeader>

              <CardContent className="pt-0">
                {/* 回收目标信息 */}
                {(fs.status === 'open' || fs.status === 'partially_resolved') && (fs.target_volume || fs.target_arc || fs.target_milestone || fs.target_chapter_hint) && (
                  <div className="text-sm text-[#86868B] dark:text-[#98989D] mb-2 flex items-center gap-1 flex-wrap">
                    <span className="font-medium">📌 回收目标: </span>
                    {fs.target_volume && <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-300 text-xs">第{fs.target_volume}卷</span>}
                    {fs.target_arc && <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-purple-50 dark:bg-purple-900/20 text-purple-700 dark:text-purple-300 text-xs">「{fs.target_arc}」</span>}
                    {fs.target_milestone && <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300 text-xs">阶段{fs.target_milestone}</span>}
                    {fs.target_chapter_hint && <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-teal-50 dark:bg-teal-900/20 text-teal-700 dark:text-teal-300 text-xs">约第{fs.target_chapter_hint}章</span>}
                  </div>
                )}

                {/* AI 推荐理由 */}
                {(fs.status === 'open' || fs.status === 'partially_resolved') && fs.recommend_reason && (
                  <div className="text-xs text-[#86868B] dark:text-[#98989D] mb-2">
                    💡 {fs.recommend_reason}
                  </div>
                )}

                {/* 关联角色 */}
                {fs.related_characters && fs.related_characters.length > 0 && (
                  <div className="text-sm text-[#86868B] dark:text-[#98989D] mb-2 flex items-center gap-1 flex-wrap">
                    <span className="font-medium">👥 关联: </span>
                    {fs.related_characters.map((char, i) => (
                      <span key={i} className="inline-flex items-center px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 text-xs">
                        {char}
                      </span>
                    ))}
                  </div>
                )}

                {/* 已回收信息 */}
                {fs.status === 'resolved' && fs.resolved_chapter && (
                  <div className="text-sm text-[#86868B] dark:text-[#98989D] mb-2">
                    <span className="font-medium">✅ 回收章节: </span>
                    第{fs.resolved_chapter}章
                  </div>
                )}

                {/* 备注 */}
                {fs.notes && (
                  <div className="text-sm text-[#86868B] dark:text-[#98989D] mb-2">
                    <span className="font-medium">备注: </span>
                    {fs.notes}
                  </div>
                )}

                {/* 操作按钮 */}
                <div className="flex items-center gap-2 mt-3">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setEditingFs(fs)}
                  >
                    <Edit className="h-4 w-4 mr-1" />
                    编辑
                  </Button>

                  {(fs.status === 'open' || fs.status === 'partially_resolved') && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleResolve(fs)}
                    >
                      <CheckCircle className="h-4 w-4 mr-1" />
                      标记回收
                    </Button>
                  )}

                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleDelete(fs)}
                  >
                    <Trash2 className="h-4 w-4 mr-1" />
                    删除
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>

      {/* 添加伏笔对话框 */}
      <Dialog open={isAddDialogOpen} onClose={() => setIsAddDialogOpen(false)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>添加新伏笔</DialogTitle>
          </DialogHeader>

          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">伏笔内容 *</label>
              <Textarea
                value={newFs.content}
                onChange={(e) => setNewFs({ ...newFs, content: e.target.value })}
                placeholder="描述伏笔内容..."
                rows={3}
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">伏笔规模</label>
                <Select
                  value={newFs.scale}
                  onChange={(e) => setNewFs({ ...newFs, scale: e.target.value as any })}
                >
                  <option value="small">小伏笔（本卷内回收）</option>
                  <option value="medium">中伏笔（跨1-2卷）</option>
                  <option value="large">大伏笔（贯穿全书）</option>
                </Select>
              </div>

              <div>
                <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">优先级</label>
                <Select
                  value={newFs.priority}
                  onChange={(e) => setNewFs({ ...newFs, priority: e.target.value as any })}
                >
                  <option value="high">高优先级</option>
                  <option value="medium">中优先级</option>
                  <option value="low">低优先级</option>
                </Select>
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">备注</label>
              <Textarea
                value={newFs.notes}
                onChange={(e) => setNewFs({ ...newFs, notes: e.target.value })}
                placeholder="可选备注..."
                rows={2}
              />
            </div>

            {isRecommendLoading && (
              <div className="text-sm text-[#86868B] dark:text-[#98989D]">
                正在自动推荐回收点...
              </div>
            )}
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setIsAddDialogOpen(false)}>
              取消
            </Button>
            <Button onClick={handleAdd} disabled={isRecommendLoading}>
              添加
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 编辑伏笔对话框 */}
      <Dialog open={!!editingFs} onClose={() => setEditingFs(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>编辑伏笔</DialogTitle>
          </DialogHeader>

          {editingFs && (
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">伏笔内容</label>
                <Textarea
                  value={editingFs.content}
                  onChange={(e) => setEditingFs({ ...editingFs, content: e.target.value })}
                  rows={3}
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">伏笔规模</label>
                  <Select
                    value={editingFs.scale}
                    onChange={(e) => setEditingFs({ ...editingFs, scale: e.target.value as any })}
                  >
                    <option value="small">小伏笔</option>
                    <option value="medium">中伏笔</option>
                    <option value="large">大伏笔</option>
                  </Select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">优先级</label>
                  <Select
                    value={editingFs.priority}
                    onChange={(e) => setEditingFs({ ...editingFs, priority: e.target.value as any })}
                  >
                    <option value="high">高优先级</option>
                    <option value="medium">中优先级</option>
                    <option value="low">低优先级</option>
                  </Select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">目标卷（可选）</label>
                  <Input
                    type="number"
                    value={editingFs.target_volume || ''}
                    onChange={(e) =>
                      setEditingFs({
                        ...editingFs,
                        target_volume: e.target.value ? parseInt(e.target.value) : null,
                      })
                    }
                    placeholder="卷序号"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">目标章节（可选）</label>
                  <Input
                    type="number"
                    value={editingFs.target_chapter_hint || ''}
                    onChange={(e) =>
                      setEditingFs({
                        ...editingFs,
                        target_chapter_hint: e.target.value ? parseInt(e.target.value) : null,
                      })
                    }
                    placeholder="章节号"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">目标弧线（可选）</label>
                  <Input
                    type="text"
                    value={editingFs.target_arc || ''}
                    onChange={(e) =>
                      setEditingFs({ ...editingFs, target_arc: e.target.value || null })
                    }
                    placeholder="弧线标题"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">目标里程碑（可选）</label>
                  <Input
                    type="number"
                    value={editingFs.target_milestone || ''}
                    onChange={(e) =>
                      setEditingFs({
                        ...editingFs,
                        target_milestone: e.target.value ? parseInt(e.target.value) : null,
                      })
                    }
                    placeholder="里程碑序号"
                  />
                </div>
              </div>

              {/* 关联角色标签编辑 */}
              <div>
                <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">关联角色</label>
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {(editingFs.related_characters || []).map((char, i) => (
                    <span key={i} className="inline-flex items-center gap-1 px-2 py-1 rounded-full bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 text-xs">
                      {char}
                      <button
                        type="button"
                        className="text-gray-400 hover:text-red-500 ml-0.5"
                        onClick={() => {
                          const chars = [...(editingFs.related_characters || [])]
                          chars.splice(i, 1)
                          setEditingFs({ ...editingFs, related_characters: chars })
                        }}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
                <Input
                  type="text"
                  placeholder="输入角色名后按 Enter 添加"
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      const val = (e.target as HTMLInputElement).value.trim()
                      if (val && !(editingFs.related_characters || []).includes(val)) {
                        setEditingFs({
                          ...editingFs,
                          related_characters: [...(editingFs.related_characters || []), val],
                        })
                        ;(e.target as HTMLInputElement).value = ''
                      }
                    }
                  }}
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-[#1D1D1F] dark:text-white mb-1">备注</label>
                <Textarea
                  value={editingFs.notes}
                  onChange={(e) => setEditingFs({ ...editingFs, notes: e.target.value })}
                  rows={2}
                />
              </div>
            </div>
          )}

          <DialogFooter>
            <Button variant="outline" onClick={() => setEditingFs(null)}>
              取消
            </Button>
            <Button onClick={handleUpdate}>保存</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
