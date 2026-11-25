import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { FeedbackEditor, type FeedbackAction, type FeedbackGenerateRequest } from './FeedbackEditor'

interface FeedbackGenerationFailedProps {
  busy: boolean
  pendingAction: FeedbackAction | null
  errorKey: TranslationKey | null
  onSave: (text: string) => void
  onPublish: (text: string) => void
  onGenerate: (request: FeedbackGenerateRequest) => void
}

/**
 * Fallo total al generar (RF-F6-02.10): mensaje, "Generar borrador" y un editor
 * vacío para escribirla a mano (RF-F6-02.11).
 */
export function FeedbackGenerationFailed(props: FeedbackGenerationFailedProps) {
  const { t } = useTranslation()

  return (
    <div className="flex flex-col gap-3">
      <p className="font-medium text-warning-fg">{t('feedback.generationFailed')}</p>
      <FeedbackEditor initialText="" generateKind="generate" {...props} />
    </div>
  )
}
