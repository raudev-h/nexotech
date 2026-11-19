import { http } from 'msw'
import { API_URL } from '../../lib/api'
import type { components } from '../../lib/api/types.gen'
import type { JobPostingDetail, JobRequirement, SkillRef } from '../../lib/api/wire'
import {
  addMockJobPostingDetail,
  addMockPanelJobPosting,
  deleteMockJobPosting,
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  getMockPublicJobPostings,
  isMockTokenValid,
  MOCK_CREDENTIALS,
  MOCK_INVALID_FIELD_EMAIL,
  MOCK_RATE_LIMITED_EMAIL,
  MOCK_RECRUITER_ID,
  MOCK_SKILLS,
  MOCK_TOKEN,
  MOCK_UNAVAILABLE_EMAIL,
  revokeMockToken,
  transitionMockJobPosting,
  updateMockJobPosting,
} from './state'
import {
  fromWireCreate,
  fromWireUpdate,
  toWireDetail,
  toWirePage,
  wirePageOf,
} from './wire'

/**
 * Simulación del contrato real (`openapi/openapi.json`): prefijo `/v1`,
 * `snake_case`, errores `{ code, message, fields? }`. El estado interno usa
 * nombres de dominio y se serializa con `./wire`.
 */

type Schemas = components['schemas']
type ErrorResponse = Schemas['ErrorResponse']

const V1 = `${API_URL}/v1`
const OPENINGS = `${V1}/recruiter/job-openings`

/** Campos de `JobOpeningUpdate` que llegan en el cuerpo, con su nombre real. */
const UPDATE_FIELDS = [
  'title',
  'description',
  'seniority_level',
  'work_mode',
  'location',
  'requirements',
] as const

const PUBLISHED_EDITABLE_FIELDS = ['title', 'description'] as const

function presentFields(body: Schemas['JobOpeningUpdate']): string[] {
  return UPDATE_FIELDS.filter((field) => body[field] !== undefined)
}

/** Campos rechazados según el estado (C-07). */
function blockedFields(status: JobPostingDetail['status'], fields: string[]): string[] {
  if (status === 'closed') return fields
  if (status === 'published') {
    return fields.filter(
      (field) => !(PUBLISHED_EDITABLE_FIELDS as readonly string[]).includes(field),
    )
  }
  return []
}

const recruiter: Schemas['RecruiterOut'] = {
  id: MOCK_RECRUITER_ID,
  email: MOCK_CREDENTIALS.email,
  full_name: 'Ana Reclutadora',
}

