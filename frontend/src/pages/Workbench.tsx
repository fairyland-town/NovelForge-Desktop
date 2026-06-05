import { useAutoSaveDraft } from '../components/useAutoSaveDraft'
import StyleStep from '../components/steps/StyleStep'
import WorldStep from '../components/steps/WorldStep'
import CharacterStep from '../components/steps/CharacterStep'
import PlotStep from '../components/steps/PlotStep'
import ChapterStep from '../components/steps/ChapterStep'
import { useGenerationStore } from '../stores/generationStore'
import { useState, useEffect } from 'react'
import type { SaveStatus } from '../components/useAutoSaveDraft'

export default function Workbench() {
  /* 启用后端物理草稿箱自动存档/读档 */
  const { saveStatusRef, savedAtRef } = useAutoSaveDraft()

  const step = useGenerationStore((s) => s.step)

  /* 保存状态指示器 */
  const [saveStatus, setSaveStatus] = useState<SaveStatus>('idle')
  useEffect(() => {
    const timer = setInterval(() => {
      const ref = saveStatusRef.current
      setSaveStatus(ref)
    }, 500)
    return () => clearInterval(timer)
  }, [saveStatusRef])

  const nextStep = () => {
    const next = Math.min(step + 1, 4)
    useGenerationStore.getState().setStep(next)
    useGenerationStore.getState().setMaxUnlockedStep(next)
  }
  const prevStep = () => {
    useGenerationStore.getState().setStep(Math.max(step - 1, 0))
    useGenerationStore.getState().setNavigatedBack(false)
  }

  return (
    <div>
      {/* 保存状态小指示器 — 右下角固定位置 */}
      {saveStatus !== 'idle' && (
        <div
          className="fixed bottom-3 right-3 z-50 flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium shadow-sm backdrop-blur-sm transition-all duration-300"
          style={{
            backgroundColor: saveStatus === 'saving' ? 'rgba(59,130,246,0.1)' : saveStatus === 'saved' ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)',
            color: saveStatus === 'saving' ? '#3b82f6' : saveStatus === 'saved' ? '#22c55e' : '#ef4444',
            border: '1px solid',
            borderColor: saveStatus === 'saving' ? 'rgba(59,130,246,0.2)' : saveStatus === 'saved' ? 'rgba(34,197,94,0.2)' : 'rgba(239,68,68,0.2)',
          }}
        >
          {saveStatus === 'saving' && (
            <><span className="inline-block w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" /> 保存中…</>
          )}
          {saveStatus === 'saved' && (
            <><span className="inline-block w-1.5 h-1.5 rounded-full bg-green-500" /> 已保存</>
          )}
          {saveStatus === 'error' && (
            <><span className="inline-block w-1.5 h-1.5 rounded-full bg-red-500" /> 保存失败</>
          )}
        </div>
      )}

      {/* Step 内容 */}
      <div>
        {step === 0 && <StyleStep onConfirm={nextStep} />}
        {step === 1 && <WorldStep onConfirm={nextStep} onBack={prevStep} />}
        {step === 2 && <CharacterStep onConfirm={nextStep} onBack={prevStep} />}
        {step === 3 && <PlotStep onConfirm={nextStep} onBack={prevStep} />}
        {step === 4 && <ChapterStep onBack={prevStep} />}
      </div>
    </div>
  )
}
