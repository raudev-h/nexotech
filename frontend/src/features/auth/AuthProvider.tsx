import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { getSessionRequest, loginRequest, logoutRequest } from './authApi'
import {
  clearSession,
  isSessionExpired,
  readSession,
  saveSession,
  toStoredSession,
  type StoredSession,
} from './authStorage'
import { AuthContext, type AuthContextValue, type AuthStatus } from './authContext'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [status, setStatus] = useState<AuthStatus>('checking')
  const [session, setSession] = useState<StoredSession | null>(null)

  useEffect(() => {
    let active = true

    async function restoreSession() {
      const stored = readSession()

      if (!stored || isSessionExpired(stored)) {
        clearSession()
        if (active) {
          setSession(null)
          setStatus('anonymous')
        }
        return
      }

      try {
        const response = await getSessionRequest(stored.token)

        if (!active) {
          return
        }

        const nextSession = toStoredSession(response)
        saveSession(nextSession)
        setSession(nextSession)
        setStatus('authenticated')
      } catch {
        if (!active) {
          return
        }

        clearSession()
        setSession(null)
        setStatus('anonymous')
      }
    }

    void restoreSession()

    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (input: Parameters<typeof loginRequest>[0]) => {
    const response = await loginRequest(input)
    const nextSession = toStoredSession(response)
    saveSession(nextSession)
    setSession(nextSession)
    setStatus('authenticated')
    return nextSession
  }, [])

  const logout = useCallback(async () => {
    try {
      if (session?.token) {
        await logoutRequest(session.token)
      }
    } finally {
      clearSession()
      setSession(null)
      setStatus('anonymous')
    }
  }, [session])

  const value = useMemo<AuthContextValue>(
    () => ({ status, session, login, logout }),
    [status, session, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