function jsonResponse(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function sessionInfo(): Schemas['SessionInfo'] {
  return {
    expires_at: new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString(),
    recruiter,
  }
}

/** El `message` es solo para depurar: la interfaz nunca lo muestra. */
function errorResponse(
  code: string,
  status: number,
  fields?: ErrorResponse['fields'],
): Response {
  const body: ErrorResponse = { code, message: `mock: ${code}`, ...(fields ? { fields } : {}) }
  return jsonResponse(body, status)
}

function bearerToken(request: Request): string | null {
  const header = request.headers.get('Authorization')
  if (!header?.startsWith('Bearer ')) {
    return null
  }
  return header.slice('Bearer '.length)
}

function unauthorized(request: Request): Response | null {
  return isMockTokenValid(bearerToken(request))
    ? null
    : errorResponse('authentication_required', 401)
}

function toRequirements(body: Schemas['JobOpeningCreate']): JobRequirement[] {
  return fromWireCreate(body).requirements.flatMap((requirement) => {
    const skill = MOCK_SKILLS.find((item) => item.id === requirement.skillId)
    if (!skill) return []
    const ref: SkillRef = { id: skill.id, slug: skill.slug, name: skill.name }
    return [{ skill: ref, kind: requirement.kind }]
  })
}

function readPagination(params: URLSearchParams): { page: number; pageSize: number } | null {
  const page = Number(params.get('page') ?? '1')
  const pageSize = Number(params.get('page_size') ?? '20')

  if (
    !Number.isInteger(page) ||
    !Number.isInteger(pageSize) ||
    page < 1 ||
    page > 100000 ||
    pageSize < 1 ||
    pageSize > 50
  ) {
    return null
  }

  return { page, pageSize }
}

export const handlers = [
  http.post(`${V1}/auth/login`, async ({ request }) => {
    const body = (await request.json()) as Schemas['LoginRequest']

    if (body.email === MOCK_RATE_LIMITED_EMAIL) {
      return errorResponse('too_many_attempts', 429)
    }

    if (body.email === MOCK_INVALID_FIELD_EMAIL) {
      return errorResponse('validation_error', 422, { email: ['value_error'] })
    }

    if (body.email === MOCK_UNAVAILABLE_EMAIL) {
      return errorResponse('service_unavailable', 503)
    }

    if (
      body.email === MOCK_CREDENTIALS.email &&
      body.password === MOCK_CREDENTIALS.password
    ) {
      const session: Schemas['SessionOut'] = { token: MOCK_TOKEN, ...sessionInfo() }
      return jsonResponse(session, 200)
    }

    return errorResponse('invalid_credentials', 401)
  }),

  // Igual que el backend: la sesión se describe, pero el token no se repite.
  http.get(`${V1}/auth/session`, ({ request }) => {
    return unauthorized(request) ?? jsonResponse(sessionInfo(), 200)
  }),

  http.post(`${V1}/auth/logout`, ({ request }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    revokeMockToken(bearerToken(request) as string)
    return new Response(null, { status: 204 })
  }),

  http.get(`${V1}/skills`, () => jsonResponse(MOCK_SKILLS, 200)),

  http.get(`${V1}/job-openings`, ({ request }) => {
    const params = new URL(request.url).searchParams
    const pagination = readPagination(params)

    if (!pagination) {
      return errorResponse('validation_error', 422)
    }

    return jsonResponse(
      toWirePage(
        getMockPublicJobPostings({
          ...pagination,
          level: params.get('seniority_level'),
          skill: params.get('skill'),
        }),
      ),
      200,
    )
  }),

  http.get(`${V1}/job-openings/:id`, ({ params }) => {
    const detail = getMockJobPostingDetail(String(params.id))

    // Un borrador se trata igual que una vacante inexistente (CA-06-03).
    if (!detail || detail.status === 'draft') {
      return errorResponse('job_opening_not_found', 404)
    }

    return jsonResponse(toWireDetail(detail), 200)
  }),

  http.get(OPENINGS, ({ request }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const params = new URL(request.url).searchParams
    const pagination = readPagination(params)
    if (!pagination) {
      return errorResponse('validation_error', 422)
    }

    const all = getMockPanelJobPostings()
    const start = (pagination.page - 1) * pagination.pageSize
    return jsonResponse(
      {
        ...wirePageOf(all.slice(start, start + pagination.pageSize)),
        page: pagination.page,
        page_size: pagination.pageSize,
        total: all.length,
      },
      200,
    )
  }),

  http.post(OPENINGS, async ({ request }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = (await request.json()) as Schemas['JobOpeningCreate']
    const now = new Date().toISOString()
    const requirements = toRequirements(body)
    const detail: JobPostingDetail = {
      id: crypto.randomUUID(),
      title: body.title,
      description: body.description,
      level: body.seniority_level,
      modality: body.work_mode,
      location: body.location ?? null,
      status: 'draft',
      requirements,
      createdAt: now,
      updatedAt: now,
      publishedAt: null,
      closedAt: null,
    }

    addMockPanelJobPosting({
      id: detail.id,
      title: detail.title,
      level: detail.level,
      modality: detail.modality,
      location: detail.location,
      status: 'draft',
      updatedAt: now,
      requiredSkills: requirements
        .filter((requirement) => requirement.kind === 'required')
        .map((requirement) => requirement.skill),
      publishedAt: null,
    })
    addMockJobPostingDetail(detail)

    return jsonResponse(toWireDetail(detail), 201)
  }),

  http.get(`${OPENINGS}/:id`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const detail = getMockJobPostingDetail(String(params.id))

    if (!detail) {
      return errorResponse('job_opening_not_found', 404)
    }

    return jsonResponse(toWireDetail(detail), 200)
  }),

  http.patch(`${OPENINGS}/:id`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const current = getMockJobPostingDetail(String(params.id))

    if (!current) {
      return errorResponse('job_opening_not_found', 404)
    }

    const body = (await request.json()) as Schemas['JobOpeningUpdate']
    const fields = presentFields(body)

    if (fields.length === 0) {
      return errorResponse('validation_error', 422)
    }

    const blocked = blockedFields(current.status, fields)
    if (blocked.length > 0) {
      return errorResponse(
        'job_opening_not_editable',
        409,
        Object.fromEntries(blocked.map((field) => [field, ['not_editable']])),
      )
    }

    const updated = updateMockJobPosting(current.id, fromWireUpdate(body))

    return jsonResponse(updated && toWireDetail(updated), 200)
  }),

  http.delete(`${OPENINGS}/:id`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const result = deleteMockJobPosting(String(params.id))

    if (result === 'not_found') {
      return errorResponse('job_opening_not_found', 404)
    }

    if (result === 'conflict') {
      return errorResponse('job_opening_not_deletable', 409)
    }

    return new Response(null, { status: 204 })
  }),

  ...(
    [
      ['publish', 'published'],
      ['close', 'closed'],
    ] as const
  ).map(([action, target]) =>
    http.post(`${OPENINGS}/:id/${action}`, ({ request, params }) => {
      const denied = unauthorized(request)
      if (denied) return denied

      const result = transitionMockJobPosting(String(params.id), target)

      if (result === 'not_found') {
        return errorResponse('job_opening_not_found', 404)
      }

      if (result === 'conflict') {
        return errorResponse('invalid_status_transition', 409)
      }

      return jsonResponse(toWireDetail(result), 200)
    }),
  ),
]
