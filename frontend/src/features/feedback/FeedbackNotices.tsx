import type { RecruiterFeedback } from '../../lib/api/wire'
import { useTranslation } from '../i18n/useTranslation'
import { feedbackNoticeKeys } from './feedbackNoticeKeys'

interface FeedbackNoticesProps {
  feedback: RecruiterFeedback
}

/**
 * Avisos de la última generación como texto visible (RF-F6-02.17, .18,
 * RF-F6-03.5). Solo los usa el borrador: la vista publicada no los recibe (D-FE-65).
 */
export function FeedbackNotices({ feedback }: FeedbackNoticesProps) {
  const { t } = useTranslation()
  const keys = feedbackNoticeKeys(feedback)

  if (keys.length === 0) return null

  return (
    <ul className="flex flex-col gap-1">
      {keys.map((key) => (
        <li key={key} className="text-sm font-medium text-warning-fg">
          {t(key)}
        </li>
      ))}
    </ul>
  )
}
