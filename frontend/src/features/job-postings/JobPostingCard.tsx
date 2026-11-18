import { Link } from '../../app/Link'
import { StatusBadge } from '../../components/ui/StatusBadge'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import type { JobPostingSummary } from './panelApi'

type Level = JobPostingSummary['level']
type Modality = JobPostingSummary['modality']

interface JobPostingCardProps {
  jobPosting: JobPostingSummary
}

const levelKeys: Record<Level, TranslationKey> = {
  junior: 'jobPosting.level.junior',
  semi_senior: 'jobPosting.level.semiSenior',
  senior: 'jobPosting.level.senior',
}

const modalityKeys: Record<Modality, TranslationKey> = {
  remote: 'jobPosting.modality.remote',
  onsite: 'jobPosting.modality.onsite',
  hybrid: 'jobPosting.modality.hybrid',
}

export function JobPostingCard({ jobPosting }: JobPostingCardProps) {
  const { t } = useTranslation()
  const { id, title, level, modality, status } = jobPosting
  const canEdit = status === 'draft' || status === 'published'

  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="text-lg font-semibold text-slate-100">{title}</h2>
        <StatusBadge status={status} />
      </div>
      <p className="mt-2 text-slate-300">{t(levelKeys[level])}</p>
      <p className="text-slate-300">{t(modalityKeys[modality])}</p>
      <ul className="mt-4 flex flex-wrap gap-4">
        <li>
          <Link className="text-blue-300 underline" to={`/panel/jobs/${id}`}>
            {t('jobPosting.actions.view')}
          </Link>
        </li>
        {canEdit ? (
          <li>
            <Link
              className="text-blue-300 underline"
              to={`/panel/jobs/${id}/edit`}
            >
              {t('jobPosting.actions.edit')}
            </Link>
          </li>
        ) : null}
      </ul>
    </article>
  )
}
