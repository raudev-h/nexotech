import { Fragment } from 'react'
import type { AnalysisStatus, ApplicationFit } from '../../lib/api/wire'
import { useTranslation } from '../i18n/useTranslation'
import { FitRequirementRow } from './FitRequirementRow'
import { FitScore } from './FitScore'
import { fitSummarySegments } from './fitSummarySegments'

interface FitExplanationProps {
  fit: ApplicationFit | null
  analysisStatus: AnalysisStatus
}

const SEPARATOR = ' · '

/**
 * Bloque de encaje del detalle: puntuación con su marca, fecha de cálculo,
 * resumen y una fila por requisito en el orden de la API (spec §10.2). Con
 * `fit: null` solo dice que aún no se ha calculado (CA-F3-02-05).
 */
export function FitExplanation({ fit, analysisStatus }: FitExplanationProps) {
  const { t, translateWithValues, formatDate, formatNumber } = useTranslation()

  if (fit === null) {
    return <p className="text-sm text-fg-muted">{t('fit.notComputed')}</p>
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <FitScore score={fit.score} analysisStatus={analysisStatus} />
        <p className="text-sm text-fg-muted">
          <time dateTime={fit.computedAt}>
            {translateWithValues('fit.computedAt', { date: formatDate(fit.computedAt) })}
          </time>
        </p>
      </div>
      <p data-testid="fit-summary" className="text-sm text-fg">
        {fitSummarySegments(fit).map((segment, index) => (
          <Fragment key={segment.kind}>
            {index > 0 ? SEPARATOR : null}
            {translateWithValues(segment.key, {
              count: segment.total,
              covered: formatNumber(segment.covered),
              total: formatNumber(segment.total),
            })}
          </Fragment>
        ))}
      </p>
      <ul className="flex flex-col gap-3">
        {fit.requirements.map((requirement) => (
          <FitRequirementRow key={requirement.skill.slug} requirement={requirement} />
        ))}
      </ul>
    </div>
  )
}
