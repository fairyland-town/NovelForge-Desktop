/* ──────────────────────────────────────────────
   ReadOnlyBanner — 只读模式顶部常驻提示条
   当 isNavigatedBack === true 时渲染
   ────────────────────────────────────────────── */

import { useGenerationStore } from '../stores/generationStore'

export default function ReadOnlyBanner() {
  const isNavigatedBack = useGenerationStore((s) => s.isNavigatedBack)
  const step = useGenerationStore((s) => s.step)

  // 第5页（章节生成页）永远不会显示"历史查看模式"提示
  if (!isNavigatedBack || step === 4) return null

  return (
    <div className="mb-5 px-4 py-3 rounded-xl border border-blue-200 dark:border-[#0A84FF]/20 bg-gradient-to-r from-blue-50 to-cyan-50 dark:from-[#0A84FF]/[0.08] dark:to-[#30D5C8]/[0.06] shadow-sm animate-fadeIn">
      <div className="flex items-start gap-2.5">
        <span className="text-lg shrink-0 mt-0.5">💡</span>
        <div className="text-sm text-blue-800 dark:text-[#64D2FF] leading-relaxed">
          <span className="font-semibold">提示：</span>
          当前处于"历史查看模式"，内容为只读。如需修改本页设定，请点击左下角
          <span className="inline-flex items-center gap-0.5 mx-1 font-mono text-xs bg-white dark:bg-[#1C1C1E] border border-blue-200 dark:border-[#0A84FF]/30 rounded px-1.5 py-0.5 text-blue-700 dark:text-[#64D2FF]">
            ← 返回
          </span>
          按钮退回本页解锁。
        </div>
      </div>
    </div>
  )
}
