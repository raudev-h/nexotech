import { afterEach, describe, expect, it } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import App from './App'
import { API_URL } from '../lib/api'
import { server } from '../test/msw/server'
import { getSessionRequest } from '../features/auth/authApi'
import { saveSession } from '../features/auth/authStorage'
import { translate } from '../features/i18n/i18n'
import { MOCK_CREDENTIALS, MOCK_TOKEN, revokeMockToken } from '../test/msw/state'

const t = (key: Parameters<typeof translate>[1]) => translate('es', key)

function renderAuthenticatedPanel() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
  window.history.replaceState({}, '', '/panel')
  return render(<App />)
}

describe('manejo global de 401', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('limpia la sesión y redirige al login ante un 401 autenticado', async () => {
    renderAuthenticatedPanel()

    await screen.findByRole('button', { name: t('auth.logout') })
    revokeMockToken(MOCK_TOKEN)

    await expect(getSessionRequest(MOCK_TOKEN)).rejects.toMatchObject({
      failure: { code: 'authentication_required' },
    })

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
    expect(sessionStorage.getItem('nexotech.session')).toBeNull()
    expect(
      await screen.findByText(t('errors.authenticationRequired')),
    ).toBeInTheDocument()
  })
})

describe('rutas nuevas de postulaciones protegidas (T-FE-24.06, CA-API-32)', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it.each([
    '/panel/jobs/10000000-0000-4000-8000-000000000002/applications',
    '/panel/applications/20000000-0000-4000-8000-000000000001',
  ])('%s sin sesión redirige a /login?returnTo=…', async (path) => {
    window.history.replaceState({}, '', path)
    render(<App />)

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
    expect(new URLSearchParams(window.location.search).get('returnTo')).toBe(path)
  })

  it('un 401 durante la carga del listado limpia la sesión', async () => {
    saveSession({
      token: MOCK_TOKEN,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    })
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id/applications`, () =>
        HttpResponse.json({ code: 'authentication_required', message: 'x' }, { status: 401 }),
      ),
    )
    window.history.replaceState({}, '', '/panel/jobs/10000000-0000-4000-8000-000000000002/applications')
    render(<App />)

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
    expect(sessionStorage.getItem('nexotech.session')).toBeNull()
  })
})
