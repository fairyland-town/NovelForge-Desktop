import { useState, useEffect } from 'react'
import { useGenerationStore } from '../stores/generationStore'
import { ForeshadowingPanel } from '../components/ForeshadowingPanel'
import { detectForeshadowing, fetchChapterContent } from '../services/api'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card'
import { Button } from '../components/ui/button'
import { Badge } from '../components/ui/badge'
import { Input } from '../components/ui/input'
import { Loader2, Sparkles, BookOpen, Target, AlertTriangle } from 'lucide-react'

export default function ForeshadowingPage() {
  const foreshadowing = useGenerationStore((s) => s.foreshadowing)
  const addForeshadowing = useGenerationStore((s) => s.addForeshadowing)
  const updateForeshadowing = useGenerationStore((s) => s.updateForeshadowing)
  const deleteForeshadowing = useGenerationStore((s) => s.deleteForeshadowing)
  const resolveForeshadowing = useGenerationStore((s) => s.resolveForeshadowing)
  const loadForeshadowingFromBackend = useGenerationStore((s) => s.loadForeshadowingFromBackend)
  const plot = useGenerationStore((s) => s.plot)
  const chapters = useGenerationStore((s) => s.chapters)

  const [isScanning, setIsScanning] = useState(false)
  const [selectedChapter, setSelectedChapter] = useState<number | null>(null)
  const [latestChapter, setLatestChapter] = useState<number>(1)
  const [customChapterNum, setCustomChapterNum] = useState<string>('')

  // 从后端加载伏笔数据
  useEffect(() => {
    loadForeshadowingFromBackend()
  }, [])

  // 从 store 的 chapters 同步最新章节号
  useEffect(() => {
    if (chapters.length > 0) {
      const max = Math.max(...chapters.map((c) => c.chapter_number || 0))
      if (max > 0) setLatestChapter(max)
    }
  }, [chapters])

  // 当前章节号（最新一章）
  const currentChapter = latestChapter

  // 统计数据
  const stats = {
    total: foreshadowing.length,
    open: foreshadowing.filter((fs) => fs.status === 'open').length,
    partially_resolved: foreshadowing.filter((fs) => fs.status === 'partially_resolved').length,
    resolved: foreshadowing.filter((fs) => fs.status === 'resolved').length,
    abandoned: foreshadowing.filter((fs) => fs.status === 'abandoned').length,
    byScale: {
      small: foreshadowing.filter((fs) => fs.scale === 'small').length,
      medium: foreshadowing.filter((fs) => fs.scale === 'medium').length,
      large: foreshadowing.filter((fs) => fs.scale === 'large').length,
    },
    byPriority: {
      high: foreshadowing.filter((fs) => fs.priority === 'high').length,
      medium: foreshadowing.filter((fs) => fs.priority === 'medium').length,
      low: foreshadowing.filter((fs) => fs.priority === 'low').length,
    },
  }

  // 扫描指定章节的伏笔
  const handleScanChapter = async (chapterNumber: number) => {
    // 先检查 store 中是否存在该章节
    if (!chapters.some((c) => c.chapter_number === chapterNumber)) {
      alert(`未找到第 ${chapterNumber} 章，请先生成该章节`)
      return
    }

    setIsScanning(true)
    setSelectedChapter(chapterNumber)

    try {
      const chapterData = await fetchChapterContent(chapterNumber)
      const content = (chapterData as any)?.content
      if (!content) {
        alert(`第 ${chapterNumber} 章内容为空`)
        return
      }

      const result = await detectForeshadowing(content, chapterNumber, plot as any)

      // 后端已自动保存，重新加载
      await loadForeshadowingFromBackend()

      if (result.count > 0) {
        alert(`扫描完成：在第 ${chapterNumber} 章中发现 ${result.count} 个伏笔`)
      } else {
        alert('扫描完成：未发现新伏笔')
      }
    } catch (error) {
      console.error('伏笔扫描失败:', error)
      alert('扫描失败：伏笔检测出错，请稍后重试')
    } finally {
      setIsScanning(false)
      setSelectedChapter(null)
    }
  }

  // 批量扫描最近 N 章
  const handleScanRecent = async (count: number) => {
    if (chapters.length === 0) {
      alert('没有找到已生成的章节')
      return
    }

    setIsScanning(true)

    try {
      // 从 store 取最近 N 章（按章节号倒序）
      const recentChapters = [...chapters]
        .sort((a, b) => (b.chapter_number || 0) - (a.chapter_number || 0))
        .slice(0, count)

      let totalDetected = 0
      let scannedCount = 0

      for (const ch of recentChapters) {
        const chapterNumber = ch.chapter_number
        if (!chapterNumber) continue

        try {
          const chapterData = await fetchChapterContent(chapterNumber)
          const content = (chapterData as any)?.content
          if (!content) {
            console.warn(`第 ${chapterNumber} 章内容为空，跳过`)
            continue
          }

          const result = await detectForeshadowing(content, chapterNumber, plot as any)

          if (result.count > 0) {
            totalDetected += result.count
          }
          scannedCount++
        } catch (error) {
          console.error(`扫描第 ${chapterNumber} 章失败:`, error)
        }
      }

      // 批量扫描完成后重新加载
      await loadForeshadowingFromBackend()
      alert(`批量扫描完成：扫描了 ${scannedCount} 章，发现 ${totalDetected} 个伏笔`)
    } catch (error) {
      console.error('批量扫描失败:', error)
      alert('批量扫描失败，请稍后重试')
    } finally {
      setIsScanning(false)
    }
  }

  // 通用卡片样式
  const cardCls = 'bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.2)]'

  return (
    <div className="container mx-auto py-6 px-4 max-w-7xl">
      {/* 页面标题 */}
      <div className="mb-6">
        <h1 className="text-3xl font-bold text-[#1D1D1F] dark:text-white">
          伏笔管理
        </h1>
        <p className="text-[#86868B] dark:text-[#98989D] mt-2">
          追踪和管理小说中的伏笔，确保剧情连贯性和伏笔回收
        </p>
      </div>

      {/* 统计卡片 */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <Card className={cardCls}>
          <CardHeader className="pb-2">
            <CardDescription className="text-[#86868B] dark:text-[#98989D]">总计伏笔</CardDescription>
            <CardTitle className="text-3xl text-[#1D1D1F] dark:text-white">{stats.total}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex gap-2">
              <Badge variant="outline" className="dark:border-gray-600">小: {stats.byScale.small}</Badge>
              <Badge variant="outline" className="dark:border-gray-600">中: {stats.byScale.medium}</Badge>
              <Badge variant="outline" className="dark:border-gray-600">大: {stats.byScale.large}</Badge>
            </div>
          </CardContent>
        </Card>

        <Card className={cardCls}>
          <CardHeader className="pb-2">
            <CardDescription className="text-[#86868B] dark:text-[#98989D]">进行中</CardDescription>
            <CardTitle className="text-3xl text-yellow-600 dark:text-yellow-400">{stats.open + stats.partially_resolved}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex gap-2">
              <Badge className="bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300">高: {stats.byPriority.high}</Badge>
              <Badge className="bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300">中: {stats.byPriority.medium}</Badge>
              <Badge className="bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-300">低: {stats.byPriority.low}</Badge>
            </div>
          </CardContent>
        </Card>

        <Card className={cardCls}>
          <CardHeader className="pb-2">
            <CardDescription className="text-[#86868B] dark:text-[#98989D]">已回收</CardDescription>
            <CardTitle className="text-3xl text-green-600 dark:text-green-400">{stats.resolved}</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-[#86868B] dark:text-[#98989D]">
              回收率: {stats.total > 0 ? Math.round((stats.resolved / stats.total) * 100) : 0}%
            </p>
          </CardContent>
        </Card>

        <Card className={cardCls}>
          <CardHeader className="pb-2">
            <CardDescription className="text-[#86868B] dark:text-[#98989D]">已放弃</CardDescription>
            <CardTitle className="text-3xl text-gray-500 dark:text-gray-400">{stats.abandoned}</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-[#86868B] dark:text-[#98989D]">
              {stats.abandoned > 0 ? '需要清理' : '暂无'}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* 快捷操作 */}
      <Card className={`${cardCls} mb-6`}>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-[#1D1D1F] dark:text-white">
            <Sparkles className="h-5 w-5 text-[#007AFF] dark:text-[#64D2FF]" />
            快捷操作
          </CardTitle>
          <CardDescription className="text-[#86868B] dark:text-[#98989D]">
            扫描章节内容，自动检测新伏笔
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-3">
            <Button
              onClick={() => handleScanChapter(currentChapter)}
              disabled={isScanning}
            >
              {isScanning && selectedChapter === currentChapter ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <Target className="h-4 w-4 mr-2" />
              )}
              扫描最新章节（第{currentChapter}章）
            </Button>

            <Button
              onClick={() => handleScanRecent(5)}
              disabled={isScanning}
            >
              {isScanning ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <BookOpen className="h-4 w-4 mr-2" />
              )}
              扫描最近5章
            </Button>

            <Button
              onClick={() => handleScanRecent(10)}
              disabled={isScanning}
            >
              {isScanning ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <BookOpen className="h-4 w-4 mr-2" />
              )}
              扫描最近10章
            </Button>

            <div className="flex items-center gap-2">
              <Input
                type="number"
                placeholder="章节号"
                value={customChapterNum}
                onChange={(e) => setCustomChapterNum(e.target.value)}
                className="w-24"
                min={1}
                disabled={isScanning}
              />
              <Button
                onClick={() => {
                  const num = parseInt(customChapterNum)
                  if (num > 0) {
                    handleScanChapter(num)
                  } else {
                    alert('请输入有效的章节号')
                  }
                }}
                disabled={isScanning || !customChapterNum}
              >
                {isScanning ? (
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                ) : (
                  <Target className="h-4 w-4 mr-2" />
                )}
                扫描指定章节
              </Button>
            </div>
          </div>

          {isScanning && (
            <div className="mt-4 flex items-center gap-2 text-sm text-[#86868B] dark:text-[#98989D]">
              <Loader2 className="h-4 w-4 animate-spin" />
              正在扫描中，请稍候...
            </div>
          )}
        </CardContent>
      </Card>

      {/* 伏笔提醒 */}
      {(stats.open + stats.partially_resolved) > 0 && (
        <Card className={`${cardCls} mb-6 border-yellow-200 dark:border-yellow-800 bg-yellow-50 dark:bg-yellow-950/30`}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-yellow-800 dark:text-yellow-300">
              <AlertTriangle className="h-5 w-5" />
              伏笔回收提醒
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {foreshadowing
                .filter((fs) => fs.status === 'open' || fs.status === 'partially_resolved')
                .sort((a, b) => {
                  const priOrder: Record<string, number> = { high: 0, medium: 1, low: 2 }
                  return (priOrder[a.priority] ?? 1) - (priOrder[b.priority] ?? 1)
                })
                .slice(0, 5)
                .map((fs) => {
                  const chaptersSince = currentChapter - fs.planted_chapter
                  const isOverdue =
                    (fs.scale === 'small' && chaptersSince > 30) ||
                    (fs.scale === 'medium' && chaptersSince > 50) ||
                    (fs.scale === 'large' && chaptersSince > 100)

                  return (
                    <div
                      key={fs.id}
                      className={`flex items-center justify-between p-3 rounded-lg ${
                        isOverdue
                          ? 'bg-red-100 dark:bg-red-950/30 border border-red-200 dark:border-red-800'
                          : 'bg-white dark:bg-[#1C1C1E] border border-black/[0.06] dark:border-white/[0.06]'
                      }`}
                    >
                      <div className="flex-1">
                        <p className="text-sm font-medium text-[#1D1D1F] dark:text-white">{fs.content.slice(0, 50)}...</p>
                        <p className="text-xs text-[#86868B] dark:text-[#98989D] mt-1">
                          第{fs.planted_chapter}章埋设 · 已过 {chaptersSince} 章
                        </p>
                      </div>
                      <div className="flex gap-2">
                        <Badge
                          className={
                            fs.scale === 'small'
                              ? 'bg-blue-100 dark:bg-blue-900/30 text-blue-800 dark:text-blue-300'
                              : fs.scale === 'medium'
                              ? 'bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-300'
                              : 'bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300'
                          }
                        >
                          {fs.scale === 'small' ? '小' : fs.scale === 'medium' ? '中' : '大'}
                        </Badge>
                        {isOverdue && (
                          <Badge className="bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-300">超期</Badge>
                        )}
                      </div>
                    </div>
                  )
                })}

              {(stats.open + stats.partially_resolved) > 5 && (
                <p className="text-sm text-[#86868B] dark:text-[#98989D]">
                  还有 {stats.open + stats.partially_resolved - 5} 个进行中的伏笔...
                </p>
              )}
            </div>
          </CardContent>
        </Card>
      )}

      {/* 伏笔管理面板 */}
      <ForeshadowingPanel
        foreshadowing={foreshadowing}
        onAdd={addForeshadowing}
        onUpdate={updateForeshadowing}
        onDelete={deleteForeshadowing}
        onResolve={resolveForeshadowing}
        plot={plot}
        currentChapter={currentChapter}
      />
    </div>
  )
}
