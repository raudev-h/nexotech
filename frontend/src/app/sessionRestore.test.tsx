import { afterEach, describe, expect, it } from 'vitest'
import { render, waitFor } from '@testing-library/react'
import App from './App'
import {
  saveSession,
  type StoredSession,
} from '../features/auth/authStorage'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../test/msw/state'

function storedSession(overrides: Partial<StoredSession> = {}): StoredSession {
  return {
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    ...overrides,
  }
}

function renderAt(pathname: string) {
  window.history.replaceState({}, '', pathname)
  return render(<App />)
}

describe('restauración de sesión al recargar', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('autentica con un token válido y mantiene la ruta profunda', async () => {
    saveSession(storedSession())

    renderAt('/panel/jobs/9/edit')

    await waitFor(() =>
      expect(
        document.querySelector('[data-route="panelJobEdit"]'),
      ).not.toBeNull(),
    )
    expect(window.location.pathname).toBe('/panel/jobs/9/edit')
  })

  it('limpia un token inválido y redirige al login', async () => {
    saveSession(storedSession({ token: 'token-invalido' }))

    renderAt('/panel/jobs/9/edit')

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
    expect(sessionStorage.length).toBe(0)
    expect(new URLSearchParams(window.location.search).get('returnTo')).toBe(
      '/panel/jobs/9/edit',
    )
  })
})
