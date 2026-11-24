import type { ApplicationSort } from '../../lib/api/wire'
import { isStage, type Stage } from './stageTransitions'

/**
 * Estado del listado de postulaciones en la URL (spec 004 §10.1, plan §4.2).
 * Sustituye a `stageFilterParams.ts`. Es la única pieza que conoce los nombres
 * de los parámetros: `sort`, `only_covering_required_skills`, `stage` y `page`.
 */
export interface ApplicationListParams {
  sort: ApplicationSort
  onlyCoveringRequiredSkills: boolean
  stage: Stage | null
  page: number
}

/** Si `hadInvalidValues` es `true`, la página reescribe la URL con `replace` (D-FE-46). */
export interface ParsedListParams {
  params: ApplicationListParams
  hadInvalidValues: boolean
}

export const DEFAULT_LIST_PARAMS: Readonly<ApplicationListParams> = Object.freeze({
  sort: 'best_fit',
  onlyCoveringRequiredSkills: false,
  stage: null,
  page: 1,
})

const SORTS: readonly ApplicationSort[] = ['best_fit', 'newest']
const POSITIVE_INTEGER = /^[1-9]\d*$/

function isSort(value: string): value is ApplicationSort {
  return (SORTS as readonly string[]).includes(value)
}

/**
 * Lee los cuatro parámetros. Un valor no válido se descarta (se usa el de por
 * defecto) y se marca `hadInvalidValues`, sin tocar los demás (CA-F3-03-05, M-58).
 * Sin `sort`, la lista abre con `best_fit` (D-FE-49).
 */
export function parseApplicationListParams(search: string): ParsedListParams {
  const query = new URLSearchParams(search)
  const params: ApplicationListParams = { ...DEFAULT_LIST_PARAMS }
  let hadInvalidValues = false

  const sort = query.get('sort')
  if (sort !== null) {
    if (isSort(sort)) params.sort = sort
    else hadInvalidValues = true
  }

  const onlyCovering = query.get('only_covering_required_skills')
  if (onlyCovering !== null) {
    if (onlyCovering === 'true' || onlyCovering === 'false') {
      params.onlyCoveringRequiredSkills = onlyCovering === 'true'
    } else {
      hadInvalidValues = true
    }
  }

  const stage = query.get('stage')
  if (stage !== null) {
    if (isStage(stage)) params.stage = stage
    else hadInvalidValues = true
  }

  const page = query.get('page')
  if (page !== null) {
    if (POSITIVE_INTEGER.test(page)) params.page = Number(page)
    else hadInvalidValues = true
  }

  return { params, hadInvalidValues }
}

/** Escribe solo lo que difiere del valor por defecto, en orden fijo (D-FE-49). */
export function searchFromApplicationListParams(params: ApplicationListParams): string {
  const query = new URLSearchParams()
  if (params.sort !== DEFAULT_LIST_PARAMS.sort) query.set('sort', params.sort)
  if (params.onlyCoveringRequiredSkills) query.set('only_covering_required_skills', 'true')
  if (params.stage !== null) query.set('stage', params.stage)
  if (params.page !== DEFAULT_LIST_PARAMS.page) query.set('page', String(params.page))

  const text = query.toString()
  return text ? `?${text}` : ''
}

/** Aplica un cambio; si cambia el orden, la casilla o la etapa, vuelve a la página 1. */
export function updateApplicationListParams(
  current: ApplicationListParams,
  change: Partial<ApplicationListParams>,
): ApplicationListParams {
  const next = { ...current, ...change }
  const filtersChanged =
    next.sort !== current.sort ||
    next.onlyCoveringRequiredSkills !== current.onlyCoveringRequiredSkills ||
    next.stage !== current.stage

  return filtersChanged ? { ...next, page: 1 } : next
}

/**
 * Búsqueda del listado que el detalle usa en "Volver" (D-FE-47). Sale de
 * `history.state`, que no controla la app: se vuelve a leer y a escribir para
 * quedarse solo con los cuatro parámetros válidos. Sin ella, cadena vacía.
 */
export function listSearchFromReturnState(state: unknown): string {
  if (typeof state !== 'object' || state === null) return ''
  const { listSearch } = state as { listSearch?: unknown }
  if (typeof listSearch !== 'string') return ''
  return searchFromApplicationListParams(parseApplicationListParams(listSearch).params)
}
