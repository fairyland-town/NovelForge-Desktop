import * as React from 'react'
import { cn } from '../../lib/utils'

/* ------------------------------------------------------------------ */
/*  TooltipContext                                                     */
/* ------------------------------------------------------------------ */

interface TooltipContextValue {
  delayMs: number
}

const TooltipContext = React.createContext<TooltipContextValue>({ delayMs: 300 })

/* ------------------------------------------------------------------ */
/*  TooltipProvider                                                    */
/* ------------------------------------------------------------------ */

export interface TooltipProviderProps {
  children: React.ReactNode
  /** 悬停多久后显示 tooltip，默认 300ms */
  delayMs?: number
}

function TooltipProvider({ children, delayMs = 300 }: TooltipProviderProps) {
  return (
    <TooltipContext.Provider value={{ delayMs }}>
      {children}
    </TooltipContext.Provider>
  )
}
TooltipProvider.displayName = 'TooltipProvider'

/* ------------------------------------------------------------------ */
/*  Tooltip                                                           */
/* ------------------------------------------------------------------ */

export interface TooltipProps {
  children: React.ReactNode
  /** tooltip 内容，支持字符串或 ReactNode */
  content: React.ReactNode
  /** 弹出位置，默认 top */
  side?: 'top' | 'bottom' | 'left' | 'right'
  /** 自定义 className 给 TooltipContent */
  className?: string
}

function Tooltip({ children, content, side = 'top', className }: TooltipProps) {
  const [open, setOpen] = React.useState(false)
  const { delayMs } = React.useContext(TooltipContext)
  const timerRef = React.useRef<ReturnType<typeof setTimeout>>()
  const containerRef = React.useRef<HTMLDivElement>(null)

  const show = React.useCallback(() => {
    timerRef.current = setTimeout(() => setOpen(true), delayMs)
  }, [delayMs])

  const hide = React.useCallback(() => {
    clearTimeout(timerRef.current)
    setOpen(false)
  }, [])

  // 清理 timer
  React.useEffect(() => {
    return () => clearTimeout(timerRef.current)
  }, [])

  const positionClass = {
    top: 'bottom-full left-1/2 -translate-x-1/2 mb-2',
    bottom: 'top-full left-1/2 -translate-x-1/2 mt-2',
    left: 'right-full top-1/2 -translate-y-1/2 mr-2',
    right: 'left-full top-1/2 -translate-y-1/2 ml-2',
  }[side]

  return (
    <div
      ref={containerRef}
      className="relative inline-flex"
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
    >
      {children}
      {open && content && (
        <div
          role="tooltip"
          className={cn(
            'absolute z-[9999] whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-medium text-white bg-[#1D1D1F] dark:bg-[#3A3A3C] shadow-lg animate-fadeIn pointer-events-none',
            positionClass,
            className
          )}
        >
          {content}
          {/* 小箭头 */}
          <div
            className={cn(
              'absolute w-2 h-2 bg-[#1D1D1F] dark:bg-[#3A3A3C] rotate-45',
              side === 'top' && 'bottom-[-4px] left-1/2 -translate-x-1/2',
              side === 'bottom' && 'top-[-4px] left-1/2 -translate-x-1/2',
              side === 'left' && 'right-[-4px] top-1/2 -translate-y-1/2',
              side === 'right' && 'left-[-4px] top-1/2 -translate-y-1/2'
            )}
          />
        </div>
      )}
    </div>
  )
}
Tooltip.displayName = 'Tooltip'

export { Tooltip, TooltipProvider }
