import { useTranslation } from '../i18n/useTranslation'

interface FeedbackOverdueBadgeProps {
  overdue: boolean
}

/**
 * "Retroalimentación pendiente" como texto visible, no solo color (D-FE-64).
 * Solo depende de `feedbackOverdue`: la regla la calcula el servidor.
 */
export function FeedbackOverdueBadge({ overdue }: FeedbackOverdueBadgeProps) {
  const { t } = useTranslation()

  if (!overdue) return null

  return (
    <span className="inline-block rounded-full border border-warning px-3 py-1 text-sm font-semibold whitespace-nowrap text-warning-fg">
      {t('feedback.overdueBadge')}
    </span>
  )
}
