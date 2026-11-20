import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { ErrorState } from '../../components/ui/ErrorState'
import { FormError } from '../../components/ui/FormError'
import { GlassPanel } from '../../components/ui/GlassPanel'
import { LoadingState } from '../../components/ui/LoadingState'
import { DecorativeRings } from '../../components/ui/DecorativeRings'
import { PhotoScreen } from '../../components/ui/PhotoScreen'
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
import { useHeaderReveal } from '../../app/useHeaderReveal'
import { withFilterTransition } from '../../app/viewTransition'

interface ListState {
  /** Petición a la que pertenece este estado: filtros + reintento. */
  requestKey: string
  items: PublicJobPostingSummary[]
  page: number
  total: number
  errorCode: string | null
  /** Si la petición llevaba filtros: el recuento y el vacío lo dicen. */
  filtered: boolean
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

/** Estado (carga, vacío o error) en cristal, centrado en la columna de vacantes (T-FE-17.05). */
function StatePanel({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-[calc(100svh-6rem)] items-center">
      <GlassPanel className="w-full p-8">{children}</GlassPanel>
    </div>
  )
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
  // La barra de filtros se oculta y reaparece con la cabecera (T-FE-17b.05).
  const barRef = useRef<HTMLElement>(null)
  const { hidden: barHidden } = useHeaderReveal(true, barRef)
  const hasShownResultsRef = useRef(false)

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
    const filtered = Boolean(level || skill)

    getPublicJobPostingsRequest({ page: 1, level, skill })
      .then((result) => {
        if (!active) return
        const apply = () =>
          setState({
            requestKey,
            items: result.items,
            page: result.page,
            total: result.total,
            errorCode: null,
            filtered,
          })
        // Al cambiar de filtro los resultados nuevos entran con un fundido; la
        // primera carga no se anima.
        if (hasShownResultsRef.current) withFilterTransition(apply)
        else apply()
        hasShownResultsRef.current = true
      })
      .catch((reason: unknown) => {
        if (!active) return
        setState({
          requestKey,
          items: [],
          page: 0,
          total: 0,
          errorCode: normalizeError(reason).code,
          filtered,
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

  // Estado de la petición actual. Uno de otra petición (filtros anteriores) no
  // se usa para paginar, pero sí se sigue mostrando mientras llega el nuevo.
  const current = state?.requestKey === requestKey ? state : null

  const applyFilters = (next: Filters) => {
    setLoadMoreError(null)
    setFocusId(null)
    navigate(`/${searchFromFilters(next)}`)
  }

  const retry = () => setAttempt((value) => value + 1)

  /**
   * Página siguiente. Desde el botón, el foco pasa a la primera vacante nueva;
   * desde el scroll no se mueve: el usuario sigue donde estaba (T-FE-17.04).
   */
  const loadMore = async (origin: 'button' | 'scroll' = 'button') => {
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
      if (origin === 'button') setFocusId(firstNew?.id ?? null)
    } catch (reason) {
      setLoadMoreError(normalizeError(reason).code)
    } finally {
      loadingMoreRef.current = false
      setLoadingMore(false)
    }
  }

  const ready = current && current.errorCode === null ? current : null
  // Al cambiar de filtro se mantienen los resultados anteriores (atenuados)
  // hasta que llegan los nuevos: sin «Cargando…» ni saltos en la barra.
  const stale = !current && state && state.errorCode === null ? state : null
  const visible = ready ?? stale
  const refreshing = stale !== null
  const hasMore = ready ? ready.items.length < ready.total : false
  const canAutoLoad = Boolean(ready && hasMore && !loadMoreError)

  // Carga al hacer scroll: un centinela tras la última vacante pide la página
  // siguiente cuando se acerca al área visible. «Cargar más» queda como
  // alternativa para teclado y lectores de pantalla.
  const sentinelRef = useRef<HTMLDivElement>(null)
  const loadMoreRef = useRef(loadMore)
  useEffect(() => {
    loadMoreRef.current = loadMore
  })
  useEffect(() => {
    const sentinel = sentinelRef.current
    if (!canAutoLoad || !sentinel || typeof window.IntersectionObserver !== 'function') return
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) void loadMoreRef.current('scroll')
      },
      { rootMargin: '0px 0px 50% 0px' },
    )
    observer.observe(sentinel)
    return () => observer.disconnect()
  }, [canAutoLoad, ready?.items.length])

  const countText = visible
    ? `${formatNumber(locale, visible.total)} ${t(
        visible.filtered
          ? visible.total === 1
            ? 'publicJobs.countFilteredOne'
            : 'publicJobs.countFilteredMany'
          : visible.total === 1
            ? 'publicJobs.countTotalOne'
            : 'publicJobs.countTotalMany',
      )}`
    : null

  return (
    <PhotoScreen background="vacantes" scrim="left">
      <DecorativeRings />
      <div data-route="home" className="snap-start px-4 pt-36 pb-20 sm:pt-24 md:pt-40 lg:px-10">
        {/* Barra de filtros (T-FE-17b.05): en móvil, en el flujo y plegable; desde
            768 px, fija bajo la cabecera, y se oculta y reaparece con ella; también
            reaparece si el foco llega con el tabulador (`useHeaderReveal`). */}
        <aside
          ref={barRef}
          aria-label={t('publicJobs.filtersTitle')}
          data-hidden={String(barHidden)}
          className={`z-10 transition-transform duration-300 motion-reduce:transition-none md:pointer-events-none md:fixed md:inset-x-0 md:top-16 md:px-4 lg:px-10 ${
            barHidden ? 'md:-translate-y-[calc(100%+5rem)]' : ''
          }`}
        >
          <GlassPanel className="pointer-events-auto flex flex-col gap-3 p-4 md:inline-flex md:flex-row md:flex-wrap md:items-center md:gap-x-6 md:gap-y-2 md:px-5 md:py-2.5">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h1 className="text-xl font-semibold tracking-tight text-fg md:text-base">
                {t('publicJobs.title')}
              </h1>
              {/* Una sola región educada para el recuento (T-FE-17.02). */}
              <p role="status" aria-live="polite" className="text-sm text-fg-soft empty:hidden">
                {countText}
              </p>
            </div>
            <PublicJobFilters filters={filters} onChange={applyFilters} />
          </GlassPanel>
        </aside>

        {/* Una sola columna a la izquierda: la derecha de la foto queda libre. */}
        <section
          aria-label={t('publicJobs.listLabel')}
          aria-busy={refreshing}
          className={`mt-6 max-w-[46rem] min-w-0 transition-opacity duration-300 motion-reduce:transition-none md:mt-0 ${
            refreshing ? 'opacity-60' : ''
          }`}
        >
          {current === null && !stale ? (
            <StatePanel>
              <LoadingState message={t('common.loading')} />
            </StatePanel>
          ) : null}

          {current?.errorCode ? (
            <StatePanel>
              <ErrorState
                title={t('common.errorTitle')}
                description={t(errorKey(current.errorCode))}
                retryLabel={t('common.retry')}
                onRetry={retry}
              />
            </StatePanel>
          ) : null}

          {visible && visible.items.length === 0 ? (
            // Sin vacantes: mismo formato que una vacante (titular sobre la foto, sin caja).
            <div
              data-empty=""
              className="flex min-h-[calc(100svh-6rem)] flex-col justify-center gap-6 py-8 md:min-h-[calc(100svh-9rem)]"
            >
              <h2 className="text-[clamp(2.25rem,4.5vw,4rem)] leading-[1.05] font-semibold tracking-tight text-balance text-fg">
                {t('publicJobs.emptyTitle')}
              </h2>
              <p className="max-w-[40ch] text-lg text-fg-soft">
                {t(visible.filtered ? 'publicJobs.emptyFilteredDescription' : 'publicJobs.emptyDescription')}
              </p>
            </div>
          ) : null}

          {visible && visible.items.length > 0 ? (
            // Una vacante por pantalla: cada una ocupa la altura visible y encaja al desplazar.
            <ul ref={listRef}>
              {visible.items.map((posting) => (
                <li
                  key={posting.id}
                  data-job-id={posting.id}
                  className="flex min-h-[calc(100svh-6rem)] snap-start items-center py-8 md:min-h-[calc(100svh-9rem)]"
                >
                  <PublicJobCard jobPosting={posting} filterQuery={filterQuery} />
                </li>
              ))}
            </ul>
          ) : null}

          {canAutoLoad ? (
            <div ref={sentinelRef} data-load-more-sentinel="" aria-hidden="true" className="h-px" />
          ) : null}

          {loadMoreError ? (
            <div className="flex snap-end flex-wrap items-center justify-center gap-3 py-8">
              <FormError>{t(errorKey(loadMoreError))}</FormError>
              <Button variant="secondary" onClick={() => void loadMore()}>
                {t('common.retry')}
              </Button>
            </div>
          ) : null}

          {ready && hasMore && !loadMoreError ? (
            <div className="flex snap-end justify-center py-8">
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
      </div>
    </PhotoScreen>
  )
}
