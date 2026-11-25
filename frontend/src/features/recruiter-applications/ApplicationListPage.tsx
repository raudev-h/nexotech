import { useEffect, useId, useState } from 'react'
import { Link } from '../../app/Link'
import { matchRoute } from '../../app/routes'
import { useDocumentTitle } from '../../app/useDocumentTitle'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { useAuth } from '../auth/useAuth'
import { FeedbackOverdueBadge } from '../feedback/FeedbackOverdueBadge'
import { CoversRequiredBadge } from '../fit/CoversRequiredBadge'
import { FitScore } from '../fit/FitScore'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { useTranslation } from '../i18n/useTranslation'
import { getJobPostingRequest } from '../job-postings/panelApi'
import { AnalysisStatusBadge } from '../verified-profile/AnalysisStatusBadge'
import {
  APPLICATIONS_PAGE_SIZE,
  listApplicationsRequest,
  type ApplicationSort,
  type ApplicationSummary,
} from './recruiterApplicationsApi'
import { StageBadge } from './StageBadge'
import {
  parseApplicationListParams,
  searchFromApplicationListParams,
  updateApplicationListParams,
  type ApplicationListParams,
} from './applicationListParams'
import { STAGE_LABEL_KEYS } from './stageLabels'
import { STAGES, type Stage } from './stageTransitions'

const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

/** Lo que el listado deja en `history.state` al abrir un detalle (plan §4.2, D-FE-47). */
export interface ListReturnState {
  listSearch: string
}

interface JobState {
  key: string
  title: string | null
  errorCode: string | null
}

