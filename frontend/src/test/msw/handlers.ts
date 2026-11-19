import { http } from 'msw'
import { API_URL } from '../../lib/api'
import type { components } from '../../lib/api/types.gen'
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
  MOCK_SKILLS,
  MOCK_TOKEN,
  MOCK_UNAVAILABLE_EMAIL,
  revokeMockToken,
  transitionMockJobPosting,
  updateMockJobPosting,
} from './state'

type LoginRequest = components['schemas']['LoginRequest']
type SessionResponse = components['schemas']['SessionResponse']
type ErrorResponse = components['schemas']['ErrorResponse']
type Recruiter = components['schemas']['Recruiter']
type JobPostingCreateRequest = components['schemas']['JobPostingCreateRequest']
type JobPostingUpdateRequest = components['schemas']['JobPostingUpdateRequest']
type JobPostingDetail = components['schemas']['JobPostingDetail']
type JobRequirement = components['schemas']['JobRequirement']
type SkillRef = components['schemas']['SkillRef']

const UPDATE_FIELDS = [
  'title',
  'description',
  'level',
  'modality',
  'location',
  'requirements',
] as const

const PUBLISHED_EDITABLE_FIELDS = ['title', 'description'] as const

function presentFields(body: JobPostingUpdateRequest): string[] {
  return UPDATE_FIELDS.filter((field) => body[field] !== undefined)
}

function hasBlockedFields(
  status: JobPostingDetail['status'],
  fields: string[],
): boolean {
  if (status === 'closed') {
    return fields.length > 0
  }

  if (status === 'published') {
    return fields.some(
      (field) =>
        !(PUBLISHED_EDITABLE_FIELDS as readonly string[]).includes(field),
    )
  }

  return false
}

const recruiter: Recruiter = {
  id: 1,
  email: MOCK_CREDENTIALS.email,
  displayName: 'Ana Reclutadora',
}

