import { windowMinimize, windowToggleMaximize, windowClose } from '../lib/tauri'
import { Minus, Square, X, Sparkles } from 'lucide-react'

export default function TitleBar() {
  return (
    <div
      data-tauri-drag-region
      className="h-[38px] flex items-center justify-between select-none flex-shrink-0 bg-white/70 dark:bg-[#252525]/80 backdrop-blur-xl border-b border-black/[0.06] dark:border-white/[0.08]"
    >
      <div className="flex items-center gap-2 pl-4 pointer-events-none">
        <Sparkles className="w-4 h-4 text-[#007AFF] dark:text-[#64D2FF]" />
        <span className="text-[12px] font-semibold text-[#1D1D1F]/80 dark:text-white/80 tracking-wide">Universal Novel AI</span>
      </div>

      <div className="flex h-full">
        <button
          onClick={windowMinimize}
          className="w-[46px] h-full flex items-center justify-center text-[#1D1D1F]/40 dark:text-white/40 hover:bg-black/[0.04] dark:hover:bg-white/[0.08] transition-colors"
          title="最小化"
        >
          <Minus className="w-4 h-4" />
        </button>
        <button
          onClick={windowToggleMaximize}
          className="w-[46px] h-full flex items-center justify-center text-[#1D1D1F]/40 dark:text-white/40 hover:bg-black/[0.04] dark:hover:bg-white/[0.08] transition-colors"
          title="最大化"
        >
          <Square className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={windowClose}
          className="w-[46px] h-full flex items-center justify-center text-[#1D1D1F]/40 dark:text-white/40 hover:bg-[#FF3B30] hover:text-white transition-colors"
          title="关闭"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
