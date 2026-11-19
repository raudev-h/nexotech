import { Link } from '../../app/Link'
import { levelKeys, modalityKeys } from '../../components/ui/jobPostingLabelKeys'
import { useTranslation } from '../i18n/useTranslation'
import type { PublicJobPostingSummary } from './publicApi'

interface PublicJobCardProps {
  jobPosting: PublicJobPostingSummary
}

/** Tarjeta de la landing: título, nivel, modalidad y obligatorias (CA-05-04). */
export function PublicJobCard({ jobPosting }: PublicJobCardProps) {
  const { t } = useTranslation()
  const { id, title, level, modality, requiredSkills } = jobPosting

  return (
    <article className="flex h-full flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <h2 className="text-lg font-semibold break-words text-slate-100">
        <Link
          to={`/jobs/${id}`}
          className="underline-offset-4 hover:underline focus-visible:underline"
        >
          {title}
        </Link>
      </h2>
      <p className="flex flex-wrap gap-x-2 text-slate-300">
        <span>{t(levelKeys[level])}</span>
        <span aria-hidden="true">·</span>
        <span>{t(modalityKeys[modality])}</span>
      </p>
      {requiredSkills.length > 0 ? (
        <ul aria-label={t('publicJobs.requiredSkills')} className="mt-auto flex flex-wrap gap-2">
          {requiredSkills.map((skill) => (
            <li
              key={skill.id}
              className="rounded-full border border-slate-600 px-3 py-1 text-sm text-slate-100"
            >
              {skill.name}
            </li>
          ))}
        </ul>
      ) : null}
    </article>
  )
}
