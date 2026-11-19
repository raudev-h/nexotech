import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'

export type PublicJobPostingPage = components['schemas']['PublicJobPostingPage']
export type PublicJobPostingSummary = PublicJobPostingPage['items'][number]
export type SeniorityLevel = components['schemas']['SeniorityLevel']

export const DEFAULT_PAGE_SIZE = 20
export const MAX_PAGE_SIZE = 50
const MAX_PAGE = 100_000

export interface PublicJobPostingsQuery {
  page?: number
  pageSize?: number
  level?: SeniorityLevel
  skillId?: string
}

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(Math.trunc(value), min), max)
}

/**
 * Landing pública (CA-05-02, CA-05-03): sin sesión, paginada con `page` y
 * `page_size` (20 por defecto, 50 como máximo). El orden lo decide el servidor.
 */
export function getPublicJobPostingsRequest({
  page = 1,
  pageSize = DEFAULT_PAGE_SIZE,
  level,
  skillId,
}: PublicJobPostingsQuery = {}): Promise<PublicJobPostingPage> {
  const params = new URLSearchParams({
    page: String(clamp(page, 1, MAX_PAGE)),
    page_size: String(clamp(pageSize, 1, MAX_PAGE_SIZE)),
  })
  if (level) params.set('level', level)
  if (skillId) params.set('skill_id', skillId)

  return request<PublicJobPostingPage>(`/public/job-postings?${params.toString()}`)
}

export type PublicJobPostingDetail = components['schemas']['JobPostingDetail']

/**
 * Detalle público (CA-06-03): `published` y `closed` responden `200`; un borrador
 * o un id inexistente, `404 job_posting_not_found`.
 */
export function getPublicJobPostingRequest(
  jobPostingId: string,
): Promise<PublicJobPostingDetail> {
  return request<PublicJobPostingDetail>(
    `/public/job-postings/${encodeURIComponent(jobPostingId)}`,
  )
}
