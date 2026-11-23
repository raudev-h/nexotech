import type { components } from '../../lib/api/applications.mock.gen'

type AppSchemas = components['schemas']

/**
 * Fixtures con la forma del contrato simulado para los tests de seguimiento
 * de F1 (fases 3 y 4). Solo los usan los tests; el mock de MSW tiene los suyos.
 */

export const TRACKING_TEST_TOKEN = 'tracking-token-f1'
export const TRACKING_TEST_CODE = '7f3a-9c0d-a2'

export function candidateProfileWire(
  overrides: Partial<AppSchemas['VerifiedProfileCandidate']> = {},
): AppSchemas['VerifiedProfileCandidate'] {
  return {
    accounts: [{ provider: 'github', ownership_status: 'not_verified' }],
    detected_skills: [
      {
        skill: { slug: 'python', name: 'Python', category: 'language' },
        evidence_level: 'strong',
        verified_evidence_level: 'weak',
        repository_count: 3,
        last_activity_at: '2026-10-02T12:00:00Z',
      },
    ],
    declared_only_skills: [{ slug: 'docker', name: 'Docker', category: 'tool' }],
    ...overrides,
  }
}

export function emptyProfileWire(): AppSchemas['VerifiedProfileCandidate'] {
  return { accounts: [], detected_skills: [], declared_only_skills: [] }
}

export function trackingWire(
  overrides: Partial<AppSchemas['ApplicationTracking']> = {},
): AppSchemas['ApplicationTracking'] {
  return {
    job_opening: {
      id: '10000000-0000-4000-8000-000000000002',
      title: 'Data analyst',
      status: 'published',
    },
    applied_at: '2026-11-18T10:00:00.000Z',
    stage: 'received',
    declared_skills: [{ slug: 'docker', name: 'Docker' }],
    analysis_status: 'completed',
    analysis_error: null,
    ownership_challenge_code: TRACKING_TEST_CODE,
    verified_profile: candidateProfileWire(),
    ...overrides,
  }
}

export function verificationWire(
  checks: AppSchemas['OwnershipCheck'][],
  overrides: Partial<AppSchemas['ApplicationTracking']> = {},
): AppSchemas['OwnershipVerificationResponse'] {
  return { ...trackingWire(overrides), ownership_check: checks }
}
