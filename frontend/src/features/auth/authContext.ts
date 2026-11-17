import { createContext } from 'react'
import type { LoginRequest } from './authApi'
import type { StoredSession } from './authStorage'

export type AuthStatus = 'checking' | 'anonymous' | 'authenticated'
export type SessionNotice = 'expired' | 'unauthorized'

export interface AuthContextValue {
  status: AuthStatus
  session: StoredSession | null
  login: (input: LoginRequest) => Promise<StoredSession>
  logout: () => Promise<void>
  notice: SessionNotice | null
}

export const AuthContext = createContext<AuthContextValue | null>(null)
