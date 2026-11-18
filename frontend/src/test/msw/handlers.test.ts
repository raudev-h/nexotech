import { describe, expect, it } from 'vitest'
import type { components } from '../../lib/api/types.gen'
import { API_URL } from '../../lib/api'
import {
  getMockJobPostingDetail,
  MOCK_CREDENTIALS,
  MOCK_INVALID_FIELD_EMAIL,
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_RATE_LIMITED_EMAIL,
  MOCK_TOKEN,
  MOCK_UNAVAILABLE_EMAIL,
} from './state'

type ErrorResponse = components['schemas']['ErrorResponse']
type JobPostingSummary = components['schemas']['JobPostingSummary']
type SessionResponse = components['schemas']['SessionResponse']
type Skill = components['schemas']['Skill']

function login(body: { email: string; password: string }) {
  return fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

function getSession(token?: string) {
  return fetch(`${API_URL}/auth/session`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
}

describe('handlers MSW de autenticación', () => {
  it('devuelve 200 con SessionResponse en un login correcto', async () => {
    const response = await login(MOCK_CREDENTIALS)

    expect(response.status).toBe(200)
    const body = (await response.json()) as SessionResponse
    expect(body.token).toBe(MOCK_TOKEN)
    expect(body.expiresAt).toMatch(/^\d{4}-\d{2}-\d{2}T/)
    expect(body.recruiter.email).toBe(MOCK_CREDENTIALS.email)
    expect(JSON.stringify(body)).not.toContain(MOCK_CREDENTIALS.password)
  })

  it('devuelve 401 invalid_credentials', async () => {
    const response = await login({
      email: MOCK_CREDENTIALS.email,
      password: 'incorrecta',
    })

    expect(response.status).toBe(401)
    expect(((await response.json()) as ErrorResponse).code).toBe(
      'invalid_credentials',
    )
  })

  it('devuelve 429 too_many_attempts', async () => {
    const response = await login({
      email: MOCK_RATE_LIMITED_EMAIL,
      password: MOCK_CREDENTIALS.password,
    })

    expect(response.status).toBe(429)
    expect(((await response.json()) as ErrorResponse).code).toBe(
      'too_many_attempts',
    )
  })

  it('devuelve 422 validation_error con fieldErrors', async () => {
    const response = await login({
      email: MOCK_INVALID_FIELD_EMAIL,
      password: MOCK_CREDENTIALS.password,
    })

    expect(response.status).toBe(422)
    const body = (await response.json()) as ErrorResponse
    expect(body.code).toBe('validation_error')
    expect(body.fieldErrors).toEqual({ email: ['invalid_email'] })
  })

  it('devuelve 503 service_unavailable', async () => {
    const response = await login({
      email: MOCK_UNAVAILABLE_EMAIL,
      password: MOCK_CREDENTIALS.password,
    })

    expect(response.status).toBe(503)
    expect(((await response.json()) as ErrorResponse).code).toBe(
      'service_unavailable',
    )
  })

  it('devuelve la sesión con un token válido y 401 sin token', async () => {
    const withToken = await getSession(MOCK_TOKEN)
    expect(withToken.status).toBe(200)

    const withoutToken = await getSession()
    expect(withoutToken.status).toBe(401)
    expect(((await withoutToken.json()) as ErrorResponse).code).toBe(
      'authentication_required',
    )
  })

  it('cierra la sesión: 204 en logout y 401 después', async () => {
    const logout = await fetch(`${API_URL}/auth/logout`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(logout.status).toBe(204)
    expect((await getSession(MOCK_TOKEN)).status).toBe(401)
  })

  it('devuelve el listado del panel en los tres estados solo con sesión', async () => {
    const withToken = await fetch(`${API_URL}/recruiter/job-postings`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(withToken.status).toBe(200)
    const body = (await withToken.json()) as JobPostingSummary[]
    expect(body).toEqual(MOCK_PANEL_JOB_POSTINGS)
    expect(new Set(body.map((posting) => posting.status))).toEqual(
      new Set(['draft', 'published', 'closed']),
    )

    const withoutToken = await fetch(`${API_URL}/recruiter/job-postings`)
    expect(withoutToken.status).toBe(401)
    expect(((await withoutToken.json()) as ErrorResponse).code).toBe(
      'authentication_required',
    )
  })

  it('devuelve el catálogo de habilidades sin alias ni recursos de aprendizaje', async () => {
    const response = await fetch(`${API_URL}/skills`)

    expect(response.status).toBe(200)
    const body = (await response.json()) as Skill[]
    expect(body[0]).toEqual({
      id: expect.any(String),
      slug: expect.any(String),
      name: expect.any(String),
      category: expect.any(String),
    })
    expect(JSON.stringify(body)).not.toContain('detection_aliases')
    expect(JSON.stringify(body)).not.toContain('learning_resources')
  })

  it('devuelve el detalle de una vacante y 404 si no existe (T-FE-07.01)', async () => {
    const id = '10000000-0000-4000-8000-000000000001'
    const withToken = await fetch(`${API_URL}/recruiter/job-postings/${id}`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(withToken.status).toBe(200)
    expect(await withToken.json()).toEqual(getMockJobPostingDetail(id))

    const missing = await fetch(
      `${API_URL}/recruiter/job-postings/00000000-0000-4000-8000-000000000000`,
      { headers: { Authorization: `Bearer ${MOCK_TOKEN}` } },
    )
    expect(missing.status).toBe(404)
    expect(((await missing.json()) as ErrorResponse).code).toBe(
      'job_posting_not_found',
    )
  })

  it('bloquea el PATCH de campos no editables y aplica los permitidos (T-FE-07.03/04)', async () => {
    const publishedId = '10000000-0000-4000-8000-000000000002'
    const blocked = await fetch(`${API_URL}/recruiter/job-postings/${publishedId}`, {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${MOCK_TOKEN}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ level: 'senior' }),
    })

    expect(blocked.status).toBe(409)
    expect(((await blocked.json()) as ErrorResponse).code).toBe(
      'job_posting_not_editable',
    )

    const allowed = await fetch(`${API_URL}/recruiter/job-postings/${publishedId}`, {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${MOCK_TOKEN}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ title: 'Data analyst II' }),
    })

    expect(allowed.status).toBe(200)
    expect((await allowed.json()) as { title: string }).toMatchObject({
      title: 'Data analyst II',
    })
  })
})
