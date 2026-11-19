import type { SeniorityLevel } from './publicApi'

export interface PublicJobFilters {
  level?: SeniorityLevel
  /** Slug de la habilidad: la URL queda legible y compartible. */
  skill?: string
}

export const LEVELS: readonly SeniorityLevel[] = ['junior', 'semi_senior', 'senior']

function isLevel(value: string | null): value is SeniorityLevel {
  return value !== null && (LEVELS as readonly string[]).includes(value)
}

/** Lee `level` y `skill` (slug) de la URL; descarta valores vacíos o desconocidos. */
export function filtersFromSearch(search: string): PublicJobFilters {
  const params = new URLSearchParams(search)
  const level = params.get('level')
  const skill = params.get('skill')?.trim()

  return {
    ...(isLevel(level) ? { level } : {}),
    ...(skill ? { skill } : {}),
  }
}

/** Escribe solo los filtros activos, en un orden estable. */
export function searchFromFilters({ level, skill }: PublicJobFilters): string {
  const params = new URLSearchParams()
  if (level) params.set('level', level)
  if (skill) params.set('skill', skill)
  const query = params.toString()
  return query ? `?${query}` : ''
}
