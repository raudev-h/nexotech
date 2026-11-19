import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { saveSession } from '../features/auth/authStorage'
import { MOCK_CREDENTIALS, MOCK_PANEL_JOB_POSTINGS, MOCK_TOKEN } from '../test/msw/state'
import App from './App'

function renderAt(pathname: string) {
  window.history.replaceState({}, '', pathname)
  return render(<App />)
}

describe('App shell', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('monta i18n, el selector y la ruta raíz', () => {
    renderAt('/')

    expect(document.querySelector('[data-route="home"]')).not.toBeNull()
    expect(screen.getByRole('combobox', { name: 'Idioma' })).toBeInTheDocument()
  })

  it('resuelve la ruta de login', () => {
    renderAt('/login')

    expect(document.querySelector('[data-route="login"]')).not.toBeNull()
  })

  it('resuelve una ruta desconocida como no encontrada', () => {
    renderAt('/ruta-inexistente')

    expect(document.querySelector('[data-route="notFound"]')).not.toBeNull()
  })

  it('redirige al login al pedir una ruta protegida sin sesión', async () => {
    renderAt('/panel/jobs/9/edit')

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
  })

  it('muestra el listado del panel con una sesión válida', async () => {
    saveSession({
      token: MOCK_TOKEN,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    })
    renderAt('/panel')

    await waitFor(() =>
      expect(
        screen.getByText(MOCK_PANEL_JOB_POSTINGS[0]?.title ?? ''),
      ).toBeInTheDocument(),
    )
    expect(document.querySelector('[data-route="panel"]')).not.toBeNull()
  })

  it('renderiza la ruta profunda de edición con sesión', async () => {
    saveSession({
      token: MOCK_TOKEN,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    })
    renderAt('/panel/jobs/9/edit')

    await waitFor(() =>
      expect(
        document.querySelector('[data-route="panelJobEdit"]'),
      ).not.toBeNull(),
    )
  })
})
