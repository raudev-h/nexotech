import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'
import {
  fromWireDetail,
  fromWirePage,
  type JobPostingDetail,
  type JobPostingPage,
  type JobPostingSummary,
  type SeniorityLevel,
} from '../../lib/api/wire'

type Schemas = components['schemas']

export type PublicJobPostingPage = JobPostingPage
export type PublicJobPostingSummary = JobPostingSummary
export type PublicJobPostingDetail = JobPostingDetail
export type { SeniorityLevel }

export const DEFAULT_PAGE_SIZE = 20
export const MAX_PAGE_SIZE = 50
const MAX_PAGE = 100_000

export interface PublicJobPostingsQuery {
  page?: number
  pageSize?: number
  level?: SeniorityLevel
  /** Slug de la habilidad; el contrato la busca en obligatorias y deseables. */
  skill?: string
}

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(Math.trunc(value), min), max)
}

/**
 * Landing pública (CA-05-02, CA-05-03): sin sesión, paginada con `page` y
 * `page_size` (20 por defecto, 50 como máximo). El orden lo decide el servidor.
 */
export async function getPublicJobPostingsRequest({
  page = 1,
  pageSize = DEFAULT_PAGE_SIZE,
  level,
  skill,
}: PublicJobPostingsQuery = {}): Promise<PublicJobPostingPage> {
  const params = new URLSearchParams({
    page: String(clamp(page, 1, MAX_PAGE)),
    page_size: String(clamp(pageSize, 1, MAX_PAGE_SIZE)),
  })
  if (level) params.set('seniority_level', level)
  if (skill) params.set('skill', skill)

  return fromWirePage(
    await request<Schemas['Page_JobOpeningSummary_']>(`/v1/job-openings?${params.toString()}`),
  )
}

/**
 * Detalle público (CA-06-03): `published` y `closed` responden `200`; un borrador
 * o un id inexistente, `404 job_opening_not_found`.
 */
export async function getPublicJobPostingRequest(
  jobPostingId: string,
): Promise<PublicJobPostingDetail> {
  return fromWireDetail(
    await request<Schemas['JobOpeningDetail']>(
      `/v1/job-openings/${encodeURIComponent(jobPostingId)}`,
    ),
  )
}
