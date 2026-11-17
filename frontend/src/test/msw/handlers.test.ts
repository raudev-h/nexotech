import { describe, expect, it } from 'vitest'
import type { components } from '../../lib/api/types.gen'
import { API_URL } from '../../lib/api'
import {
  MOCK_CREDENTIALS,
  MOCK_INVALID_FIELD_EMAIL,
  MOCK_RATE_LIMITED_EMAIL,
  MOCK_TOKEN,
  MOCK_UNAVAILABLE_EMAIL,
} from './state'

type ErrorResponse = components['schemas']['ErrorResponse']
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
})
