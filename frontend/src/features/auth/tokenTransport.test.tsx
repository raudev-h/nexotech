import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../../app/App'
import { server } from '../../test/msw/server'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../../test/msw/state'
import { translate } from '../i18n/i18n'
import { SESSION_STORAGE_KEY } from './authStorage'

const CONSOLE_METHODS = ['log', 'info', 'warn', 'error', 'debug'] as const

afterEach(() => {
  server.events.removeAllListeners()
  vi.restoreAllMocks()
})

/**
 * El backend mantiene `Authorization: Bearer` con token opaco (plan backend
 * C-16, §8.2), así que no hace falta cookie ni CSRF. Se comprueba que el token
 * solo viaja en esa cabecera y solo vive en `sessionStorage` (RNF-FE-09).
 */
describe('transporte del token con el contrato real (T-FE-13.03, CA-01-03, CA-01-04)', () => {
  it('tras el login, el token va solo en Bearer y nunca en URL, localStorage ni logs', async () => {
    const spies = CONSOLE_METHODS.map((method) =>
      vi.spyOn(console, method).mockImplementation(() => undefined),
    )
    const requests: { url: string; authorization: string | null }[] = []
    server.events.on('request:start', ({ request }) => {
      requests.push({ url: request.url, authorization: request.headers.get('Authorization') })
    })

    window.history.replaceState({}, '', '/login')
    render(<App />)
    const user = userEvent.setup()
    await user.type(
      await screen.findByLabelText(translate('es', 'auth.email')),
      MOCK_CREDENTIALS.email,
    )
    await user.type(
      screen.getByLabelText(translate('es', 'auth.password')),
      MOCK_CREDENTIALS.password,
    )
    await user.click(screen.getByRole('button', { name: translate('es', 'auth.submit') }))

    await waitFor(() => expect(window.location.pathname).toBe('/panel'))
    await waitFor(() =>
      expect(requests.some((item) => item.url.includes('/v1/recruiter/job-openings'))).toBe(true),
    )

    // Solo en sessionStorage, nunca en localStorage.
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).toContain(MOCK_TOKEN)
    for (let index = 0; index < localStorage.length; index += 1) {
      const key = localStorage.key(index) ?? ''
      expect(localStorage.getItem(key) ?? '').not.toContain(MOCK_TOKEN)
    }

    // Nunca en la URL: ni en la de la app ni en las de la API.
    expect(window.location.href).not.toContain(MOCK_TOKEN)
    for (const item of requests) {
      expect(item.url).not.toContain(MOCK_TOKEN)
    }

    // Las rutas del reclutador lo reciben en la cabecera Bearer.
    const recruiterCalls = requests.filter((item) => item.url.includes('/v1/recruiter/'))
    expect(recruiterCalls.length).toBeGreaterThan(0)
    for (const item of recruiterCalls) {
      expect(item.authorization).toBe(`Bearer ${MOCK_TOKEN}`)
    }

    // Las rutas públicas y el propio login no lo envían.
    const publicCalls = requests.filter(
      (item) => item.url.includes('/v1/auth/login') || item.url.includes('/v1/skills'),
    )
    for (const item of publicCalls) {
      expect(item.authorization).toBeNull()
    }

    // Ningún log contiene el token.
    for (const spy of spies) {
      for (const call of spy.mock.calls) {
        expect(JSON.stringify(call)).not.toContain(MOCK_TOKEN)
      }
    }
  })
})
