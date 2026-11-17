import { http } from 'msw'
import { API_URL } from '../../lib/api'
import type { components } from '../../lib/api/types.gen'
import {
  isMockTokenValid,
  MOCK_CREDENTIALS,
  MOCK_INVALID_FIELD_EMAIL,
  MOCK_RATE_LIMITED_EMAIL,
  MOCK_SKILLS,
  MOCK_TOKEN,
  MOCK_UNAVAILABLE_EMAIL,
  revokeMockToken,
} from './state'

type LoginRequest = components['schemas']['LoginRequest']
type SessionResponse = components['schemas']['SessionResponse']
type ErrorResponse = components['schemas']['ErrorResponse']
type Recruiter = components['schemas']['Recruiter']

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
]
