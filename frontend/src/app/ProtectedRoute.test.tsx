import { afterEach, describe, expect, it } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import {
  AuthContext,
  type AuthContextValue,
  type AuthStatus,
} from '../features/auth/authContext'
import { I18nProvider } from '../features/i18n/I18nProvider'
import { ProtectedRoute } from './ProtectedRoute'
import { RouterProvider } from './RouterProvider'

function renderGuard(status: AuthStatus, pathname: string) {
  window.history.replaceState({}, '', pathname)

  const value: AuthContextValue = {
    status,
    session: null,
    login: async () => {
      throw new Error('login no se usa en esta prueba')
    },
    logout: async () => {},
    notice: null,
  }

  return render(
    <I18nProvider initialLocale="es">
      <RouterProvider>
        <AuthContext.Provider value={value}>
          <ProtectedRoute>
            <p>contenido protegido</p>
          </ProtectedRoute>
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
}

describe('ProtectedRoute', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('no redirige mientras comprueba la sesión', () => {
    renderGuard('checking', '/panel/jobs/1/edit')

    expect(window.location.pathname).toBe('/panel/jobs/1/edit')
    expect(screen.getByRole('status')).toBeInTheDocument()
    expect(screen.queryByText('contenido protegido')).not.toBeInTheDocument()
  })

  it('redirige al login con returnTo cuando no hay sesión', async () => {
    renderGuard('anonymous', '/panel/jobs/1/edit')

    await waitFor(() => expect(window.location.pathname).toBe('/login'))

    const params = new URLSearchParams(window.location.search)
    expect(params.get('returnTo')).toBe('/panel/jobs/1/edit')
  })

  it('muestra el contenido cuando hay sesión', () => {
    renderGuard('authenticated', '/panel')

    expect(screen.getByText('contenido protegido')).toBeInTheDocument()
  })
})
