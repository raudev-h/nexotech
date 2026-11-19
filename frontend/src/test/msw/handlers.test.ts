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
import { toWireDetail } from './wire'

type ErrorResponse = components['schemas']['ErrorResponse']
type Page = components['schemas']['Page_JobOpeningSummary_']
type SessionOut = components['schemas']['SessionOut']
type SessionInfo = components['schemas']['SessionInfo']
type Skill = components['schemas']['SkillOut']

function login(body: { email: string; password: string }) {
  return fetch(`${API_URL}/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

function getSession(token?: string) {
  return fetch(`${API_URL}/v1/auth/session`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
}

describe('handlers MSW de autenticación', () => {
  it('devuelve 200 con SessionOut del contrato real en un login correcto', async () => {
    const response = await login(MOCK_CREDENTIALS)

    expect(response.status).toBe(200)
    const body = (await response.json()) as SessionOut
    expect(body.token).toBe(MOCK_TOKEN)
    expect(body.expires_at).toMatch(/^\d{4}-\d{2}-\d{2}T/)
    expect(body.recruiter).toEqual({
      id: expect.any(String),
      email: MOCK_CREDENTIALS.email,
      full_name: expect.any(String),
    })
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

  it('GET /v1/auth/session devuelve SessionInfo sin token', async () => {
    const response = await getSession(MOCK_TOKEN)

    expect(response.status).toBe(200)
    const body = (await response.json()) as SessionInfo
    expect(body).not.toHaveProperty('token')
    expect(body.recruiter.email).toBe(MOCK_CREDENTIALS.email)
  })

  it('devuelve 422 validation_error con fields', async () => {
    const response = await login({
      email: MOCK_INVALID_FIELD_EMAIL,
      password: MOCK_CREDENTIALS.password,
    })

    expect(response.status).toBe(422)
    const body = (await response.json()) as ErrorResponse
    expect(body.code).toBe('validation_error')
    expect(body.fields).toEqual({ email: ['value_error'] })
    expect(body).not.toHaveProperty('fieldErrors')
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
    const logout = await fetch(`${API_URL}/v1/auth/logout`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(logout.status).toBe(204)
    expect((await getSession(MOCK_TOKEN)).status).toBe(401)
  })

  it('devuelve el listado del panel en los tres estados solo con sesión', async () => {
    const withToken = await fetch(`${API_URL}/v1/recruiter/job-openings`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(withToken.status).toBe(200)
    const body = (await withToken.json()) as Page
    expect(body).toMatchObject({ page: 1, total: MOCK_PANEL_JOB_POSTINGS.length })
    expect(body.items.map((posting) => posting.id)).toEqual(
      MOCK_PANEL_JOB_POSTINGS.map((posting) => posting.id),
    )
    expect(body.items[0]).toHaveProperty('seniority_level')
    expect(new Set(body.items.map((posting) => posting.status))).toEqual(
      new Set(['draft', 'published', 'closed']),
    )

    const withoutToken = await fetch(`${API_URL}/v1/recruiter/job-openings`)
    expect(withoutToken.status).toBe(401)
    expect(((await withoutToken.json()) as ErrorResponse).code).toBe(
      'authentication_required',
    )
  })

  it('devuelve el catálogo de habilidades sin alias ni recursos de aprendizaje', async () => {
    const response = await fetch(`${API_URL}/v1/skills`)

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
    const withToken = await fetch(`${API_URL}/v1/recruiter/job-openings/${id}`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })

    expect(withToken.status).toBe(200)
    const detail = getMockJobPostingDetail(id)
    expect(await withToken.json()).toEqual(detail && toWireDetail(detail))

    const missing = await fetch(
      `${API_URL}/v1/recruiter/job-openings/00000000-0000-4000-8000-000000000000`,
      { headers: { Authorization: `Bearer ${MOCK_TOKEN}` } },
    )
    expect(missing.status).toBe(404)
    expect(((await missing.json()) as ErrorResponse).code).toBe(
      'job_opening_not_found',
    )
  })

  it('bloquea el PATCH de campos no editables y aplica los permitidos (T-FE-07.03/04)', async () => {
    const publishedId = '10000000-0000-4000-8000-000000000002'
    const blocked = await fetch(`${API_URL}/v1/recruiter/job-openings/${publishedId}`, {
      method: 'PATCH',
      headers: {
        Authorization: `Bearer ${MOCK_TOKEN}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ seniority_level: 'senior' }),
    })

    expect(blocked.status).toBe(409)
    expect(((await blocked.json()) as ErrorResponse).code).toBe(
      'job_opening_not_editable',
    )

    const allowed = await fetch(`${API_URL}/v1/recruiter/job-openings/${publishedId}`, {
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
