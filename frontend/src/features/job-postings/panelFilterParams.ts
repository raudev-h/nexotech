import type { JobPostingStatus } from './panelApi'

export interface PanelFilters {
  status?: JobPostingStatus
}

export const PANEL_STATUSES: readonly JobPostingStatus[] = ['draft', 'published', 'closed']

function isStatus(value: string | null): value is JobPostingStatus {
  return value !== null && (PANEL_STATUSES as readonly string[]).includes(value)
}

/** Lee `status` de la URL del panel; descarta valores desconocidos (T-FE-17.08). */
export function panelFiltersFromSearch(search: string): PanelFilters {
  const status = new URLSearchParams(search).get('status')
  return isStatus(status) ? { status } : {}
}

export function searchFromPanelFilters({ status }: PanelFilters): string {
  return status ? `?status=${status}` : ''
}