function jsonResponse(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function sessionResponse(): SessionResponse {
  return {
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString(),
    recruiter,
  }
}

function errorResponse(
  code: ErrorResponse['code'],
  status: number,
  fieldErrors?: ErrorResponse['fieldErrors'],
): Response {
  return jsonResponse(fieldErrors ? { code, fieldErrors } : { code }, status)
}

function bearerToken(request: Request): string | null {
  const header = request.headers.get('Authorization')
  if (!header?.startsWith('Bearer ')) {
    return null
  }
  return header.slice('Bearer '.length)
}

export const handlers = [
  http.post(`${API_URL}/auth/login`, async ({ request }) => {
    const body = (await request.json()) as LoginRequest

    if (body.email === MOCK_RATE_LIMITED_EMAIL) {
      return errorResponse('too_many_attempts', 429)
    }

    if (body.email === MOCK_INVALID_FIELD_EMAIL) {
      return errorResponse('validation_error', 422, {
        email: ['invalid_email'],
      })
    }

    if (body.email === MOCK_UNAVAILABLE_EMAIL) {
      return errorResponse('service_unavailable', 503)
    }

    if (
      body.email === MOCK_CREDENTIALS.email &&
      body.password === MOCK_CREDENTIALS.password
    ) {
      return jsonResponse(sessionResponse(), 200)
    }

    return errorResponse('invalid_credentials', 401)
  }),

  http.get(`${API_URL}/auth/session`, ({ request }) => {
    if (!isMockTokenValid(bearerToken(request))) {
      return errorResponse('authentication_required', 401)
    }

    return jsonResponse(sessionResponse(), 200)
  }),

  http.post(`${API_URL}/auth/logout`, ({ request }) => {
    const token = bearerToken(request)

    if (!isMockTokenValid(token)) {
      return errorResponse('authentication_required', 401)
    }

    revokeMockToken(token as string)
    return new Response(null, { status: 204 })
  }),

  http.get(`${API_URL}/skills`, () => jsonResponse(MOCK_SKILLS, 200)),

  http.get(`${API_URL}/public/job-postings`, ({ request }) => {
    const params = new URL(request.url).searchParams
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
      return errorResponse('validation_error', 422)
    }

    return jsonResponse(
      getMockPublicJobPostings({
        page,
        pageSize,
        level: params.get('level'),
        skillId: params.get('skill_id'),
      }),
      200,
    )
  }),

  http.get(`${API_URL}/public/job-postings/:id`, ({ params }) => {
    const detail = getMockJobPostingDetail(String(params.id))

    // Un borrador se trata igual que una vacante inexistente (CA-06-03).
    if (!detail || detail.status === 'draft') {
      return errorResponse('job_posting_not_found', 404)
    }

    return jsonResponse(detail, 200)
  }),

  http.get(`${API_URL}/recruiter/job-postings`, ({ request }) => {
    if (!isMockTokenValid(bearerToken(request))) {
      return errorResponse('authentication_required', 401)
    }

    return jsonResponse(getMockPanelJobPostings(), 200)
  }),

  http.post(`${API_URL}/recruiter/job-postings`, async ({ request }) => {
    if (!isMockTokenValid(bearerToken(request))) {
      return errorResponse('authentication_required', 401)
    }

    const body = (await request.json()) as JobPostingCreateRequest
    const now = new Date().toISOString()
    const requirements: JobRequirement[] = body.requirements.flatMap(
      (requirement) => {
        const skill = MOCK_SKILLS.find((item) => item.id === requirement.skillId)

        if (!skill) {
          return []
        }

        return [{ skill, kind: requirement.kind }]
      },
    )
    const detail: JobPostingDetail = {
      id: crypto.randomUUID(),
      title: body.title,
      description: body.description,
      level: body.level,
      modality: body.modality,
      location: body.location ?? null,
      status: 'draft',
      requirements,
      createdAt: now,
      updatedAt: now,
      publishedAt: null,
      closedAt: null,
    }

    const requiredSkills: SkillRef[] = requirements
      .filter((requirement) => requirement.kind === 'required')
      .map((requirement) => requirement.skill)

    addMockPanelJobPosting({
      id: detail.id,
      title: detail.title,
      level: detail.level,
      modality: detail.modality,
      status: 'draft',
      requiredSkills,
      publishedAt: null,
    })
    addMockJobPostingDetail(detail)

    return jsonResponse(detail, 201)
  }),

  http.get(`${API_URL}/recruiter/job-postings/:id`, ({ request, params }) => {
    if (!isMockTokenValid(bearerToken(request))) {
      return errorResponse('authentication_required', 401)
    }

    const detail = getMockJobPostingDetail(String(params.id))

    if (!detail) {
      return errorResponse('job_posting_not_found', 404)
    }

    return jsonResponse(detail, 200)
  }),

  http.patch(
    `${API_URL}/recruiter/job-postings/:id`,
    async ({ request, params }) => {
      if (!isMockTokenValid(bearerToken(request))) {
        return errorResponse('authentication_required', 401)
      }

      const current = getMockJobPostingDetail(String(params.id))

      if (!current) {
        return errorResponse('job_posting_not_found', 404)
      }

      const body = (await request.json()) as JobPostingUpdateRequest
      const fields = presentFields(body)

      if (fields.length === 0) {
        return errorResponse('validation_error', 422)
      }

      if (hasBlockedFields(current.status, fields)) {
        return errorResponse('job_posting_not_editable', 409)
      }

      const updated = updateMockJobPosting(current.id, body)

      return jsonResponse(updated, 200)
    },
  ),

  http.delete(`${API_URL}/recruiter/job-postings/:id`, ({ request, params }) => {
    if (!isMockTokenValid(bearerToken(request))) {
      return errorResponse('authentication_required', 401)
    }

    const result = deleteMockJobPosting(String(params.id))

    if (result === 'not_found') {
      return errorResponse('job_posting_not_found', 404)
    }

    if (result === 'conflict') {
      return errorResponse('job_posting_transition_conflict', 409)
    }

    return new Response(null, { status: 204 })
  }),

  ...(
    [
      ['publish', 'published'],
      ['close', 'closed'],
    ] as const
  ).map(([action, target]) =>
    http.post(`${API_URL}/recruiter/job-postings/:id/${action}`, ({ request, params }) => {
      if (!isMockTokenValid(bearerToken(request))) {
        return errorResponse('authentication_required', 401)
      }

      const result = transitionMockJobPosting(String(params.id), target)

      if (result === 'not_found') {
        return errorResponse('job_posting_not_found', 404)
      }

      if (result === 'conflict') {
        return errorResponse('job_posting_transition_conflict', 409)
      }

      return jsonResponse(result, 200)
    }),
  ),
]
