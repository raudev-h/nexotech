import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../../test/msw/state'
import { AuthProvider } from './AuthProvider'
import { saveSession, type StoredSession } from './authStorage'
import { useAuth } from './useAuth'

function Probe() {
  const { status, session } = useAuth()
  return <span>{`${status}:${session?.recruiter.email ?? ''}`}</span>
}

function renderProvider() {
  return render(
    <AuthProvider>
      <Probe />
    </AuthProvider>,
  )
}

function storedSession(overrides: Partial<StoredSession> = {}): StoredSession {
  return {
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    ...overrides,
  }
}

describe('AuthProvider y useAuth', () => {
  it('pasa de checking a anonymous cuando no hay sesión guardada', async () => {
    renderProvider()

    expect(await screen.findByText('anonymous:')).toBeInTheDocument()
  })

  it('pasa de checking a authenticated cuando la sesión guardada es válida', async () => {
    saveSession(storedSession())

    renderProvider()

    expect(screen.getByText('checking:')).toBeInTheDocument()
    expect(
      await screen.findByText(`authenticated:${MOCK_CREDENTIALS.email}`),
    ).toBeInTheDocument()
  })

  it('pasa de checking a anonymous y limpia la sesión si el token no vale', async () => {
    saveSession(storedSession({ token: 'token-invalido' }))

    renderProvider()

    expect(screen.getByText('checking:')).toBeInTheDocument()
    expect(await screen.findByText('anonymous:')).toBeInTheDocument()
    expect(sessionStorage.length).toBe(0)
  })

  it('no valida contra el servidor una sesión ya caducada y la limpia', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    saveSession(
      storedSession({
        expiresAt: new Date(Date.now() - 1000).toISOString(),
      }),
    )

    renderProvider()

    expect(await screen.findByText('anonymous:')).toBeInTheDocument()
    expect(sessionStorage.length).toBe(0)
    expect(fetchSpy).not.toHaveBeenCalled()
  })
})
