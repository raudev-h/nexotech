import { request } from '../../lib/api/client'
import type { components } from '../../lib/api/types.gen'

export type LoginRequest = components['schemas']['LoginRequest']
export type SessionResponse = components['schemas']['SessionResponse']

export function loginRequest(body: LoginRequest): Promise<SessionResponse> {
  return request<SessionResponse>('/auth/login', {
    method: 'POST',
    body,
  })
}

export function getSessionRequest(token: string): Promise<SessionResponse> {
  return request<SessionResponse>('/auth/session', { token })
}

export function logoutRequest(token: string): Promise<void> {
  return request<void>('/auth/logout', {
    method: 'POST',
    token,
  })
}
