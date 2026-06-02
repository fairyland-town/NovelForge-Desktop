import { useState, useEffect } from 'react'
import { Key, FolderOpen, Cpu, Info, ExternalLink, Check, Eye, EyeOff, AlertTriangle, ShieldCheck } from 'lucide-react'
import { getApiBase } from '../lib/tauri'
import { getStorageConfig, setStorageConfig } from '../services/api'

const inputCls =
  'bg-black/[0.02] dark:bg-[#1C1C1E] border border-black/[0.12] dark:border-white/[0.1] text-[#1D1D1F] dark:text-white placeholder:text-[#86868B] dark:placeholder:text-[#98989D] rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:border-[#007AFF] dark:focus:border-[#64D2FF] focus:ring-4 focus:ring-[#007AFF]/10 dark:focus:ring-[#64D2FF]/20 transition-all w-full'

const cardCls = 'bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.06] shadow-[0_1px_3px_rgba(0,0,0,0.08),0_4px_12px_rgba(0,0,0,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.2)]'

const MODELS = [
  { value: 'deepseek-v4-flash', label: 'DeepSeek V4 Flash', provider: 'DeepSeek', defaultUrl: 'https://platform.deepseek.com/api_keys', base: 'https://api.deepseek.com' },
  { value: 'deepseek-v4-pro', label: 'DeepSeek V4 Pro', provider: 'DeepSeek', defaultUrl: 'https://platform.deepseek.com/api_keys', base: 'https://api.deepseek.com' },
  { value: 'gpt-4o', label: 'GPT-4o', provider: 'OpenAI', defaultUrl: 'https://platform.openai.com/api-keys', base: 'https://api.openai.com/v1' },
  { value: 'gpt-4o-mini', label: 'GPT-4o Mini', provider: 'OpenAI', defaultUrl: 'https://platform.openai.com/api-keys', base: 'https://api.openai.com/v1' },
  { value: 'claude-sonnet-4-6', label: 'Claude Sonnet', provider: 'Anthropic', defaultUrl: 'https://console.anthropic.com/api-keys', base: 'https://api.anthropic.com/v1' },
]

/** 自动移除 URL 末尾多余的斜杠 */
function trimTrailingSlash(url: string): string {
  return url.replace(/\/+$/, '')
}

