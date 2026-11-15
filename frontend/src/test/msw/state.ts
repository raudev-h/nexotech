export const MOCK_TOKEN = 'mock-session-token'

export const MOCK_CREDENTIALS = {
  email: 'recruiter@nexotech.dev',
  password: 'nexotech123',
}

export const MOCK_RATE_LIMITED_EMAIL = 'blocked@nexotech.dev'
export const MOCK_INVALID_FIELD_EMAIL = 'invalid-field@nexotech.dev'
export const MOCK_UNAVAILABLE_EMAIL = 'offline@nexotech.dev'

let revokedTokens = new Set<string>()

export function isMockTokenValid(token: string | null): boolean {
  return token === MOCK_TOKEN && !revokedTokens.has(token)
}

export function revokeMockToken(token: string): void {
  revokedTokens.add(token)
}

export function resetMockAuthState(): void {
  revokedTokens = new Set<string>()
}
