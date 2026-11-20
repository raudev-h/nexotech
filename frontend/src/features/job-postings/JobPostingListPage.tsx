import { useCallback, useEffect, useId, useState } from 'react'
import { Link } from '../../app/Link'
import { useRouter } from '../../app/useRouter'
import { EmptyState } from '../../components/ui/EmptyState'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { JobPostingCard } from './JobPostingCard'
import { getPanelJobPostingsRequest, type JobPostingStatus, type JobPostingSummary } from './panelApi'
import {
  PANEL_STATUSES,
  panelFiltersFromSearch,
  searchFromPanelFilters,
} from './panelFilterParams'
import { useDocumentTitle } from '../../app/useDocumentTitle'

interface PanelState {
  requestId: number
  postings: JobPostingSummary[] | null
  errorCode: string | null
}

const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

function listErrorKey(code: string): TranslationKey {
  return errorMessageKey(code, LOAD_ERROR_CODES)
}

const STATUS_KEYS: Record<JobPostingStatus, TranslationKey> = {
  draft: 'jobPosting.status.draft',
  published: 'jobPosting.status.published',
  closed: 'jobPosting.status.closed',
}

type StatusOption = JobPostingStatus | 'all'

interface StatusFilterProps {
  postings: JobPostingSummary[]
  selected: StatusOption
  onSelect: (status: StatusOption) => void
}

/**
 * Filtro por estado (T-FE-17.08): un grupo de opciones nativo, que se maneja
 * con Tab y flechas, presentado como control segmentado. Cada opción lleva su
 * recuento. La opción elegida se distingue por relleno y por negrita, no solo
 * por el color.
 */
function StatusFilter({ postings, selected, onSelect }: StatusFilterProps) {
  const { t } = useTranslation()
  const name = useId()
  const options: { value: StatusOption; label: string; count: number }[] = [
    { value: 'all', label: t('panel.filter.all'), count: postings.length },
    ...PANEL_STATUSES.map((status) => ({
      value: status,
      label: t(STATUS_KEYS[status]),
      count: postings.filter((posting) => posting.status === status).length,
    })),
  ]

  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 text-sm font-semibold text-fg-muted">{t('panel.filter.legend')}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <label
            key={option.value}
            className="cursor-pointer rounded-lg border border-line-strong px-3 py-1.5 text-sm text-fg transition-colors hover:bg-hover has-checked:border-brand has-checked:bg-brand has-checked:font-semibold has-checked:text-on-brand has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-focus"
          >
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={selected === option.value}
              onChange={() => onSelect(option.value)}
              className="sr-only"
            />
            {`${option.label} (${option.count})`}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function JobPostingListPage() {
  const { t } = useTranslation()
  useDocumentTitle(t('panel.title'))
  const { session } = useAuth()
  const { search, navigate } = useRouter()
  const { status } = panelFiltersFromSearch(search)
  const token = session?.token ?? null
  const [state, setState] = useState<PanelState>({
    requestId: 0,
    postings: null,
    errorCode: null,
  })
  const [reloadCount, setReloadCount] = useState(0)

  useEffect(() => {
    if (!token) {
      return
    }

    let active = true

    getPanelJobPostingsRequest(token)
      .then((postings) => {
        if (active) {
          setState({ requestId: reloadCount, postings, errorCode: null })
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setState({
            requestId: reloadCount,
            postings: null,
            errorCode: normalizeError(reason).code,
          })
        }
      })

    return () => {
      active = false
    }
  }, [token, reloadCount])

  const retry = useCallback(() => setReloadCount((count) => count + 1), [])
  const isCurrentRequest = state.requestId === reloadCount
  const postings = isCurrentRequest ? state.postings : null
  const errorCode = isCurrentRequest ? state.errorCode : null
  const visible = postings?.filter((posting) => !status || posting.status === status) ?? []

  return (
    <section
      data-route="panel"
      className="mx-auto max-w-4xl rounded-2xl border border-line bg-surface p-8"
    >
      <h1 className="text-2xl font-bold text-fg">{t('panel.title')}</h1>
      {session ? (
        <p className="mt-2 text-fg-muted">
          {t('panel.signedInAs')} {session.recruiter.email}
        </p>
      ) : null}
      <div className="mt-4">
        <Link
          className="rounded-lg bg-brand px-4 py-2 font-semibold text-on-brand"
          to="/panel/jobs/new"
        >
          {t('panel.newJob')}
        </Link>
      </div>
      <div className="mt-6">
        {errorCode ? (
          <ErrorState
            title={t('common.errorTitle')}
            description={t(listErrorKey(errorCode))}
            retryLabel={t('common.retry')}
            onRetry={retry}
          />
        ) : null}
        {!errorCode && postings === null ? (
          <LoadingState message={t('common.loading')} />
        ) : null}
        {!errorCode && postings?.length === 0 ? (
          <EmptyState
            title={t('panel.emptyTitle')}
            description={t('panel.emptyDescription')}
          />
        ) : null}
        {!errorCode && postings && postings.length > 0 ? (
          <div className="flex flex-col gap-5">
            <StatusFilter
              postings={postings}
              selected={status ?? 'all'}
              onSelect={(next) =>
                navigate(`/panel${searchFromPanelFilters(next === 'all' ? {} : { status: next })}`)
              }
            />
            {visible.length > 0 ? (
              <ul className="grid gap-4 sm:grid-cols-2">
                {visible.map((posting) => (
                  <li key={posting.id}>
                    <JobPostingCard jobPosting={posting} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-fg-muted">{t('panel.filter.empty')}</p>
            )}
          </div>
        ) : null}
      </div>
    </section>
  )
}