export default function SettingsPage() {
  const [apiKey, setApiKey] = useState('')
  const [apiKeyMasked, setApiKeyMasked] = useState('')
  const [showKey, setShowKey] = useState(false)
  const [baseUrl, setBaseUrl] = useState('')
  const [modelName, setModelName] = useState('')
  const [keyUrl, setKeyUrl] = useState('')
  const [saved, setSaved] = useState(false)
  const [loading, setLoading] = useState(true)
  const [savedProvider, setSavedProvider] = useState('')
  const [providerChanged, setProviderChanged] = useState(false)
  const [useFullUrl, setUseFullUrl] = useState(false)

  // 存储路径状态
  const [storageRoot, setStorageRoot] = useState('')
  const [storageIsDefault, setStorageIsDefault] = useState(true)
  const [storageInput, setStorageInput] = useState('')
  const [storageSaved, setStorageSaved] = useState(false)
  const [storageLoading, setStorageLoading] = useState(true)

  // 章节审核开关
  const [reviewEnabled, setReviewEnabled] = useState(true)
  const [reviewLoading, setReviewLoading] = useState(true)

  const apiBase = getApiBase()

  useEffect(() => {
    fetch(`${apiBase}/api/config`, {
      headers: { 'X-Workspace-ID': localStorage.getItem('novel_active_project') ?? '' },
    })
      .then((r) => r.json())
      .then((data) => {
        setApiKeyMasked(data.llm_api_key_masked ?? '')
        setBaseUrl(data.llm_base_url ?? '')
        setModelName(data.llm_model_name ?? '')
        const model = MODELS.find((m) => m.value === data.llm_model_name)
        setKeyUrl(model?.defaultUrl ?? '')
        setSavedProvider(model?.provider ?? '')
        setReviewEnabled((data.review_enabled ?? 'True') === 'True')
      })
      .catch(() => {})
      .finally(() => { setLoading(false); setReviewLoading(false) })

    // 加载存储配置
    getStorageConfig()
      .then((data) => {
        setStorageRoot(data.storage_root)
        setStorageInput(data.storage_root)
        setStorageIsDefault(data.is_default)
      })
      .catch(() => {})
      .finally(() => setStorageLoading(false))
  }, [apiBase])

  const handleModelChange = (val: string) => {
    setModelName(val)
    const model = MODELS.find((m) => m.value === val)
    if (model) {
      setBaseUrl(model.base)
      setKeyUrl(model.defaultUrl)
      setProviderChanged(model.provider !== savedProvider)
    }
  }

  const handleSave = async () => {
    // 保存前自动修正 URL 尾部斜杠
    const cleanUrl = trimTrailingSlash(baseUrl)
    if (cleanUrl !== baseUrl) setBaseUrl(cleanUrl)

    const body: Record<string, string> = {}
    if (apiKey.trim()) body.llm_api_key = apiKey.trim()
    if (cleanUrl.trim()) body.llm_base_url = cleanUrl.trim()
    if (modelName.trim()) body.llm_model_name = modelName.trim()

    try {
      const res = await fetch(`${apiBase}/api/config`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Workspace-ID': localStorage.getItem('novel_active_project') ?? '',
        },
        body: JSON.stringify(body),
      })
      if (res.ok) {
        setSaved(true)
        setApiKey('')
        setProviderChanged(false)
        const newModel = MODELS.find((m) => m.value === modelName)
        if (newModel) setSavedProvider(newModel.provider)
        const configRes = await fetch(`${apiBase}/api/config`, {
          headers: { 'X-Workspace-ID': localStorage.getItem('novel_active_project') ?? '' },
        })
        const configData = await configRes.json()
        setApiKeyMasked(configData.llm_api_key_masked ?? '')
        setTimeout(() => setSaved(false), 2000)
      }
    } catch {}
  }

  const currentModel = MODELS.find((m) => m.value === modelName)

  const handleStorageSave = async () => {
    if (!storageInput.trim()) return
    try {
      const res = await setStorageConfig(storageInput.trim())
      setStorageRoot(res.storage_root)
      setStorageInput(res.storage_root)
      setStorageIsDefault(false)
      setStorageSaved(true)
      setTimeout(() => setStorageSaved(false), 2000)
    } catch {}
  }

  const handleBrowseFolder = async () => {
    try {
      const { open } = await import('@tauri-apps/plugin-dialog')
      const selected = await open({
        directory: true,
        multiple: false,
        title: '选择存储根目录',
      })
      if (selected) {
        setStorageInput(selected as string)
      }
    } catch (e) {
      console.warn('文件夹选择失败:', e)
    }
  }

  const handleReviewToggle = async (val: boolean) => {
    setReviewEnabled(val)
    try {
      const res = await fetch(`${apiBase}/api/config/review_toggle`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Workspace-ID': localStorage.getItem('novel_active_project') ?? '',
        },
        body: JSON.stringify({ review_enabled: val }),
      })
      if (!res.ok) {
        // 回滚
        setReviewEnabled(!val)
      }
    } catch {
      setReviewEnabled(!val)
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-[#1D1D1F] dark:text-white">本地设置</h1>
        <p className="text-sm text-[#86868B] dark:text-[#98989D] mt-1">配置 API 密钥、模型和存储选项</p>
      </div>

      {/* ── 模型选择 ── */}
      <div className={`${cardCls} p-6 space-y-4`}>
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#AF52DE]/10 text-[#AF52DE]"><Cpu className="w-5 h-5" /></div>
          <div>
            <h2 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">模型选择</h2>
            <p className="text-[#86868B] dark:text-[#98989D] text-sm">选择用于 AI 生成的 LLM 模型</p>
          </div>
        </div>
        <select className={inputCls} value={modelName} onChange={(e) => handleModelChange(e.target.value)} disabled={loading}>
          {MODELS.map((m) => (
            <option key={m.value} value={m.value}>{m.label} — {m.provider}</option>
          ))}
        </select>

        {providerChanged && (
          <div className="flex items-start gap-2 p-3 bg-[#FF9500]/[0.08] dark:bg-[#FF9500]/[0.12] border border-[#FF9500]/20 rounded-xl animate-fadeIn">
            <AlertTriangle className="w-4 h-4 text-[#FF9500] flex-shrink-0 mt-0.5" />
            <p className="text-xs text-[#FF9500]">已切换服务商，请更新下方的 API Key（不同服务商的 Key 不通用）</p>
          </div>
        )}

        {/* ── API Base URL ── */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-xs font-medium text-[#86868B] dark:text-[#98989D]">API Base URL</label>
            <button
              type="button"
              onClick={() => setUseFullUrl(!useFullUrl)}
              className="flex items-center gap-2 group"
            >
              <span className="text-[11px] text-[#86868B] dark:text-[#98989D] group-hover:text-[#1D1D1F] dark:group-hover:text-white transition-colors">
                完整 URL
              </span>
              <div className={`relative w-9 h-5 rounded-full transition-colors duration-200 ${
                useFullUrl
                  ? 'bg-[#007AFF] dark:bg-[#0A84FF]'
                  : 'bg-black/[0.1] dark:bg-white/[0.15]'
              }`}>
                <div className={`absolute top-0.5 w-4 h-4 rounded-full bg-white shadow-sm transition-transform duration-200 ${
                  useFullUrl ? 'translate-x-[18px]' : 'translate-x-0.5'
                }`} />
              </div>
            </button>
          </div>
          {useFullUrl ? (
            <input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              onBlur={() => setBaseUrl(trimTrailingSlash(baseUrl))}
              placeholder="https://api.example.com/v1/chat/completions"
              className={inputCls}
            />
          ) : (
            <input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              onBlur={() => setBaseUrl(trimTrailingSlash(baseUrl))}
              placeholder="https://api.example.com/v1"
              className={inputCls}
            />
          )}
          <p className="text-[11px] text-[#86868B] dark:text-[#98989D]/60 mt-1">
            {useFullUrl ? '输入完整的 API 请求地址' : '输入 API 服务的基础地址，末尾斜杠会自动移除'}
          </p>
        </div>

        {/* ── API Key 获取地址（只读） ── */}
        <div>
          <label className="block text-xs font-medium text-[#86868B] dark:text-[#98989D] mb-1.5">API Key 获取地址</label>
          <div className="flex gap-2">
            <input
              value={keyUrl}
              readOnly
              placeholder="选择模型后自动填充"
              className={`flex-1 ${inputCls} opacity-70 cursor-default`}
            />
            {keyUrl && (
              <a href={keyUrl} target="_blank" rel="noopener noreferrer"
                className="flex items-center gap-1.5 px-3 py-2.5 bg-black/[0.02] dark:bg-white/[0.04] border border-black/[0.12] dark:border-white/[0.1] rounded-xl text-[#007AFF] dark:text-[#64D2FF] text-sm hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors flex-shrink-0"
              >
                打开 <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        </div>
      </div>

      {/* ── API Key ── */}
      <div className={`${cardCls} p-6 space-y-4`}>
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#FF9500]/10 text-[#FF9500]"><Key className="w-5 h-5" /></div>
          <div>
            <h2 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">API Key</h2>
            <p className="text-[#86868B] dark:text-[#98989D] text-sm">
              {currentModel ? `${currentModel.provider} 的 API 密钥` : 'LLM 服务的 API 密钥'}
            </p>
          </div>
        </div>

        {apiKeyMasked && (
          <div className="flex items-center gap-2 p-3 bg-black/[0.02] dark:bg-white/[0.04] rounded-xl border border-black/[0.06] dark:border-white/[0.08]">
            <Key className="w-4 h-4 text-[#86868B] dark:text-[#98989D] flex-shrink-0" />
            <span className="text-sm font-mono text-[#1D1D1F] dark:text-white flex-1">{apiKeyMasked}</span>
            <span className="text-[11px] bg-[#34C759]/10 text-[#34C759] px-2 py-0.5 rounded-full font-medium">已配置</span>
          </div>
        )}

        <div className="relative">
          <input
            type={showKey ? 'text' : 'password'}
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="输入新的 API Key（留空则不更新）"
            className={`pr-10 ${inputCls}`}
          />
          <button type="button" onClick={() => setShowKey(!showKey)}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-[#86868B] dark:text-[#98989D] hover:text-[#1D1D1F] dark:hover:text-white transition-colors"
          >
            {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        </div>

        <button onClick={handleSave}
          disabled={!apiKey.trim() && !baseUrl.trim()}
          className="bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white shadow-sm font-medium rounded-xl text-sm px-5 py-2.5 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {saved ? <span className="flex items-center gap-1.5"><Check className="w-4 h-4" /> 已保存</span> : '保存配置'}
        </button>

        <p className="text-xs text-[#86868B] dark:text-[#98989D]">
          配置保存到后端 .env 文件，重启后依然生效。
        </p>
      </div>

      {/* ── 存储路径 ── */}
      <div className={`${cardCls} p-6 space-y-4`}>
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#007AFF]/10 dark:bg-[#0A84FF]/15 text-[#007AFF] dark:text-[#64D2FF]"><FolderOpen className="w-5 h-5" /></div>
          <div>
            <h2 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">存储路径</h2>
            <p className="text-[#86868B] dark:text-[#98989D] text-sm">小说数据和草稿的存储位置</p>
          </div>
        </div>

        {/* 当前路径显示 */}
        <div className="flex items-center gap-3 p-3 bg-black/[0.02] dark:bg-white/[0.04] rounded-xl border border-black/[0.06] dark:border-white/[0.08]">
          <FolderOpen className="w-4 h-4 text-[#86868B] dark:text-[#98989D]" />
          <span className="text-sm text-[#1D1D1F] dark:text-white font-mono flex-1">
            {storageLoading ? '加载中...' : storageRoot}
          </span>
          {storageIsDefault && (
            <span className="text-[11px] bg-black/[0.04] dark:bg-white/[0.08] text-[#86868B] dark:text-[#98989D] px-2 py-0.5 rounded-full font-medium">默认</span>
          )}
        </div>

        {/* 修改路径 */}
        <div>
          <label className="block text-xs font-medium text-[#86868B] dark:text-[#98989D] mb-1.5">修改存储路径</label>
          <div className="flex gap-2">
            <input
              value={storageInput}
              onChange={(e) => setStorageInput(e.target.value)}
              placeholder="D:\小说数据"
              className={`flex-1 ${inputCls}`}
            />
            <button
              onClick={handleBrowseFolder}
              className="flex items-center gap-1.5 px-3 py-2.5 bg-black/[0.02] dark:bg-white/[0.04] border border-black/[0.12] dark:border-white/[0.1] rounded-xl text-[#007AFF] dark:text-[#64D2FF] text-sm hover:bg-black/[0.04] dark:hover:bg-white/[0.06] transition-colors flex-shrink-0"
            >
              <FolderOpen className="w-4 h-4" /> 浏览
            </button>
          </div>
          <p className="text-[11px] text-[#86868B] dark:text-[#98989D]/60 mt-1">
            修改后影响新建项目，已有项目不受影响。目录结构：{`{路径}/{项目名}/{书名}/`}
          </p>
        </div>

        <button onClick={handleStorageSave}
          disabled={!storageInput.trim() || storageInput.trim() === storageRoot}
          className="bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0] text-white shadow-sm font-medium rounded-xl text-sm px-5 py-2.5 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {storageSaved ? <span className="flex items-center gap-1.5"><Check className="w-4 h-4" /> 已保存</span> : '修改路径'}
        </button>
      </div>

      {/* ── 章节审核 ── */}
      <div className={`${cardCls} p-6 space-y-4`}>
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-[#34C759]/10 text-[#34C759]"><ShieldCheck className="w-5 h-5" /></div>
          <div>
            <h2 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">章节审核</h2>
            <p className="text-[#86868B] dark:text-[#98989D] text-sm">生成后自动审核章节质量（弧线合规、连续性、剧情合理性等五维度）</p>
          </div>
        </div>

        <div className="flex items-center justify-between p-3 bg-black/[0.02] dark:bg-white/[0.04] rounded-xl border border-black/[0.06] dark:border-white/[0.08]">
          <div>
            <p className="text-sm text-[#1D1D1F] dark:text-white font-medium">自动审核</p>
            <p className="text-[11px] text-[#86868B] dark:text-[#98989D]/60 mt-0.5">
              {reviewEnabled ? '每章生成后自动运行审核员检查质量' : '已关闭，生成后不会自动审核'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => handleReviewToggle(!reviewEnabled)}
            disabled={reviewLoading}
            className={`relative w-11 h-6 rounded-full transition-colors duration-200 ${
              reviewEnabled
                ? 'bg-[#34C759] dark:bg-[#30D158]'
                : 'bg-black/[0.1] dark:bg-white/[0.15]'
            }`}
          >
            <div className={`absolute top-0.5 w-5 h-5 rounded-full bg-white shadow-sm transition-transform duration-200 ${
              reviewEnabled ? 'translate-x-[22px]' : 'translate-x-0.5'
            }`} />
          </button>
        </div>

        <p className="text-xs text-[#86868B] dark:text-[#98989D]">
          关闭后可减少每章一次的 LLM 审核调用，节省 API 费用。配置保存到 .env 文件，重启后依然生效。
        </p>
      </div>

      {/* ── 关于 ── */}
      <div className={`${cardCls} p-6 space-y-3`}>
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-black/[0.04] dark:bg-white/[0.08] text-[#86868B] dark:text-[#98989D]"><Info className="w-5 h-5" /></div>
          <h2 className="text-[#1D1D1F] dark:text-white font-semibold text-sm">关于</h2>
        </div>
        <div className="text-sm text-[#86868B] dark:text-[#98989D] space-y-1.5 pl-[52px]">
          <p>NovelForge Desktop v0.3.0</p>
          <p>基于 Tauri v2 + React + FastAPI 构建</p>
          <p className="text-xs text-[#86868B]/70 dark:text-[#98989D]/60">数据完全本地存储，不上传任何内容到云端</p>
        </div>
      </div>
    </div>
  )
}