/** Una página ya cargada, ligada a la búsqueda que la pidió (plan §4.2). */
interface ListState {
  key: string
  items: ApplicationSummary[]
  page: number
  pageSize: number
  total: number
  errorCode: string | null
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

interface SortAndCoverageProps {
  sort: ApplicationSort
  onlyCovering: boolean
  onSortChange: (sort: ApplicationSort) => void
  onOnlyCoveringChange: (value: boolean) => void
}

/** Selector de orden y casilla "Solo quienes cubren los obligatorios" (spec 004 §10.1). */
function SortAndCoverage({ sort, onlyCovering, onSortChange, onOnlyCoveringChange }: SortAndCoverageProps) {
  const { t } = useTranslation()
  const sortId = useId()
  const sortOptions: { value: ApplicationSort; label: string }[] = [
    { value: 'best_fit', label: t('fit.sortBestFit') },
    { value: 'newest', label: t('fit.sortNewest') },
  ]

  return (
    <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
      <div className="flex flex-col gap-2">
        <label htmlFor={sortId} className="text-sm font-semibold text-fg-muted">
          {t('recruiterApplications.sort.label')}
        </label>
        <select
          id={sortId}
          value={sort}
          onChange={(event) => onSortChange(event.target.value as ApplicationSort)}
          className="min-h-11 rounded-lg border border-line-strong bg-surface px-3 py-2 text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
        >
          {sortOptions.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
      <label className="flex min-h-11 cursor-pointer items-center gap-2 text-fg">
        <input
          type="checkbox"
          checked={onlyCovering}
          onChange={(event) => onOnlyCoveringChange(event.target.checked)}
          className="size-5 accent-brand"
        />
        {t('fit.onlyCovering')}
      </label>
    </div>
  )
}

interface PaginationProps {
  page: number
  totalPages: number
  onPageChange: (page: number) => void
}

/** Anterior / siguiente con "Página N de M"; `page` vive en la URL (D-FE-48). */
function Pagination({ page, totalPages, onPageChange }: PaginationProps) {
  const { t, translateWithValues } = useTranslation()

  return (
    <nav
      aria-label={t('recruiterApplications.pagination.label')}
      className="flex flex-wrap items-center gap-3"
    >
      <Button variant="secondary" onClick={() => onPageChange(page - 1)} disabled={page <= 1}>
        {t('recruiterApplications.pagination.previous')}
      </Button>
      <p className="text-sm text-fg-muted">
        {translateWithValues('recruiterApplications.pagination.pageOf', { page, totalPages })}
      </p>
      <Button variant="secondary" onClick={() => onPageChange(page + 1)} disabled={page >= totalPages}>
        {t('recruiterApplications.pagination.next')}
      </Button>
    </nav>
  )
}

/** Desde la spec v0.5 la única cuenta es la de GitHub. */
function Accounts({ application }: { application: ApplicationSummary }) {
  const { t } = useTranslation()

  if (!application.githubUsername) {
    return <span className="text-fg-muted">{t('recruiterApplications.detail.noAccount')}</span>
  }

  return (
    <span>
      <span className="text-fg-muted">{t('recruiterApplications.detail.githubUsername')}</span>{' '}
      <span className="font-mono">{application.githubUsername}</span>
    </span>
  )
}

/**
 * Postulaciones de una vacante (RF-B-09, RF-F3-01, RF-F3-03). Los cuatro
 * parámetros (`sort`, `only_covering_required_skills`, `stage`, `page`) viven
 * en la URL; sin `sort` se pide `best_fit` (D-FE-49) y un valor no válido se
 * quita de la URL con `replace` antes de pedir nada (D-FE-46). El orden y la
 * puntuación los decide el backend: aquí solo se pintan (D-FE-45). Sin email
 * en las filas y sin pedir el perfil completo (CA-F1-04-03).
 */
export function ApplicationListPage() {
  const { t, formatDate } = useTranslation()
  const { session } = useAuth()
  const token = session?.token ?? null
  const { pathname, search, navigate } = useRouter()
  const jobOpeningId = matchRoute(pathname).params.id ?? ''
  const { params: listParams, hadInvalidValues } = parseApplicationListParams(search)
  const { stage, sort, onlyCoveringRequiredSkills, page } = listParams
  const listSearch = searchFromApplicationListParams(listParams)
  const [jobAttempt, setJobAttempt] = useState(0)
  const [listAttempt, setListAttempt] = useState(0)
  const jobKey = `${jobOpeningId}#${jobAttempt}`
  const listKey = `${jobOpeningId}#${listSearch}#${jobAttempt}#${listAttempt}`
  const [job, setJob] = useState<JobState | null>(null)
  const [list, setList] = useState<ListState | null>(null)
  const captionId = useId()

  // Una URL con valores no válidos se reescribe sin ellos y sin entrada nueva en el historial.
  useEffect(() => {
    if (hadInvalidValues) navigate(`${pathname}${listSearch}`, { replace: true })
  }, [hadInvalidValues, navigate, pathname, listSearch])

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

  useEffect(() => {
    // Mientras la URL tenga un valor no válido no se llama a la API (CA-F3-03-05).
    if (!token || hadInvalidValues) return
    let active = true
    listApplicationsRequest(token, jobOpeningId, { stage, sort, onlyCoveringRequiredSkills, page })
      .then((result) => {
        if (active) {
          setList({
            key: listKey,
            items: result.items,
            page: result.page,
            pageSize: result.pageSize,
            total: result.total,
            errorCode: null,
          })
        }
      })
      .catch((reason: unknown) => {
        if (active) {
          setList({
            key: listKey,
            items: [],
            page,
            pageSize: APPLICATIONS_PAGE_SIZE,
            total: 0,
            errorCode: normalizeError(reason).code,
          })
        }
      })
    return () => {
      active = false
    }
  }, [token, hadInvalidValues, jobOpeningId, stage, sort, onlyCoveringRequiredSkills, page, listKey])

  const currentJob = job?.key === jobKey ? job : null
  const currentList = list?.key === listKey ? list : null
  useDocumentTitle(
    currentJob?.title ? `${t('recruiterApplications.title')} · ${currentJob.title}` : undefined,
  )

  /** Cambiar orden, casilla o etapa vuelve a la página 1 (CA-F3-03-05). */
  function updateParams(change: Partial<ApplicationListParams>) {
    const next = updateApplicationListParams(listParams, change)
    navigate(`${pathname}${searchFromApplicationListParams(next)}`)
  }

  const notFound =
    currentJob?.errorCode === 'job_opening_not_found' || currentList?.errorCode === 'job_opening_not_found'
  const hasFilters = stage !== null || onlyCoveringRequiredSkills
  const returnState: ListReturnState = { listSearch }

  function results() {
    if (!currentList) {
      return <LoadingState message={t('common.loading')} />
    }
    if (currentList.errorCode) {
      return (
        <ErrorState
          title={t('fit.errorState')}
          description={t(errorMessageKey(currentList.errorCode, LOAD_ERROR_CODES))}
          retryLabel={t('fit.retry')}
          onRetry={() => setListAttempt((value) => value + 1)}
        />
      )
    }

    const { items, total, pageSize } = currentList
    const totalPages = Math.max(1, Math.ceil(total / pageSize))

    return (
      <>
        {items.length === 0 ? (
          <p className="text-fg-muted">{t(hasFilters ? 'fit.emptyFilteredState' : 'fit.emptyState')}</p>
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
                    {t('fit.scoreColumn')}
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
                        state={returnState}
                        className="text-link underline underline-offset-4 hover:text-link-hover"
                      >
                        {application.candidateName}
                      </Link>
                    </th>
                    <td data-label={t('fit.scoreColumn')} className="px-4 py-3">
                      <span className="flex flex-col items-start gap-1">
                        <FitScore score={application.fitScore} analysisStatus={application.analysisStatus} />
                        <CoversRequiredBadge covers={application.coversAllRequiredSkills} />
                      </span>
                    </td>
                    <td data-label={t('recruiterApplications.columns.appliedAt')} className="px-4 py-3 text-fg">
                      <time dateTime={application.createdAt}>{formatDate(application.createdAt)}</time>
                    </td>
                    <td data-label={t('recruiterApplications.columns.stage')} className="px-4 py-3">
                      {/* F6 · la marca va bajo la etapa, sin columna nueva (D-FE-64, RNF-FE-03). */}
                      <span className="flex flex-col items-start gap-1">
                        <StageBadge stage={application.stage} />
                        <FeedbackOverdueBadge overdue={application.feedbackOverdue} />
                      </span>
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

        {totalPages > 1 || page > 1 ? (
          <Pagination page={page} totalPages={totalPages} onPageChange={(next) => updateParams({ page: next })} />
        ) : null}
      </>
    )
  }

  let body
  if (notFound) {
    body = (
      <>
        <h1 className="text-2xl font-bold text-fg">{t('publicJobs.notFoundTitle')}</h1>
        <p className="text-fg-muted">{t('errors.jobPostingNotFound')}</p>
      </>
    )
  } else if (currentJob?.errorCode) {
    body = (
      <ErrorState
        title={t('common.errorTitle')}
        description={t(errorMessageKey(currentJob.errorCode, LOAD_ERROR_CODES))}
        retryLabel={t('common.retry')}
        onRetry={() => setJobAttempt((value) => value + 1)}
      />
    )
  } else if (!currentJob) {
    body = <LoadingState message={t('common.loading')} />
  } else {
    body = (
      <>
        <header className="flex flex-col gap-1">
          <p className="text-sm font-semibold tracking-wide text-fg-muted uppercase">
            {t('recruiterApplications.title')}
          </p>
          <h1 className="text-2xl font-bold break-words text-fg">{currentJob.title}</h1>
        </header>

        <div className="flex flex-col gap-4">
          <StageFilter
            selected={stage ?? 'all'}
            onSelect={(next) => updateParams({ stage: next === 'all' ? null : next })}
          />
          <SortAndCoverage
            sort={sort}
            onlyCovering={onlyCoveringRequiredSkills}
            onSortChange={(next) => updateParams({ sort: next })}
            onOnlyCoveringChange={(next) => updateParams({ onlyCoveringRequiredSkills: next })}
          />
        </div>

        {results()}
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
