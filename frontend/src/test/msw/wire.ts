import type { components } from '../../lib/api/types.gen'
import type {
  JobPostingCreateRequest,
  JobPostingDetail,
  JobPostingPage,
  JobPostingSummary,
  JobPostingUpdateRequest,
  SessionResponse,
} from '../../lib/api/wire'

type Schemas = components['schemas']

/**
 * Sentido inverso de `lib/api/wire.ts`, solo para el mock: el estado simulado se
 * guarda con nombres de dominio y MSW responde con el formato real de la API.
 */

const EPOCH = '2026-01-01T00:00:00.000Z'

export function toWireSummary(summary: JobPostingSummary): Schemas['JobOpeningSummary'] {
  return {
    id: summary.id,
    title: summary.title,
    seniority_level: summary.level,
    work_mode: summary.modality,
    location: summary.location ?? null,
    status: summary.status,
    published_at: summary.publishedAt,
    updated_at: summary.updatedAt ?? summary.publishedAt ?? EPOCH,
    required_skills: summary.requiredSkills,
  }
}

export function toWireDetail(detail: JobPostingDetail): Schemas['JobOpeningDetail'] {
  const skillsOf = (kind: 'required' | 'preferred') =>
    detail.requirements.filter((item) => item.kind === kind).map((item) => item.skill)

  return {
    id: detail.id,
    title: detail.title,
    description: detail.description,
    seniority_level: detail.level,
    work_mode: detail.modality,
    location: detail.location,
    status: detail.status,
    required_skills: skillsOf('required'),
    preferred_skills: skillsOf('preferred'),
    created_at: detail.createdAt,
    updated_at: detail.updatedAt,
    published_at: detail.publishedAt,
    closed_at: detail.closedAt,
  }
}

export function toWirePage(
  page: Pick<JobPostingPage, 'items' | 'page' | 'pageSize' | 'total'>,
): Schemas['Page_JobOpeningSummary_'] {
  return {
    items: page.items.map(toWireSummary),
    page: page.page,
    page_size: page.pageSize,
    total: page.total,
  }
}

/** Página única con todas las vacantes indicadas. */
export function wirePageOf(items: JobPostingSummary[]): Schemas['Page_JobOpeningSummary_'] {
  return toWirePage({ items, page: 1, pageSize: Math.max(items.length, 1), total: items.length })
}

export function toWireSession(session: SessionResponse): Schemas['SessionOut'] {
  return {
    token: session.token,
    expires_at: session.expiresAt,
    recruiter: {
      id: session.recruiter.id,
      email: session.recruiter.email,
      full_name: session.recruiter.displayName ?? '',
    },
  }
}

export function fromWireCreate(body: Schemas['JobOpeningCreate']): JobPostingCreateRequest {
  return {
    title: body.title,
    description: body.description,
    level: body.seniority_level,
    modality: body.work_mode,
    location: body.location ?? null,
    requirements: body.requirements.map((item) => ({
      skillId: item.skill_id,
      kind: item.requirement_type,
    })),
  }
}

export function fromWireUpdate(body: Schemas['JobOpeningUpdate']): JobPostingUpdateRequest {
  const update: JobPostingUpdateRequest = {}
  if (body.title !== undefined) update.title = body.title
  if (body.description !== undefined) update.description = body.description
  if (body.seniority_level !== undefined) update.level = body.seniority_level
  if (body.work_mode !== undefined) update.modality = body.work_mode
  if (body.location !== undefined) update.location = body.location
  if (body.requirements !== undefined) {
    update.requirements = body.requirements.map((item) => ({
      skillId: item.skill_id,
      kind: item.requirement_type,
    }))
  }
  return update
}
