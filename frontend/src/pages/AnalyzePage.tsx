import { useState, useEffect, useCallback } from 'react'
import {
  analyzeText,
  analyzeBook,
  saveAnalysisReport,
  listAnalysisReports,
  setAnalysisReportSelected,
  deleteAnalysisReport,
  type AnalysisReportSummary,
} from '../services/api'
import { Button } from '../components/ui/button'
import { Input } from '../components/ui/input'
import { Textarea } from '../components/ui/textarea'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card'
import { Loader2, Sparkles, BookOpen, BarChart3, Zap, Save, Check, Trash2, Library } from 'lucide-react'

export default function AnalyzePage() {
  const [text, setText] = useState('')
  const [sourceTitle, setSourceTitle] = useState('')
  const [mode, setMode] = useState<'snippet' | 'book'>('snippet')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [report, setReport] = useState<any>(null)
  const [saved, setSaved] = useState(false)
  const [library, setLibrary] = useState<AnalysisReportSummary[]>([])

  const loadLibrary = useCallback(async () => {
    try {
      const { reports } = await listAnalysisReports()
      setLibrary(reports)
    } catch {
      // 静默失败
    }
  }, [])

  useEffect(() => {
    loadLibrary()
  }, [loadLibrary])

  const handleAnalyze = async () => {
    const minChars = mode === 'book' ? 500 : 200
    if (text.length < minChars) {
      setError(`参考文本至少需要 ${minChars} 字`)
      return
    }
    setLoading(true)
    setError('')
    setReport(null)
    setSaved(false)
    try {
      const result = mode === 'book'
        ? await analyzeBook(text, sourceTitle)
        : await analyzeText(text, sourceTitle)
      setReport(result)
    } catch (err: any) {
      setError(err.message || '分析失败')
    } finally {
      setLoading(false)
    }
  }

  const handleSave = async () => {
    if (!report) return
    try {
      await saveAnalysisReport(sourceTitle, report)
      setSaved(true)
      loadLibrary()
    } catch (err: any) {
      setError(err.message || '保存失败')
    }
  }

  const handleToggleSelect = async (id: string, currentSelected: boolean) => {
    try {
      await setAnalysisReportSelected(id, !currentSelected)
      loadLibrary()
    } catch {
      // 静默失败
    }
  }

  const handleDelete = async (id: string) => {
    try {
      await deleteAnalysisReport(id)
      loadLibrary()
    } catch {
      // 静默失败
    }
  }

  const selectedCount = library.filter((r) => r.selected).length

  return (
    <div className="flex h-full overflow-hidden">
      {/* ── 左栏：分析库 ── */}
      <div className="w-64 border-r border-gray-200 dark:border-gray-700 flex flex-col overflow-hidden">
        <div className="px-4 pt-4 pb-3 border-b border-gray-200 dark:border-gray-700">
          <div className="flex items-center gap-2">
            <Library className="w-4 h-4 text-gray-600 dark:text-gray-400" />
            <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-100">分析库</h3>
          </div>
          <p className="text-[10px] text-gray-400 dark:text-gray-500 mt-1">
            勾选后自动注入到章节生成
            {selectedCount > 0 && (
              <span className="ml-1 text-blue-500">· 已选 {selectedCount} 本</span>
            )}
          </p>
        </div>
        <div className="flex-1 overflow-y-auto px-3 py-2 space-y-1.5">
          {library.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-32 text-gray-400 dark:text-gray-600">
              <Library className="w-8 h-8 mb-2 opacity-30" />
              <p className="text-xs">暂无分析报告</p>
              <p className="text-[10px] mt-0.5">分析后点击保存</p>
            </div>
          ) : (
            library.map((r) => (
              <div
                key={r.id}
                className={`flex items-start gap-2.5 p-2.5 rounded-lg cursor-pointer transition-colors ${
                  r.selected
                    ? 'bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800'
                    : 'bg-gray-50 dark:bg-gray-800/50 hover:bg-gray-100 dark:hover:bg-gray-800 border border-transparent'
                }`}
                onClick={() => handleToggleSelect(r.id, r.selected)}
              >
                <div
                  className={`w-4 h-4 rounded border flex items-center justify-center flex-shrink-0 mt-0.5 ${
                    r.selected
                      ? 'bg-blue-500 border-blue-500'
                      : 'border-gray-300 dark:border-gray-600'
                  }`}
                >
                  {r.selected && <Check className="w-3 h-3 text-white" />}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium text-gray-800 dark:text-gray-200 truncate">
                    {r.source_title || '未命名'}
                  </div>
                  {r.genre_tags?.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-1">
                      {r.genre_tags.slice(0, 3).map((tag, i) => (
                        <span
                          key={i}
                          className="px-1.5 py-0 text-[10px] rounded bg-gray-200 dark:bg-gray-700 text-gray-600 dark:text-gray-400"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                  {r.summary && (
                    <p className="text-[11px] text-gray-400 dark:text-gray-500 mt-1 line-clamp-2 leading-relaxed">
                      {r.summary}
                    </p>
                  )}
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    handleDelete(r.id)
                  }}
                  className="text-gray-400 hover:text-red-500 flex-shrink-0 mt-0.5"
                  title="删除"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* ── 中栏：输入区 ── */}
      <div className="w-80 border-r border-gray-200 dark:border-gray-700 p-4 flex flex-col gap-3 overflow-y-auto">
        <div>
          <h2 className="text-base font-semibold text-gray-800 dark:text-gray-100">拆文分析</h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
            粘贴参考文本，AI 深度拆解结构、钩子、情绪曲线
          </p>
        </div>

        {/* 模式切换 */}
        <div className="flex rounded-lg bg-gray-100 dark:bg-gray-800 p-0.5">
          <button
            onClick={() => setMode('snippet')}
            className={`flex-1 text-xs py-1.5 rounded-md transition-colors ${
              mode === 'snippet'
                ? 'bg-white dark:bg-gray-700 text-gray-800 dark:text-gray-200 shadow-sm'
                : 'text-gray-500 dark:text-gray-400'
            }`}
          >
            片段分析
          </button>
          <button
            onClick={() => setMode('book')}
            className={`flex-1 text-xs py-1.5 rounded-md transition-colors ${
              mode === 'book'
                ? 'bg-white dark:bg-gray-700 text-gray-800 dark:text-gray-200 shadow-sm'
                : 'text-gray-500 dark:text-gray-400'
            }`}
          >
            整本书分析
          </button>
        </div>
        {mode === 'book' && (
          <p className="text-[10px] text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-900/20 rounded px-2 py-1.5">
            整本书模式：自动切分章节 → 逐章摘要 → 黄金三章深度拆解 → 角色/文风/钩子分析
          </p>
        )}
        <Input
          placeholder="来源标题（可选）"
          value={sourceTitle}
          onChange={(e) => setSourceTitle(e.target.value)}
          className="text-sm"
        />
        <Textarea
          placeholder="粘贴参考文本（至少 200 字）..."
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="flex-1 min-h-[300px] text-sm resize-none"
        />
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-400 dark:text-gray-500">{text.length} 字</span>
          {text.length >= (mode === 'book' ? 500 : 200) && (
            <span className="text-xs text-green-500">✓ 可分析</span>
          )}
        </div>
        <Button
          onClick={handleAnalyze}
          disabled={loading || text.length < (mode === 'book' ? 500 : 200)}
          className="w-full"
        >
          {loading ? (
            <>
              <Loader2 className="w-4 h-4 mr-2 animate-spin" /> {mode === 'book' ? '整本书分析中...' : '分析中...'}
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4 mr-2" /> {mode === 'book' ? '开始整本书分析' : '开始分析'}
            </>
          )}
        </Button>
        {error && (
          <div className="text-sm text-red-500 bg-red-50 dark:bg-red-900/20 rounded p-2">
            {error}
          </div>
        )}
      </div>

      {/* ── 右栏：报告区 ── */}
      <div className="flex-1 p-6 overflow-y-auto">
        {!report ? (
          <div className="flex flex-col items-center justify-center h-full text-gray-400 dark:text-gray-600">
            <BookOpen className="w-16 h-16 mb-4 opacity-30" />
            <p className="text-sm">在中间栏粘贴参考文本，开始拆文分析</p>
            <p className="text-xs mt-1 text-gray-400">分析后可保存到左侧分析库，勾选后自动注入生成</p>
          </div>
        ) : (
          <div className="space-y-4 max-w-3xl">
            {/* 标题 + 保存 */}
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-gray-800 dark:text-gray-100">
                《{sourceTitle || '未命名'}》拆文报告
              </h3>
              <Button
                onClick={handleSave}
                disabled={saved}
                variant={saved ? 'outline' : 'default'}
                size="sm"
              >
                {saved ? (
                  <>
                    <Check className="w-4 h-4 mr-1" /> 已保存到分析库
                  </>
                ) : (
                  <>
                    <Save className="w-4 h-4 mr-1" /> 保存到分析库
                  </>
                )}
              </Button>
            </div>

            {/* 总评 */}
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm flex items-center gap-2">
                  <BookOpen className="w-4 h-4" /> 拆文总评
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-gray-700 dark:text-gray-300 leading-relaxed">
                  {report.summary}
                </p>
                {report.total_chapters && (
                  <p className="text-xs text-gray-400 dark:text-gray-500 mt-2">
                    共 {report.total_chapters} 章 · {report.total_chars?.toLocaleString()} 字
                  </p>
                )}
                {report.genre_tags?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 mt-3">
                    {report.genre_tags.map((tag: string, i: number) => (
                      <span
                        key={i}
                        className="px-2.5 py-0.5 text-xs rounded-full bg-blue-100 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* 整本书模式：章节摘要列表 */}
            {report.chapter_summaries?.length > 0 && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <BookOpen className="w-4 h-4" /> 章节摘要 ({report.chapter_summaries.length} 章)
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2 max-h-64 overflow-y-auto">
                    {report.chapter_summaries.map((s: any, i: number) => (
                      <div
                        key={i}
                        className="text-xs border-l-2 border-gray-200 dark:border-gray-700 pl-2.5 py-1"
                      >
                        <span className="font-medium text-gray-700 dark:text-gray-300">
                          第{s.chapter}章
                          {s.title && ` ${s.title}`}
                        </span>
                        {s.char_count && (
                          <span className="text-gray-400 ml-1">({s.char_count}字)</span>
                        )}
                        {s.summary && (
                          <p className="text-gray-500 dark:text-gray-400 mt-0.5 leading-relaxed">
                            {s.summary}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* 整本书模式：角色档案 */}
            {report.characters?.length > 0 && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <Zap className="w-4 h-4" /> 角色档案 ({report.characters.length})
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-2 gap-2">
                    {report.characters.map((c: any, i: number) => (
                      <div
                        key={i}
                        className="p-2 rounded-lg bg-gray-50 dark:bg-gray-800/50 text-xs"
                      >
                        <div className="font-medium text-gray-800 dark:text-gray-200">
                          {c.name}
                          {c.role && (
                            <span className="ml-1 text-gray-400">({c.role})</span>
                          )}
                        </div>
                        {c.personality && (
                          <p className="text-gray-500 dark:text-gray-400 mt-0.5">
                            {c.personality}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* 钩子技法 */}
            {report.hook_techniques?.length > 0 && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <Zap className="w-4 h-4" /> 钩子技法 ({report.hook_techniques.length})
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    {report.hook_techniques.map((h: any, i: number) => (
                      <div key={i} className="border-l-2 border-amber-400 pl-3">
                        <div className="text-sm font-medium text-gray-800 dark:text-gray-200">
                          {h.name}
                        </div>
                        <div className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                          {h.description}
                        </div>
                        {h.example && (
                          <div className="text-xs text-gray-400 dark:text-gray-500 italic mt-1 bg-gray-50 dark:bg-gray-800/50 rounded px-2 py-1">
                            "{h.example}"
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* 情绪曲线 */}
            {report.emotional_curve?.length > 0 && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <BarChart3 className="w-4 h-4" /> 情绪曲线
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="flex items-end gap-1 h-28">
                    {report.emotional_curve.map((ep: any, i: number) => {
                      const height = Math.abs(ep.score) * 10
                      const color = ep.score >= 0 ? 'bg-emerald-400' : 'bg-rose-400'
                      return (
                        <div key={i} className="flex flex-col items-center flex-1 min-w-0">
                          <div
                            className={`w-full ${color} rounded-t`}
                            style={{ height: `${height}%` }}
                          />
                          <span className="text-[9px] text-gray-400 mt-1 truncate w-full text-center">
                            {ep.chapter}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                  <div className="flex flex-wrap gap-2 mt-3">
                    {report.emotional_curve.slice(0, 6).map((ep: any, i: number) => (
                      <span
                        key={i}
                        className="text-[10px] text-gray-500 dark:text-gray-400"
                      >
                        第{ep.chapter}章: {ep.emotion} ({ep.score > 0 ? '+' : ''}
                        {ep.score})
                      </span>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* 文风特征 */}
            {report.writing_style && Object.keys(report.writing_style).length > 0 && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">文风特征</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-3 gap-3">
                    {Object.entries(report.writing_style).map(([key, val]) => (
                      <div key={key} className="text-xs">
                        <span className="text-gray-400 dark:text-gray-500">{key}: </span>
                        <span className="text-gray-700 dark:text-gray-300 font-medium">
                          {String(val)}
                        </span>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* 可复用套路 */}
            {report.reusable_patterns?.length > 0 && (
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">可复用套路</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-1.5">
                    {report.reusable_patterns.map((p: string, i: number) => (
                      <li
                        key={i}
                        className="text-sm text-gray-700 dark:text-gray-300 flex items-start gap-2"
                      >
                        <span className="text-amber-500 mt-0.5 flex-shrink-0">•</span>
                        <span>{p}</span>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
