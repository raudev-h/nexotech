import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { subscribeToAuthenticationRequired } from '../../lib/api/authEvents'
import { saveActiveEditorDraft } from '../job-postings/editorDraftStorage'
import { getSessionRequest, loginRequest, logoutRequest } from './authApi'
import {
  clearSession,
  isSessionExpired,
  readSession,
  saveSession,
  toStoredSession,
  type StoredSession,
} from './authStorage'
import {
  AuthContext,
  type AuthContextValue,
  type AuthStatus,
  type SessionNotice,
} from './authContext'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [status, setStatus] = useState<AuthStatus>('checking')
  const [session, setSession] = useState<StoredSession | null>(null)
  const [notice, setNotice] = useState<SessionNotice | null>(null)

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

  const expireSession = useCallback((reason: SessionNotice) => {
    saveActiveEditorDraft()
    clearSession()
    setSession(null)
    setStatus('anonymous')
    setNotice(reason)
  }, [])

  useEffect(() => {
    if (status !== 'authenticated') {
      return
    }

    return subscribeToAuthenticationRequired(() => {
      expireSession('unauthorized')
    })
  }, [status, expireSession])

  useEffect(() => {
    if (status !== 'authenticated' || !session) {
      return
    }

    const expiresAt = Date.parse(session.expiresAt)
    const delay = Number.isFinite(expiresAt) ? expiresAt - Date.now() : 0
    const timer = setTimeout(() => expireSession('expired'), Math.max(delay, 0))

    return () => clearTimeout(timer)
  }, [status, session, expireSession])

  const login = useCallback(async (input: Parameters<typeof loginRequest>[0]) => {
    const response = await loginRequest(input)
    const nextSession = toStoredSession(response)
    saveSession(nextSession)
    setSession(nextSession)
    setStatus('authenticated')
    setNotice(null)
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
      setNotice(null)
    }
  }, [session])

  const value = useMemo<AuthContextValue>(
    () => ({ status, session, login, logout, notice }),
    [status, session, login, logout, notice],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
