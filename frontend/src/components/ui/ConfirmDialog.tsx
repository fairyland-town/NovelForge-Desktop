import { useState, useCallback, useEffect, useRef } from 'react'
import { AlertTriangle } from 'lucide-react'

interface ConfirmOptions {
  title?: string
  message: string
  confirmText?: string
  cancelText?: string
  destructive?: boolean
}

type ConfirmFn = (options: ConfirmOptions) => Promise<boolean>

/** 队列：多个 confirmAsync 调用排队处理，避免 _resolve 竞态覆盖 */
const _queue: Array<{
  options: ConfirmOptions
  resolve: (v: boolean) => void
}> = []

let _currentResolve: ((v: boolean) => void) | null = null

function processNext() {
  const next = _queue.shift()
  if (next) {
    _currentResolve = next.resolve
    window.dispatchEvent(new CustomEvent('app-confirm', { detail: next.options }))
  } else {
    _currentResolve = null
  }
}

/** 全局 confirm 方法，可在任意组件中调用 */
export const confirmAsync: ConfirmFn = (options) => {
  return new Promise((resolve) => {
    _queue.push({ options, resolve })
    if (_queue.length === 1 && !_currentResolve) {
      processNext()
    }
  })
}

/** 包裹在 App 根组件中，监听 confirm 事件并渲染弹窗 */
export function ConfirmProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false)
  const [opts, setOpts] = useState<ConfirmOptions>({ message: '' })
  const optsRef = useRef(opts)
  optsRef.current = opts

  useEffect(() => {
    const handler = (e: Event) => {
      const detail = (e as CustomEvent).detail as ConfirmOptions
      setOpts(detail)
      setOpen(true)
    }
    window.addEventListener('app-confirm', handler)
    return () => window.removeEventListener('app-confirm', handler)
  }, [])

  const handleConfirm = useCallback(() => {
    setOpen(false)
    _currentResolve?.(true)
    _currentResolve = null
    // 处理队列中的下一个
    setTimeout(() => processNext(), 0)
  }, [])

  const handleCancel = useCallback(() => {
    setOpen(false)
    _currentResolve?.(false)
    _currentResolve = null
    // 处理队列中的下一个
    setTimeout(() => processNext(), 0)
  }, [])

  // ESC 关闭
  useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') handleCancel() }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [open, handleCancel])

  return (
    <>
      {children}
      {open && (
        <div className="fixed inset-0 z-[9999] flex items-center justify-center" onClick={handleCancel}>
          {/* 遮罩 */}
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" />
          {/* 弹窗 */}
          <div
            className="relative w-full max-w-sm mx-4 bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.08] shadow-[0_8px_40px_rgba(0,0,0,0.16)] dark:shadow-[0_8px_40px_rgba(0,0,0,0.5)] p-6 animate-fadeIn"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start gap-3 mb-5">
              {opts.destructive !== false && (
                <div className="p-2 rounded-xl bg-[#FF3B30]/10 text-[#FF3B30] flex-shrink-0">
                  <AlertTriangle className="w-5 h-5" />
                </div>
              )}
              <div>
                {opts.title && (
                  <h3 className="text-base font-semibold text-[#1D1D1F] dark:text-white mb-1">{opts.title}</h3>
                )}
                <p className="text-sm text-[#86868B] dark:text-[#98989D] leading-relaxed">{opts.message}</p>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={handleCancel}
                className="px-4 py-2 text-sm font-medium text-[#1D1D1F] dark:text-white bg-black/[0.04] dark:bg-white/[0.08] hover:bg-black/[0.08] dark:hover:bg-white/[0.12] rounded-xl transition-colors"
              >
                {opts.cancelText ?? '取消'}
              </button>
              <button
                onClick={handleConfirm}
                className={`px-4 py-2 text-sm font-medium text-white rounded-xl transition-colors ${
                  opts.destructive !== false
                    ? 'bg-[#FF3B30] hover:bg-[#D63029]'
                    : 'bg-[#007AFF] dark:bg-[#0A84FF] hover:bg-[#0066D6] dark:hover:bg-[#0070E0]'
                }`}
              >
                {opts.confirmText ?? '确定'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
