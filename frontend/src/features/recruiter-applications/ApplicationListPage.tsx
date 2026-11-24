import { useEffect, useId, useState } from 'react'
import { Link } from '../../app/Link'
import { matchRoute } from '../../app/routes'
import { useDocumentTitle } from '../../app/useDocumentTitle'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { ErrorState } from '../../components/ui/ErrorState'
import { FormError } from '../../components/ui/FormError'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { useTranslation } from '../i18n/useTranslation'
import { getJobPostingRequest } from '../job-postings/panelApi'
import { AnalysisStatusBadge } from '../verified-profile/AnalysisStatusBadge'
import { listApplicationsRequest, type ApplicationSummary } from './recruiterApplicationsApi'
import { StageBadge } from './StageBadge'
import {
  parseApplicationListParams,
  searchFromApplicationListParams,
  updateApplicationListParams,
} from './applicationListParams'
import { STAGE_LABEL_KEYS } from './stageLabels'
import { STAGES, type Stage } from './stageTransitions'

const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

interface JobState {
  key: string
  title: string | null
  errorCode: string | null
}

interface ListState {
  key: string
  items: ApplicationSummary[]
  page: number
  total: number
  errorCode: string | null
}

/** Añade una página sin repetir filas, por si el listado cambió entre peticiones. */
function appendUnique(current: ApplicationSummary[], next: ApplicationSummary[]) {
  const seen = new Set(current.map((item) => item.id))
  return [...current, ...next.filter((item) => !seen.has(item.id))]
}

interface StageFilterProps {
  selected: Stage | 'all'
  onSelect: (stage: Stage | 'all') => void
}

