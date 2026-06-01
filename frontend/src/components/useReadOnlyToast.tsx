/* ──────────────────────────────────────────────
   useReadOnlyToast — 只读模式点击拦截 Toast Hook
   提供 showToast 方法 + ToastContainer 渲染组件
   ────────────────────────────────────────────── */

import { useState, useCallback, useRef } from 'react'

interface ToastState {
  id: number
  message: string
}

let nextId = 0

export function useReadOnlyToast() {
  const [toasts, setToasts] = useState<ToastState[]>([])
  const timersRef = useRef<Map<number, ReturnType<typeof setTimeout>>>(new Map())

  const showToast = useCallback((message: string) => {
    const id = nextId++
    setToasts((prev) => [...prev, { id, message }])

    const timer = setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
      timersRef.current.delete(id)
    }, 3000)

    timersRef.current.set(id, timer)
  }, [])

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
    const timer = timersRef.current.get(id)
    if (timer) {
      clearTimeout(timer)
      timersRef.current.delete(id)
    }
  }, [])

  /** 只在只读模式下显示拦截 Toast（仅针对表单输入元素，不拦截按钮） */
  const readOnlyClickHandler = useCallback(
    (readOnly: boolean, toastMessage?: string) => {
      if (!readOnly) return
      showToast(toastMessage ?? '⚠️ 无法直接修改！请通过左下角「← 返回」按钮退回本页修改，以保护剧情因果逻辑。')
    },
    [showToast],
  )

  /** 捕获阶段点击拦截：只对 input/textarea/select 进行 stopPropagation，按钮可正常点击 */
  const readOnlyCaptureHandler = useCallback(
    (readOnly: boolean, e: React.MouseEvent, toastMessage?: string) => {
      if (!readOnly) return
      const target = e.target as HTMLElement
      const tag = target.tagName.toLowerCase()
      // 仅拦截表单输入元素，不拦截按钮
      if (['input', 'textarea', 'select'].includes(tag)) {
        e.stopPropagation()
        showToast(toastMessage ?? '⚠️ 无法直接修改！请通过左下角「← 返回」按钮退回本页修改，以保护剧情因果逻辑。')
      }
    },
    [showToast],
  )

  /** Toast 容器组件 — 放在组件根部的 fixed 层 */
  const ToastContainer: React.FC = () => {
    if (toasts.length === 0) return null
    return (
      <div className="fixed top-6 left-1/2 -translate-x-1/2 z-[9999] flex flex-col gap-2 pointer-events-none">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="pointer-events-auto max-w-md px-5 py-3 bg-amber-50 border border-amber-200 rounded-xl shadow-lg text-sm text-amber-800 font-medium animate-slideDown flex items-start gap-2.5"
            onClick={() => dismissToast(t.id)}
          >
            <span className="shrink-0 mt-0.5">⚠️</span>
            <span className="leading-relaxed">{t.message}</span>
          </div>
        ))}
      </div>
    )
  }

  return {
    showToast,
    readOnlyClickHandler,
    readOnlyCaptureHandler,
    ToastContainer,
  }
}
