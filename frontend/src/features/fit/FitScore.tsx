import type { AnalysisStatus } from '../../lib/api/wire'
import { formatFitScore } from '../i18n/format'
import { useTranslation } from '../i18n/useTranslation'
import { fitScoreNoticeKey } from './fitScoreNoticeKey'

interface FitScoreProps {
  score: number | null
  analysisStatus: AnalysisStatus
}

/**
 * Puntuación truncada (CA-F3-03-07) o "—" si aún no se ha calculado, con
 * `fit.notComputed` para lectores de pantalla: nunca un 0 (D-FE-52). La marca
 * provisional o de análisis fallido es texto visible, no solo color.
 */
export function FitScore({ score, analysisStatus }: FitScoreProps) {
  const { locale, t } = useTranslation()
  const noticeKey = fitScoreNoticeKey(analysisStatus)

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      {score === null ? (
        <span>
          <span aria-hidden="true" className="text-fg-muted">
            —
          </span>
          <span className="sr-only">{t('fit.notComputed')}</span>
        </span>
      ) : (
        <span className="text-base font-semibold tabular-nums text-fg">
          {formatFitScore(locale, score)}
        </span>
      )}
      {noticeKey ? <span className="text-sm font-medium text-warning-fg">{t(noticeKey)}</span> : null}
    </span>
  )
}
