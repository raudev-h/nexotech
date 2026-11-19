import { afterEach, describe, expect, it } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import App from './App'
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
