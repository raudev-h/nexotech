import { useId } from 'react'
import type { RecruiterFeedback } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { FeedbackEditor, type FeedbackAction, type FeedbackGenerateRequest } from './FeedbackEditor'
import { FeedbackGenerationFailed } from './FeedbackGenerationFailed'
import { FeedbackNotices } from './FeedbackNotices'
import { FeedbackPublishedView } from './FeedbackPublishedView'
import { feedbackViewMode } from './feedbackViewMode'

export interface FeedbackSectionProps {
  feedback: RecruiterFeedback
  /**
   * Acciones propias de F6 terminadas (guardar, publicar, generar). Si sube, el
   * editor se reinicia con el texto del servidor; un sondeo no lo toca (D-FE-62).
   */
  actionCount: number
  busy: boolean
  pendingAction: FeedbackAction | null
  errorKey: TranslationKey | null
  onSave: (text: string) => void
  onPublish: (text: string) => void
  onGenerate: (request: FeedbackGenerateRequest) => void
}

/**
 * Sección de F6 del detalle de una postulación descartada. Elige la vista según
 * el estado (plan 005 §4.2) y no llama a la API (D-FE-55).
 */
export function FeedbackSection({
  feedback,
  actionCount,
  busy,
  pendingAction,
  errorKey,
  onSave,
  onPublish,
  onGenerate,
}: FeedbackSectionProps) {
  const { t, translateWithValues, formatDate } = useTranslation()
  const titleId = useId()
  const mode = feedbackViewMode(feedback)
  const editorKey = `${feedback.generatedAt ?? ''}|${feedback.publishedAt ?? ''}|${actionCount}`
  const actions = { busy, pendingAction, errorKey, onSave, onPublish, onGenerate }

  return (
    <section aria-labelledby={titleId} className="flex flex-col gap-4">
      <h2 id={titleId} className="text-lg font-semibold">
        {t('feedback.title')}
      </h2>

      {mode === 'published' ? (
        <FeedbackPublishedView text={feedback.text ?? ''} publishedAt={feedback.publishedAt ?? ''} />
      ) : (
        <>
          <p className="text-sm text-fg-muted">{t('feedback.draftHint')}</p>
          {feedback.generatedAt ? (
            <p className="text-sm text-fg-muted">
              {translateWithValues('feedback.generatedAt', { date: formatDate(feedback.generatedAt) })}
            </p>
          ) : null}
          <FeedbackNotices feedback={feedback} />
          {mode === 'generationFailed' ? (
            <FeedbackGenerationFailed key={editorKey} {...actions} />
          ) : (
            <FeedbackEditor key={editorKey} initialText={feedback.text ?? ''} {...actions} />
          )}
        </>
      )}
    </section>
  )
}
