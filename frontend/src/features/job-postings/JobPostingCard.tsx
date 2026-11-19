import { Link } from '../../app/Link'
import { StatusBadge } from '../../components/ui/StatusBadge'
import { useTranslation } from '../i18n/useTranslation'
import { canEditJobPosting, levelKeys, modalityKeys } from './jobPostingLabels'
import type { JobPostingSummary } from './panelApi'

interface JobPostingCardProps {
  jobPosting: JobPostingSummary
}

export function JobPostingCard({ jobPosting }: JobPostingCardProps) {
  const { t } = useTranslation()
  const { id, title, level, modality, status } = jobPosting
  const canEdit = canEditJobPosting(status)

  return (
    <article className="rounded-xl border border-line bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="text-lg font-semibold text-fg">{title}</h2>
        <StatusBadge status={status} />
      </div>
      <p className="mt-2 text-fg-muted">{t(levelKeys[level])}</p>
      <p className="text-fg-muted">{t(modalityKeys[modality])}</p>
      <ul className="mt-4 flex flex-wrap gap-4">
        <li>
          <Link className="text-link underline" to={`/panel/jobs/${id}`}>
            {t('jobPosting.actions.view')}
          </Link>
        </li>
        {canEdit ? (
          <li>
            <Link
              className="text-link underline"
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
