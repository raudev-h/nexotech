import type { components } from '../../lib/api/types.gen'
import type { SessionResponse } from './authApi'

export type Recruiter = components['schemas']['Recruiter']

export interface StoredSession {
  token: string
  expiresAt: string
  recruiter: Recruiter
}

export const SESSION_STORAGE_KEY = 'nexotech.session'

function sanitizeRecruiter(recruiter: Recruiter): Recruiter {
  return {
    id: recruiter.id,
    email: recruiter.email,
    ...(recruiter.displayName !== undefined && recruiter.displayName !== null
      ? { displayName: recruiter.displayName }
      : {}),
  }
}

export function toStoredSession(response: SessionResponse): StoredSession {
  return {
    token: response.token,
    expiresAt: response.expiresAt,
    recruiter: sanitizeRecruiter(response.recruiter),
  }
}

function isRecruiter(value: unknown): value is Recruiter {
  if (typeof value !== 'object' || value === null) {
    return false
  }

  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.id === 'number' &&
    typeof candidate.email === 'string' &&
    (candidate.displayName === undefined ||
      candidate.displayName === null ||
      typeof candidate.displayName === 'string')
  )
}

function isStoredSession(value: unknown): value is StoredSession {
  if (typeof value !== 'object' || value === null) {
    return false
  }

  const candidate = value as Record<string, unknown>
  return (
    typeof candidate.token === 'string' &&
    candidate.token.length > 0 &&
    typeof candidate.expiresAt === 'string' &&
    isRecruiter(candidate.recruiter)
  )
}

export function readSession(): StoredSession | null {
  const raw = sessionStorage.getItem(SESSION_STORAGE_KEY)

  if (!raw) {
    return null
  }

  try {
    const parsed: unknown = JSON.parse(raw)

    if (!isStoredSession(parsed)) {
      clearSession()
      return null
    }

    return {
      token: parsed.token,
      expiresAt: parsed.expiresAt,
      recruiter: sanitizeRecruiter(parsed.recruiter),
    }
  } catch {
    clearSession()
    return null
  }
}

export function saveSession(session: StoredSession): void {
  const safeSession: StoredSession = {
    token: session.token,
    expiresAt: session.expiresAt,
    recruiter: sanitizeRecruiter(session.recruiter),
  }

  sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(safeSession))
}

export function clearSession(): void {
  sessionStorage.removeItem(SESSION_STORAGE_KEY)
}

export function isSessionExpired(
  session: Pick<StoredSession, 'expiresAt'>,
  now: number = Date.now(),
): boolean {
  const expiresAt = Date.parse(session.expiresAt)

  if (!Number.isFinite(expiresAt)) {
    return true
  }

  return expiresAt <= now
}
