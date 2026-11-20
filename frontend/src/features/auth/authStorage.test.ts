import { describe, expect, it } from 'vitest'
import type { SessionResponse } from './authApi'
import {
  clearSession,
  isSessionExpired,
  readSession,
  saveSession,
  SESSION_STORAGE_KEY,
  toStoredSession,
} from './authStorage'

const future = new Date(Date.now() + 60 * 60 * 1000).toISOString()
const past = new Date(Date.now() - 60 * 60 * 1000).toISOString()

function sessionResponse(): SessionResponse {
  return {
    token: 'token-secreto',
    expiresAt: future,
    recruiter: {
      id: 'r-3',
      email: 'ana@example.com',
      displayName: 'Ana',
    },
  }
}

describe('authStorage', () => {
  it('guarda, lee y borra la sesión en sessionStorage', () => {
    saveSession(toStoredSession(sessionResponse()))

    expect(readSession()).toEqual({
      token: 'token-secreto',
      expiresAt: future,
      recruiter: {
        id: 'r-3',
        email: 'ana@example.com',
        displayName: 'Ana',
      },
    })
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).not.toBeNull()

    clearSession()

    expect(readSession()).toBeNull()
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('nunca usa localStorage', () => {
    saveSession(toStoredSession(sessionResponse()))

    expect(localStorage.length).toBe(0)
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('no guarda la contraseña aunque venga en el objeto', () => {
    const withPassword = {
      ...toStoredSession(sessionResponse()),
      password: 'super-secreta',
      recruiter: {
        ...toStoredSession(sessionResponse()).recruiter,
        password: 'otra-secreta',
      },
    }

    saveSession(withPassword as never)

    const stored = sessionStorage.getItem(SESSION_STORAGE_KEY) ?? ''
    expect(stored).not.toContain('super-secreta')
    expect(stored).not.toContain('otra-secreta')
    expect(stored).not.toContain('password')
  })

  it('descarta una sesión corrupta', () => {
    sessionStorage.setItem(SESSION_STORAGE_KEY, '{no es json')

    expect(readSession()).toBeNull()
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).toBeNull()
  })

  it('detecta la caducidad', () => {
    expect(isSessionExpired({ expiresAt: past })).toBe(true)
    expect(isSessionExpired({ expiresAt: future })).toBe(false)
  })
})
