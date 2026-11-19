import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'
import { fromWireSession, type SessionResponse } from '../../lib/api/wire'

type Schemas = components['schemas']

export type LoginRequest = Schemas['LoginRequest']
export type { SessionResponse }

export async function loginRequest(body: LoginRequest): Promise<SessionResponse> {
  return fromWireSession(
    await request<Schemas['SessionOut']>('/v1/auth/login', { method: 'POST', body }),
  )
}

/** `GET /v1/auth/session` no devuelve token: se conserva el de la sesión actual. */
export async function getSessionRequest(token: string): Promise<SessionResponse> {
  return fromWireSession(
    await request<Schemas['SessionInfo']>('/v1/auth/session', { token }),
    token,
  )
}

export function logoutRequest(token: string): Promise<void> {
  return request<void>('/v1/auth/logout', { method: 'POST', token })
}
