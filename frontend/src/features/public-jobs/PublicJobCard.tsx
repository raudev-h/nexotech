import { Link } from '../../app/Link'
import { CategoryPill } from '../../components/ui/CategoryPill'
import { Chip } from '../../components/ui/Chip'
import { ArrowRightIcon } from '../../components/ui/icons'
import { levelKeys } from '../../components/ui/jobPostingLabelKeys'
import { MetaRow } from '../../components/ui/MetaRow'
import { useTranslation } from '../i18n/useTranslation'
import { BannerTitle } from './BannerTitle'
import type { PublicJobPostingSummary } from './publicApi'

interface PublicJobCardProps {
  jobPosting: PublicJobPostingSummary
  /** Filtros activos (`?level=…`), para volver a ellos desde el detalle. */
  filterQuery?: string
}

/**
 * Vacante de la landing con el estilo banner (CA-05-04, T-FE-17b.04): sin
 * caja, directamente sobre la foto. Píldora de nivel, titular grande con la
 * habilidad en acento, fila de datos, obligatorias y un único enlace.
 */
export function PublicJobCard({ jobPosting, filterQuery = '' }: PublicJobCardProps) {
  const { t } = useTranslation()
  const { id, title, level, modality, location, requiredSkills, publishedAt } = jobPosting

  return (
    <article className="flex w-full flex-col gap-7">
      <CategoryPill label={t('publicJobs.level')}>{t(levelKeys[level])}</CategoryPill>
      <BannerTitle as="h2" title={title} skills={requiredSkills} />
      <MetaRow modality={modality} location={location} publishedAt={publishedAt} />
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
        className="mt-2 inline-flex min-h-14 items-center gap-3 self-start rounded-full bg-fg px-8 text-lg font-semibold text-canvas shadow-2xl transition-colors hover:bg-fg-soft"
      >
        {t('publicJobs.viewDescription')}
        <span className="sr-only"> {title}</span>
        <ArrowRightIcon className="h-5 w-5" />
      </Link>
    </article>
  )
}
