import { useCallback, useEffect, useState } from 'react'
import { Link } from '../../app/Link'
import { EmptyState } from '../../components/ui/EmptyState'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { LogoutButton } from '../auth/LogoutButton'
import { useAuth } from '../auth/useAuth'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { JobPostingCard } from './JobPostingCard'
import { getPanelJobPostingsRequest, type JobPostingSummary } from './panelApi'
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

export function JobPostingListPage() {
  const { t } = useTranslation()
  useDocumentTitle(t('panel.title'))
  const { session } = useAuth()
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

  return (
    <section
      data-route="panel"
      className="mx-auto max-w-4xl rounded-2xl border border-slate-800 bg-slate-900/60 p-8"
    >
      <h1 className="text-2xl font-bold text-slate-100">{t('panel.title')}</h1>
      {session ? (
        <p className="mt-2 text-slate-300">
          {t('panel.signedInAs')} {session.recruiter.email}
        </p>
      ) : null}
      <div className="mt-4">
        <Link
          className="rounded-lg bg-blue-800 px-4 py-2 font-semibold text-white"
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
          <ul className="grid gap-4 sm:grid-cols-2">
            {postings.map((posting) => (
              <li key={posting.id}>
                <JobPostingCard jobPosting={posting} />
              </li>
            ))}
          </ul>
        ) : null}
      </div>
      <div className="mt-8">
        <LogoutButton />
      </div>
    </section>
  )
}