/** Mismo control segmentado que el filtro por estado del panel (T-FE-17.08). */
function StageFilter({ selected, onSelect }: StageFilterProps) {
  const { t } = useTranslation()
  const name = useId()
  const options: { value: Stage | 'all'; label: string }[] = [
    { value: 'all', label: t('recruiterApplications.filter.all') },
    ...STAGES.map((stage) => ({ value: stage, label: t(STAGE_LABEL_KEYS[stage]) })),
  ]

  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 text-sm font-semibold text-fg-muted">
        {t('recruiterApplications.filter.label')}
      </legend>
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
            {option.label}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function Accounts({ application }: { application: ApplicationSummary }) {
  const { t } = useTranslation()
  const accounts = [
    [t('recruiterApplications.detail.githubUsername'), application.githubUsername],
    [t('recruiterApplications.detail.gitlabUsername'), application.gitlabUsername],
  ].filter((pair): pair is [string, string] => Boolean(pair[1]))

  if (accounts.length === 0) {
    return <span className="text-fg-muted">{t('recruiterApplications.detail.noAccount')}</span>
  }

  return (
    <span className="flex flex-col">
      {accounts.map(([provider, username]) => (
        <span key={provider}>
          <span className="text-fg-muted">{provider}</span> <span className="font-mono">{username}</span>
        </span>
      ))}
    </span>
  )
}

/**
 * Postulaciones de una vacante (RF-B-09, CA-B-09-01/02): de la más reciente a
 * la más antigua, con filtro por etapa en la URL y "Cargar más". Sin email en
 * las filas: solo se ve en el detalle. Cada fila trae solo `analysisStatus`;
 * el perfil completo se pide al abrir el detalle (CA-F1-04-03).
 */
export function ApplicationListPage() {
  const { t, formatDate } = useTranslation()
  const { session } = useAuth()
  const token = session?.token ?? null
  const { pathname, search, navigate } = useRouter()
  const jobOpeningId = matchRoute(pathname).params.id ?? ''
  const listParams = parseApplicationListParams(search).params
  // El orden viaja siempre a la API; sin `sort` en la URL, `best_fit` (D-FE-49).
  const { stage, sort } = listParams
  const [attempt, setAttempt] = useState(0)
  const jobKey = `${jobOpeningId}#${attempt}`
  const listKey = `${jobOpeningId}#${stage ?? ''}#${sort}#${attempt}`
  const [job, setJob] = useState<JobState | null>(null)
  const [list, setList] = useState<ListState | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null)
  const captionId = useId()

  useEffect(() => {
    if (!token) return
    let active = true
    getJobPostingRequest(token, jobOpeningId)
      .then((detail) => {
        if (active) setJob({ key: jobKey, title: detail.title, errorCode: null })
      })
      .catch((reason: unknown) => {
        if (active) setJob({ key: jobKey, title: null, errorCode: normalizeError(reason).code })
      })
    return () => {
      active = false
    }
  }, [token, jobOpeningId, jobKey])

  // Cambiar el filtro vuelve a la página 1 (CA-B-09-02).
  useEffect(() => {
    if (!token) return
    let active = true
    listApplicationsRequest(token, jobOpeningId, { stage, sort, page: 1 })
      .then((page) => {
        if (active) {
          setList({ key: listKey, items: page.items, page: page.page, total: page.total, errorCode: null })
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setList({ key: listKey, items: [], page: 0, total: 0, errorCode: normalizeError(reason).code })
        }
      })
    return () => {
      active = false
    }
  }, [token, jobOpeningId, stage, sort, listKey])

  const currentJob = job?.key === jobKey ? job : null
  const currentList = list?.key === listKey ? list : null
  useDocumentTitle(
    currentJob?.title ? `${t('recruiterApplications.title')} · ${currentJob.title}` : undefined,
  )

  async function loadMore() {
    if (!token || !currentList || loadingMore) return
    setLoadingMore(true)
    setLoadMoreError(null)
    try {
      const next = await listApplicationsRequest(token, jobOpeningId, {
        stage,
        sort,
        page: currentList.page + 1,
      })
      setList((current) =>
        current && current.key === listKey
          ? { ...current, items: appendUnique(current.items, next.items), page: next.page, total: next.total }
          : current,
      )
    } catch (reason) {
      setLoadMoreError(normalizeError(reason).code)
    } finally {
      setLoadingMore(false)
    }
  }

  function selectStage(next: Stage | 'all') {
    setLoadMoreError(null)
    const params = updateApplicationListParams(listParams, { stage: next === 'all' ? null : next })
    navigate(`${pathname}${searchFromApplicationListParams(params)}`)
  }

  const notFound =
    currentJob?.errorCode === 'job_opening_not_found' || currentList?.errorCode === 'job_opening_not_found'
  const errorCode = currentJob?.errorCode ?? currentList?.errorCode ?? null

  let body
  if (notFound) {
    body = (
      <>
        <h1 className="text-2xl font-bold text-fg">{t('publicJobs.notFoundTitle')}</h1>
        <p className="text-fg-muted">{t('errors.jobPostingNotFound')}</p>
      </>
    )
  } else if (errorCode) {
    body = (
      <ErrorState
        title={t('common.errorTitle')}
        description={t(errorMessageKey(errorCode, LOAD_ERROR_CODES))}
        retryLabel={t('common.retry')}
        onRetry={() => setAttempt((value) => value + 1)}
      />
    )
  } else if (!currentJob || !currentList) {
    body = <LoadingState message={t('common.loading')} />
  } else {
    const { items, total } = currentList
    body = (
      <>
        <header className="flex flex-col gap-1">
          <p className="text-sm font-semibold tracking-wide text-fg-muted uppercase">
            {t('recruiterApplications.title')}
          </p>
          <h1 className="text-2xl font-bold break-words text-fg">{currentJob.title}</h1>
        </header>

        <StageFilter selected={stage ?? 'all'} onSelect={selectStage} />

        {items.length === 0 ? (
          <p className="text-fg-muted">
            {t(stage ? 'recruiterApplications.emptyFiltered' : 'recruiterApplications.empty')}
          </p>
        ) : (
          // Región con nombre y enfocable: con el teclado se puede desplazar si no cabe.
          <div
            role="region"
            aria-labelledby={captionId}
            tabIndex={0}
            className="applications-table-wrapper overflow-auto rounded-lg border border-line focus-visible:outline-2 focus-visible:outline-focus"
          >
            <table className="applications-table w-full border-collapse text-start">
              <caption id={captionId} className="sr-only">
                {t('recruiterApplications.title')}
              </caption>
              <thead className="bg-sunken text-sm text-fg-muted">
                <tr>
                  <th scope="col" className="px-4 py-3 text-start font-semibold">
                    {t('recruiterApplications.columns.candidate')}
                  </th>
                  <th scope="col" className="px-4 py-3 text-start font-semibold">
                    {t('recruiterApplications.columns.appliedAt')}
                  </th>
                  <th scope="col" className="px-4 py-3 text-start font-semibold">
                    {t('recruiterApplications.columns.stage')}
                  </th>
                  <th scope="col" className="px-4 py-3 text-start font-semibold">
                    {t('recruiterApplications.columns.accounts')}
                  </th>
                  <th scope="col" className="px-4 py-3 text-start font-semibold">
                    {t('recruiterApplications.columns.analysis')}
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((application) => (
                  <tr key={application.id} className="border-t border-line align-top">
                    <th scope="row" className="px-4 py-3 text-start font-semibold">
                      <Link
                        to={`/panel/applications/${application.id}`}
                        className="text-link underline underline-offset-4 hover:text-link-hover"
                      >
                        {application.candidateName}
                      </Link>
                    </th>
                    <td data-label={t('recruiterApplications.columns.appliedAt')} className="px-4 py-3 text-fg">
                      <time dateTime={application.createdAt}>{formatDate(application.createdAt)}</time>
                    </td>
                    <td data-label={t('recruiterApplications.columns.stage')} className="px-4 py-3">
                      <StageBadge stage={application.stage} />
                    </td>
                    <td data-label={t('recruiterApplications.columns.accounts')} className="px-4 py-3 text-sm text-fg">
                      <Accounts application={application} />
                    </td>
                    <td data-label={t('recruiterApplications.columns.analysis')} className="px-4 py-3">
                      <AnalysisStatusBadge status={application.analysisStatus} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {loadMoreError ? (
          <FormError>{t(errorMessageKey(loadMoreError, LOAD_ERROR_CODES))}</FormError>
        ) : null}

        {items.length < total ? (
          <Button variant="secondary" onClick={loadMore} disabled={loadingMore} className="self-start">
            {loadingMore ? t('recruiterApplications.loadingMore') : t('recruiterApplications.loadMore')}
          </Button>
        ) : null}
      </>
    )
  }

  return (
    <section
      data-route="panelJobApplications"
      className="mx-auto flex max-w-5xl flex-col gap-6 rounded-2xl border border-line bg-surface p-8"
    >
      <Link
        to={`/panel/jobs/${jobOpeningId}`}
        className="self-start text-link underline hover:text-link-hover"
      >
        <span aria-hidden="true">← </span>
        {t('recruiterApplications.backToJob')}
      </Link>
      {body}
    </section>
  )
}
