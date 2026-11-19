import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'
import {
  fromWireDetail,
  fromWirePage,
  toWireCreate,
  toWireUpdate,
  type JobPostingCreateRequest,
  type JobPostingDetail,
  type JobPostingStatus,
  type JobPostingSummary,
  type JobPostingUpdateRequest,
} from '../../lib/api/wire'

type Schemas = components['schemas']

export type {
  JobPostingCreateRequest,
  JobPostingDetail,
  JobPostingStatus,
  JobPostingSummary,
  JobPostingUpdateRequest,
}

const BASE = '/v1/recruiter/job-openings'
/** Máximo que admite el contrato por página. */
const PANEL_PAGE_SIZE = 50
/** Tope defensivo: 100 páginas de 50 son 5000 vacantes. */
const MAX_PANEL_PAGES = 100

function itemPath(jobPostingId: string) {
  return `${BASE}/${encodeURIComponent(jobPostingId)}`
}

/**
 * Todas las vacantes del panel, en los tres estados y sin filtrar por
 * propietario. El contrato pagina (máx. 50): se piden páginas hasta completar
 * `total`, conservando el orden del servidor.
 */
export async function getPanelJobPostingsRequest(token: string): Promise<JobPostingSummary[]> {
  const postings: JobPostingSummary[] = []

  for (let page = 1; page <= MAX_PANEL_PAGES; page += 1) {
    const params = new URLSearchParams({ page: String(page), page_size: String(PANEL_PAGE_SIZE) })
    const result = fromWirePage(
      await request<Schemas['Page_JobOpeningSummary_']>(`${BASE}?${params.toString()}`, { token }),
    )
    postings.push(...result.items)

    if (result.items.length === 0 || postings.length >= result.total) break
  }

  return postings
}

export async function getJobPostingRequest(
  token: string,
  jobPostingId: string,
): Promise<JobPostingDetail> {
  return fromWireDetail(
    await request<Schemas['JobOpeningDetail']>(itemPath(jobPostingId), { token }),
  )
}

export async function createJobPostingRequest(
  token: string,
  body: JobPostingCreateRequest,
): Promise<JobPostingDetail> {
  return fromWireDetail(
    await request<Schemas['JobOpeningDetail']>(BASE, {
      method: 'POST',
      token,
      body: toWireCreate(body),
    }),
  )
}

export async function updateJobPostingRequest(
  token: string,
  jobPostingId: string,
  body: JobPostingUpdateRequest,
): Promise<JobPostingDetail> {
  return fromWireDetail(
    await request<Schemas['JobOpeningDetail']>(itemPath(jobPostingId), {
      method: 'PATCH',
      token,
      body: toWireUpdate(body),
    }),
  )
}

async function transition(
  token: string,
  jobPostingId: string,
  action: 'publish' | 'close',
): Promise<JobPostingDetail> {
  return fromWireDetail(
    await request<Schemas['JobOpeningDetail']>(`${itemPath(jobPostingId)}/${action}`, {
      method: 'POST',
      token,
    }),
  )
}

/** Transición `draft` → `published` (RF-B-04). */
export function publishJobPostingRequest(token: string, jobPostingId: string) {
  return transition(token, jobPostingId, 'publish')
}

/** Transición `published` → `closed` (RF-B-04). */
export function closeJobPostingRequest(token: string, jobPostingId: string) {
  return transition(token, jobPostingId, 'close')
}

/**
 * Elimina un borrador; la API responde `204` sin cuerpo (CA-04-04) y
 * `409 job_opening_not_deletable` si ya no es borrador.
 */
export function deleteJobPostingRequest(token: string, jobPostingId: string): Promise<void> {
  return request<void>(itemPath(jobPostingId), { method: 'DELETE', token })
}
