import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../../test/msw/state'
import { translate } from '../i18n/i18n'
import { saveSession } from './authStorage'

const t = (key: Parameters<typeof translate>[1]) => translate('es', key)

function renderPanelWithSession() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
  window.history.replaceState({}, '', '/panel')
  return render(<App />)
}

describe('LogoutButton', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('cierra la sesión en el servidor, borra el almacén, redirige y revoca el token', async () => {
    renderPanelWithSession()

    const logoutButton = await screen.findByRole('button', {
      name: t('auth.logout'),
    })
    const fetchSpy = vi.spyOn(globalThis, 'fetch')

    await userEvent.setup().click(logoutButton)

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
    expect(sessionStorage.getItem('nexotech.session')).toBeNull()
    expect(
      fetchSpy.mock.calls.some(([url]) =>
        String(url).endsWith('/auth/logout'),
      ),
    ).toBe(true)

    const response = await fetch(`${API_URL}/v1/auth/session`, {
      headers: { Authorization: `Bearer ${MOCK_TOKEN}` },
    })
    expect(response.status).toBe(401)
  })
})
