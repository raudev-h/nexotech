import type { TranslationKey } from '../../features/i18n/i18n'
import { useTranslation } from '../../features/i18n/useTranslation'
import type { components } from '../../lib/api/types.gen'

type JobPostingStatus = components['schemas']['JobOpeningStatus']

interface StatusBadgeProps {
  status: JobPostingStatus
}

const statusKeys: Record<JobPostingStatus, TranslationKey> = {
  draft: 'jobPosting.status.draft',
  published: 'jobPosting.status.published',
  closed: 'jobPosting.status.closed',
}

const statusClasses: Record<JobPostingStatus, string> = {
  draft: 'border-slate-500 text-slate-200',
  published: 'border-emerald-600 text-emerald-300',
  closed: 'border-red-600 text-red-300',
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const { t } = useTranslation()

  return (
    <span
      data-status={status}
      className={`rounded-full border px-3 py-1 text-sm font-semibold ${statusClasses[status]}`}
    >
      {t(statusKeys[status])}
    </span>
  )
}
