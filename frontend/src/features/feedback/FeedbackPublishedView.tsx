import { useTranslation } from '../i18n/useTranslation'

interface FeedbackPublishedViewProps {
  text: string
  publishedAt: string
}

/**
 * Retroalimentación publicada en el panel: solo lectura, sin botones ni avisos
 * (RF-F6-04.6, .12). No recibe origen ni avisos por construcción (D-FE-65).
 */
export function FeedbackPublishedView({ text, publishedAt }: FeedbackPublishedViewProps) {
  const { t, translateWithValues, formatDate } = useTranslation()

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm font-medium text-fg-muted">
        {translateWithValues('feedback.publishedOn', { date: formatDate(publishedAt) })}
      </p>
      <p className="text-sm text-fg-muted">{t('feedback.publishedReadOnly')}</p>
      <p className="rounded-lg border border-line bg-sunken px-3 py-2 break-words whitespace-pre-wrap text-fg">
        {text}
      </p>
    </div>
  )
}
