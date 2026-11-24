import { useTranslation } from '../i18n/useTranslation'
import { analysisErrorKey, analysisStatusKey, type AnalysisError, type AnalysisStatus } from './analysisLabels'

interface AnalysisStatusBadgeProps {
  status: AnalysisStatus
  error?: AnalysisError | null
}

/** El color acompaña; el texto visible distingue cada estado (RNF-FE-05/06). */
const STATUS_CLASSES: Record<AnalysisStatus, string> = {
  pending: 'border-line-strong text-fg-muted',
  running: 'border-brand bg-brand/10 text-fg',
  completed: 'border-success text-success-fg',
  failed: 'border-danger text-danger-fg',
  not_applicable: 'border-line-strong text-fg-muted',
}

/** Estado del análisis y, solo si falló, su motivo traducido (CA-F1-04-02). */
export function AnalysisStatusBadge({ status, error = null }: AnalysisStatusBadgeProps) {
  const { t } = useTranslation()

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span
        data-status={status}
        className={`inline-block rounded-full border px-3 py-1 text-sm font-semibold whitespace-nowrap ${STATUS_CLASSES[status]}`}
      >
        {t(analysisStatusKey(status))}
      </span>
      {status === 'failed' && error ? (
        <span className="text-sm text-fg-muted">{t(analysisErrorKey(error))}</span>
      ) : null}
    </span>
  )
}
