import { useId } from 'react'
import type { ReactNode } from 'react'
import { formatDate } from '../../features/i18n/format'
import type { TranslationKey } from '../../features/i18n/i18n'
import { useTranslation } from '../../features/i18n/useTranslation'
import type { components } from '../../lib/api/types.gen'

type Requirement = components['schemas']['JobRequirement']

/** Par término/valor de un `<dl>` de detalle de vacante (panel y público). */
export function DetailField({ term, children }: { term: TranslationKey; children: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-1">
      <dt className="text-sm text-slate-400">{t(term)}</dt>
      <dd className="text-slate-100">{children}</dd>
    </div>
  )
}

export function DateValue({ value }: { value: string }) {
  const { locale } = useTranslation()
  return <time dateTime={value}>{formatDate(locale, value)}</time>
}

/** Lista de habilidades con su encabezado como nombre accesible. */
export function RequirementList({
  titleKey,
  requirements,
  emptyKey,
}: {
  titleKey: TranslationKey
  requirements: Requirement[]
  emptyKey?: TranslationKey
}) {
  const { t } = useTranslation()
  const headingId = useId()

  return (
    <div>
      <h3 id={headingId} className="mb-2 font-semibold text-slate-200">
        {t(titleKey)}
      </h3>
      {requirements.length > 0 ? (
        <ul aria-labelledby={headingId} className="flex flex-wrap gap-2">
          {requirements.map((requirement) => (
            <li
              key={requirement.skill.id}
              className="rounded-full border border-slate-600 px-3 py-1 text-sm text-slate-100"
            >
              {requirement.skill.name}
            </li>
          ))}
        </ul>
      ) : emptyKey ? (
        <p className="text-slate-400">{t(emptyKey)}</p>
      ) : null}
    </div>
  )
}

/** Separa los requisitos en obligatorios y deseables (CA-06-01, CA-08-02). */
export function RequirementGroups({ requirements }: { requirements: Requirement[] }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <RequirementList
        titleKey="jobPosting.detail.requiredRequirements"
        requirements={requirements.filter((item) => item.kind === 'required')}
      />
      <RequirementList
        titleKey="jobPosting.detail.preferredRequirements"
        requirements={requirements.filter((item) => item.kind === 'preferred')}
        emptyKey="jobPosting.detail.noPreferred"
      />
    </div>
  )
}
