import { Link } from '../../app/Link'
import { Chip } from '../../components/ui/Chip'
import { GlassPanel } from '../../components/ui/GlassPanel'
import { levelKeys, modalityKeys } from '../../components/ui/jobPostingLabelKeys'
import { useTranslation } from '../i18n/useTranslation'
import type { PublicJobPostingSummary } from './publicApi'

interface PublicJobCardProps {
  jobPosting: PublicJobPostingSummary
  /** Filtros activos (`?level=…`), para volver a ellos desde el detalle. */
  filterQuery?: string
}

/**
 * Vacante de la landing (CA-05-04, T-FE-17.03): solo lo principal, en cristal
 * y texto blanco. Un único enlace por vacante, cuyo nombre incluye el título.
 */
export function PublicJobCard({ jobPosting, filterQuery = '' }: PublicJobCardProps) {
  const { t } = useTranslation()
  const { id, title, level, modality, location, requiredSkills } = jobPosting

  return (
    <GlassPanel as="article" className="flex w-full flex-col gap-5 p-6 sm:p-10">
      <h2 className="text-3xl font-bold text-balance break-words text-fg sm:text-4xl">{title}</h2>
      <p className="flex flex-wrap gap-x-2 text-lg text-fg-muted">
        <span>{t(levelKeys[level])}</span>
        <span aria-hidden="true">·</span>
        <span>{t(modalityKeys[modality])}</span>
        {location ? (
          <>
            <span aria-hidden="true">·</span>
            <span>{location}</span>
          </>
        ) : null}
      </p>
      {requiredSkills.length > 0 ? (
        <ul aria-label={t('publicJobs.requiredSkills')} className="flex flex-wrap gap-2">
          {requiredSkills.map((skill) => (
            <li key={skill.id}>
              <Chip>{skill.name}</Chip>
            </li>
          ))}
        </ul>
      ) : null}
      <Link
        to={`/jobs/${id}${filterQuery}`}
        className="self-start rounded-lg border border-line-strong px-5 py-2.5 font-semibold text-fg transition-colors hover:bg-hover"
      >
        {t('publicJobs.viewDescription')}
        <span className="sr-only"> {title}</span>
        <span aria-hidden="true"> →</span>
      </Link>
    </GlassPanel>
  )
}
