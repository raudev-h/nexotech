import { isStage, type Stage } from './stageTransitions'

export interface ApplicationFilters {
  stage?: Stage
}

/** Lee `stage` de la URL del listado; descarta valores desconocidos (CA-B-09-02). */
export function applicationFiltersFromSearch(search: string): ApplicationFilters {
  const stage = new URLSearchParams(search).get('stage')
  return isStage(stage) ? { stage } : {}
}

export function searchFromApplicationFilters({ stage }: ApplicationFilters): string {
  return stage ? `?stage=${stage}` : ''
}
