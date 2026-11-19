import type { SeniorityLevel } from './publicApi'

export interface PublicJobFilters {
  level?: SeniorityLevel
  skillId?: string
}

export const LEVELS: readonly SeniorityLevel[] = ['junior', 'semi_senior', 'senior']

function isLevel(value: string | null): value is SeniorityLevel {
  return value !== null && (LEVELS as readonly string[]).includes(value)
}

/** Lee `level` y `skill_id` de la URL; descarta valores vacíos o desconocidos. */
export function filtersFromSearch(search: string): PublicJobFilters {
  const params = new URLSearchParams(search)
  const level = params.get('level')
  const skillId = params.get('skill_id')?.trim()

  return {
    ...(isLevel(level) ? { level } : {}),
    ...(skillId ? { skillId } : {}),
  }
}

/** Escribe solo los filtros activos, en un orden estable. */
export function searchFromFilters({ level, skillId }: PublicJobFilters): string {
  const params = new URLSearchParams()
  if (level) params.set('level', level)
  if (skillId) params.set('skill_id', skillId)
  const query = params.toString()
  return query ? `?${query}` : ''
}
