import type { components } from '../../lib/api/types.gen'

export type Skill = components['schemas']['Skill']

export const MOCK_TOKEN = 'mock-session-token'

export const MOCK_CREDENTIALS = {
  email: 'recruiter@nexotech.dev',
  password: 'nexotech123',
}

export const MOCK_RATE_LIMITED_EMAIL = 'blocked@nexotech.dev'
export const MOCK_INVALID_FIELD_EMAIL = 'invalid-field@nexotech.dev'
export const MOCK_UNAVAILABLE_EMAIL = 'offline@nexotech.dev'

export const MOCK_SKILLS: Skill[] = [
  {
    id: '00000000-0000-4000-8000-000000000001',
    slug: 'python',
    name: 'Python',
    category: 'language',
  },
  {
    id: '00000000-0000-4000-8000-000000000002',
    slug: 'javascript',
    name: 'JavaScript',
    category: 'language',
  },
  {
    id: '00000000-0000-4000-8000-000000000003',
    slug: 'react',
    name: 'React',
    category: 'framework',
  },
  {
    id: '00000000-0000-4000-8000-000000000004',
    slug: 'postgresql',
    name: 'PostgreSQL',
    category: 'database',
  },
  {
    id: '00000000-0000-4000-8000-000000000005',
    slug: 'docker',
    name: 'Docker',
    category: 'tool',
  },
  {
    id: '00000000-0000-4000-8000-000000000006',
    slug: 'aws',
    name: 'AWS',
    category: 'cloud',
  },
]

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
