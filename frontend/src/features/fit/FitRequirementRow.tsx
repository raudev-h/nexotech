import type { ReactNode } from 'react'
import type { FitRequirement } from '../../lib/api/wire'
import { useTranslation } from '../i18n/useTranslation'
import { EvidenceLinkList } from '../verified-profile/EvidenceLinkList'
import { fitStatusLabelKey } from './fitStatusLabelKey'

interface FitRequirementRowProps {
  requirement: FitRequirement
}

function Meta({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-fg-subtle">{term}</dt>
      <dd className="text-fg">{children}</dd>
    </div>
  )
}

/**
 * Un requisito con su tipo, su estado y sus pruebas, tal como lo calcula el
 * backend (D-FE-45). En `partial` describe hechos (repos y última actividad)
 * con las etiquetas del perfil, sin deducir el motivo (D-FE-51, M-65).
 */
export function FitRequirementRow({ requirement }: FitRequirementRowProps) {
  const { t, translateWithValues, formatDate, formatNumber } = useTranslation()
  const kindKey =
    requirement.requirementType === 'required'
      ? 'jobPosting.form.kindRequired'
      : 'jobPosting.form.kindPreferred'

  return (
    <li
      data-testid="fit-requirement"
      className="flex flex-col gap-3 rounded-xl border border-line bg-surface p-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <p data-testid="fit-requirement-skill" className="text-base font-semibold text-fg">
          {requirement.skill.name}
        </p>
        <span className="text-sm text-fg-muted">{t(kindKey)}</span>
        <span
          data-status={requirement.status}
          className="inline-block rounded-full border border-line-strong px-3 py-1 text-sm font-semibold whitespace-nowrap text-fg"
        >
          {t(fitStatusLabelKey(requirement.status))}
        </span>
      </div>
      {requirement.status === 'partial' ? (
        <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
          <Meta term={t('verifiedProfile.repositoryCountLabel')}>
            {formatNumber(requirement.repositoryCount)}
          </Meta>
          {requirement.lastActivityAt ? (
            <Meta term={t('verifiedProfile.lastActivityLabel')}>
              <time dateTime={requirement.lastActivityAt}>
                {formatDate(requirement.lastActivityAt)}
              </time>
            </Meta>
          ) : null}
        </dl>
      ) : null}
      {requirement.unverifiedEvidenceCount > 0 ? (
        <p className="text-sm font-medium text-warning-fg">{t('fit.unverifiedEvidenceNotice')}</p>
      ) : null}
      {requirement.evidence.length > 0 ? <EvidenceLinkList evidence={requirement.evidence} /> : null}
      {requirement.evidenceCount > requirement.evidence.length ? (
        <p className="text-sm text-fg-muted">
          {translateWithValues('fit.evidenceTruncated', {
            count: formatNumber(requirement.evidenceCount),
          })}
        </p>
      ) : null}
    </li>
  )
}
