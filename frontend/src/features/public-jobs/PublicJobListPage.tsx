import { useEffect, useRef, useState } from 'react'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/EmptyState'
import { ErrorState } from '../../components/ui/ErrorState'
import { FormError } from '../../components/ui/FormError'
import { LoadingState } from '../../components/ui/LoadingState'
import { normalizeError } from '../../lib/api/errors'
import { formatNumber } from '../i18n/format'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import {
  filtersFromSearch,
  searchFromFilters,
  type PublicJobFilters as Filters,
} from './filterParams'
import { PublicJobCard } from './PublicJobCard'
import { PublicJobFilters } from './PublicJobFilters'
import {
  getPublicJobPostingsRequest,
  type PublicJobPostingSummary,
} from './publicApi'
import { useDocumentTitle } from '../../app/useDocumentTitle'

interface ListState {
  /** Petición a la que pertenece este estado: filtros + reintento. */
  requestKey: string
  items: PublicJobPostingSummary[]
  page: number
  total: number
  errorCode: string | null
}

const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

function errorKey(code: string): TranslationKey {
  return errorMessageKey(code, LOAD_ERROR_CODES)
}

/** Añade una página sin repetir vacantes que ya estaban cargadas. */
function appendUnique(current: PublicJobPostingSummary[], next: PublicJobPostingSummary[]) {
  const seen = new Set(current.map((item) => item.id))
  return [...current, ...next.filter((item) => !seen.has(item.id))]
}

export function PublicJobListPage() {
  const { t, locale } = useTranslation()
  const { search, navigate } = useRouter()
  const filters = filtersFromSearch(search)
  const filterQuery = searchFromFilters(filters)
  const [attempt, setAttempt] = useState(0)
  const requestKey = `${filterQuery}#${attempt}`
  const [state, setState] = useState<ListState | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null)
  const loadingMoreRef = useRef(false)
  const listRef = useRef<HTMLUListElement>(null)
  const [focusId, setFocusId] = useState<string | null>(null)

  useDocumentTitle(t('publicJobs.title'))

  // Los enlaces antiguos con `?skill_id=` (anteriores al contrato real) se
  // limpian sin recargar: el filtro por habilidad usa ahora el slug (T-FE-14.05).
  useEffect(() => {
    if (new URLSearchParams(search).has('skill_id')) {
      navigate(`/${filterQuery}`, { replace: true })
    }
  }, [search, filterQuery, navigate])

  useEffect(() => {
    let active = true
    const { level, skill } = filtersFromSearch(filterQuery)

    getPublicJobPostingsRequest({ page: 1, level, skill })
      .then((result) => {
        if (!active) return
        setState({
          requestKey,
          items: result.items,
          page: result.page,
          total: result.total,
          errorCode: null,
        })
      })
      .catch((reason: unknown) => {
        if (!active) return
        setState({
          requestKey,
          items: [],
          page: 0,
          total: 0,
          errorCode: normalizeError(reason).code,
        })
      })

    return () => {
      active = false
    }
  }, [filterQuery, requestKey])

  // Tras «Cargar más», el foco pasa a la primera vacante nueva para no perderlo
  // cuando el botón desaparece.
  useEffect(() => {
    if (!focusId) return
    listRef.current
      ?.querySelector<HTMLAnchorElement>(`[data-job-id="${CSS.escape(focusId)}"] a`)
      ?.focus()
  }, [focusId])

  // Un estado de otra petición (filtros anteriores) no se muestra: se espera la nueva.
  const current = state?.requestKey === requestKey ? state : null
  const hasFilters = Boolean(filters.level || filters.skill)

  const applyFilters = (next: Filters) => {
    setLoadMoreError(null)
    setFocusId(null)
    navigate(`/${searchFromFilters(next)}`)
  }

  const retry = () => setAttempt((value) => value + 1)

  const loadMore = async () => {
    if (!current || loadingMoreRef.current) return
    loadingMoreRef.current = true
    setLoadingMore(true)
    setLoadMoreError(null)

    try {
      const result = await getPublicJobPostingsRequest({
        page: current.page + 1,
        level: filters.level,
        skill: filters.skill,
      })
      const firstNew = result.items.find(
        (item) => !current.items.some((loaded) => loaded.id === item.id),
      )
      setState((previous) =>
        previous && previous.requestKey === requestKey
          ? {
              ...previous,
              items: appendUnique(previous.items, result.items),
              page: result.page,
              total: result.total,
            }
          : previous,
      )
      setFocusId(firstNew?.id ?? null)
    } catch (reason) {
      setLoadMoreError(normalizeError(reason).code)
    } finally {
      loadingMoreRef.current = false
      setLoadingMore(false)
    }
  }

  const ready = current && current.errorCode === null ? current : null
  const hasMore = ready ? ready.items.length < ready.total : false

  return (
    <section data-route="home" className="mx-auto flex max-w-5xl flex-col gap-6">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold text-balance text-slate-100">
          {t('publicJobs.title')}
        </h1>
        <p className="text-slate-300">{t('publicJobs.intro')}</p>
      </header>

      <PublicJobFilters filters={filters} onChange={applyFilters} />

      {/* Una sola región educada para el recuento de resultados. */}
      <p role="status" aria-live="polite" className="text-sm text-slate-300 empty:hidden">
        {ready && ready.total > 0
          ? `${formatNumber(locale, ready.total)} ${t(
              ready.total === 1 ? 'publicJobs.resultOne' : 'publicJobs.resultMany',
            )}`
          : null}
      </p>

      {current === null ? <LoadingState message={t('common.loading')} /> : null}

      {current?.errorCode ? (
        <ErrorState
          title={t('common.errorTitle')}
          description={t(errorKey(current.errorCode))}
          retryLabel={t('common.retry')}
          onRetry={retry}
        />
      ) : null}

      {ready && ready.items.length === 0 ? (
        <EmptyState
          title={t('publicJobs.emptyTitle')}
          description={t(
            hasFilters ? 'publicJobs.emptyFilteredDescription' : 'publicJobs.emptyDescription',
          )}
        />
      ) : null}

      {ready && ready.items.length > 0 ? (
        <ul ref={listRef} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {ready.items.map((posting) => (
            <li key={posting.id} data-job-id={posting.id}>
              <PublicJobCard jobPosting={posting} />
            </li>
          ))}
        </ul>
      ) : null}

      {loadMoreError ? (
        <div className="flex flex-wrap items-center gap-3">
          <FormError>{t(errorKey(loadMoreError))}</FormError>
          <Button variant="secondary" onClick={() => void loadMore()}>
            {t('common.retry')}
          </Button>
        </div>
      ) : null}

      {ready && hasMore && !loadMoreError ? (
        <div className="flex justify-center">
          <Button
            variant="secondary"
            className="min-h-11"
            disabled={loadingMore}
            onClick={() => void loadMore()}
          >
            {loadingMore ? t('publicJobs.loadingMore') : t('publicJobs.loadMore')}
          </Button>
        </div>
      ) : null}
    </section>
  )
}
