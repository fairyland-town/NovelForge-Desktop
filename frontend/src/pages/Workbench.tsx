import { useAutoSaveDraft } from '../components/useAutoSaveDraft'
import StyleStep from '../components/steps/StyleStep'
import WorldStep from '../components/steps/WorldStep'
import CharacterStep from '../components/steps/CharacterStep'
import PlotStep from '../components/steps/PlotStep'
import ChapterStep from '../components/steps/ChapterStep'
import { useGenerationStore } from '../stores/generationStore'

export default function Workbench() {
  /* ── 启用后端物理草稿箱自动存档/读档 ── */
  useAutoSaveDraft()

  const step = useGenerationStore((s) => s.step)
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
      {/* ── Step 内容 ── */}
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
