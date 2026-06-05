import * as React from 'react'
import { X } from 'lucide-react'
import { cn } from '../../lib/utils'

/* ------------------------------------------------------------------ */
/*  Context                                                           */
/* ------------------------------------------------------------------ */

interface DialogContextValue {
  open: boolean
  onClose: () => void
}

const DialogContext = React.createContext<DialogContextValue>({
  open: false,
  onClose: () => {},
})

/* ------------------------------------------------------------------ */
/*  Dialog (root)                                                     */
/* ------------------------------------------------------------------ */

export interface DialogProps {
  open: boolean
  onClose: () => void
  children: React.ReactNode
}

function Dialog({ open, onClose, children }: DialogProps) {
  // ESC 关闭
  React.useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [open, onClose])

  // body scroll lock
  React.useEffect(() => {
    if (!open) return
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = prev
    }
  }, [open])

  if (!open) return null

  return (
    <DialogContext.Provider value={{ open, onClose }}>
      <div className="fixed inset-0 z-[9998] flex items-center justify-center">
        {/* 遮罩 */}
        <DialogOverlay />
        {/* 内容 */}
        {children}
      </div>
    </DialogContext.Provider>
  )
}
Dialog.displayName = 'Dialog'

/* ------------------------------------------------------------------ */
/*  DialogOverlay                                                     */
/* ------------------------------------------------------------------ */

function DialogOverlay({ className }: { className?: string }) {
  const { onClose } = React.useContext(DialogContext)
  return (
    <div
      className={cn(
        'absolute inset-0 bg-black/40 backdrop-blur-sm animate-fadeIn',
        className
      )}
      onClick={onClose}
    />
  )
}
DialogOverlay.displayName = 'DialogOverlay'

/* ------------------------------------------------------------------ */
/*  DialogContent                                                     */
/* ------------------------------------------------------------------ */

export interface DialogContentProps
  extends React.HTMLAttributes<HTMLDivElement> {
  /** 是否显示右上角关闭按钮，默认 true */
  showClose?: boolean
}

const DialogContent = React.forwardRef<HTMLDivElement, DialogContentProps>(
  ({ className, children, showClose = true, ...props }, ref) => {
    const { onClose } = React.useContext(DialogContext)

    return (
      <div
        ref={ref}
        className={cn(
          'relative z-10 w-full max-w-lg mx-4 bg-white dark:bg-[#2C2C2E] rounded-2xl border border-black/[0.12] dark:border-white/[0.08] shadow-[0_8px_40px_rgba(0,0,0,0.16)] dark:shadow-[0_8px_40px_rgba(0,0,0,0.5)] p-6 animate-fadeIn',
          className
        )}
        onClick={(e) => e.stopPropagation()}
        {...props}
      >
        {children}
        {showClose && (
          <button
            onClick={onClose}
            className="absolute top-4 right-4 p-1 rounded-lg text-[#86868B] dark:text-[#98989D] hover:bg-black/[0.04] dark:hover:bg-white/[0.08] transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>
    )
  }
)
DialogContent.displayName = 'DialogContent'

/* ------------------------------------------------------------------ */
/*  DialogHeader / Title / Description                                */
/* ------------------------------------------------------------------ */

const DialogHeader = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn('mb-5', className)}
    {...props}
  />
))
DialogHeader.displayName = 'DialogHeader'

const DialogTitle = React.forwardRef<
  HTMLHeadingElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => (
  <h2
    ref={ref}
    className={cn(
      'text-base font-semibold text-[#1D1D1F] dark:text-white',
      className
    )}
    {...props}
  />
))
DialogTitle.displayName = 'DialogTitle'

const DialogDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <p
    ref={ref}
    className={cn(
      'text-sm text-[#86868B] dark:text-[#98989D] leading-relaxed mt-1',
      className
    )}
    {...props}
  />
))
DialogDescription.displayName = 'DialogDescription'

/* ------------------------------------------------------------------ */
/*  DialogFooter                                                      */
/* ------------------------------------------------------------------ */

const DialogFooter = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn('flex justify-end gap-2 mt-6', className)}
    {...props}
  />
))
DialogFooter.displayName = 'DialogFooter'

export {
  Dialog,
  DialogOverlay,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
}
