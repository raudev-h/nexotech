import { afterEach, describe, expect, it } from 'vitest'
import {
  addMockApplication,
  advanceMockAnalyses,
  completeMockAnalysis,
  disableMockAnalysisSimulation,
  enableMockAnalysisSimulation,
  getMockApplication,
  MOCK_APPLICATIONS,
  MOCK_SKILLS,
  relaunchMockAnalysis,
  type MockApplication,
} from './state'

/**
 * Sin backend no hay worker que termine los análisis: el mock lo simula para
 * poder recorrer la demo (T-FE-56). En los tests está apagado salvo que se
 * encienda a mano; en el navegador lo enciende `browser.ts`.
 */

const LAURA = MOCK_APPLICATIONS[0]
const MARCO = MOCK_APPLICATIONS[1] // running desde los datos de ejemplo
const ELENA = MOCK_APPLICATIONS[4] // failed

function skillId(slug: string) {
  const skill = MOCK_SKILLS.find((item) => item.slug === slug)
  if (!skill) throw new Error(slug)
  return skill.id
}

function newPendingApplication(overrides: Partial<MockApplication> = {}): MockApplication {
  const application: MockApplication = {
    ...LAURA,
    id: '20000000-0000-4000-8000-0000000000a1',
    candidateEmail: 'sim@example.com',
    githubUsername: 'verified-dev',
    gitlabUsername: null,
    trackingToken: 'mock-tracking-simulation-000000000000000000000000a1',
    declaredSkillIds: [skillId('react'), skillId('aws')],
    analysisStatus: 'pending',
    analysisError: null,
    analysisFinishedAt: null,
    verifiedProfile: {
      accounts: [
        { provider: 'github', username: 'verified-dev', ownershipStatus: 'not_verified', ownershipVerifiedAt: null },
      ],
      detectedSkills: [],
      declaredOnlySkills: [],
    },
    ...overrides,
  }
  addMockApplication(application)
  return application
}

afterEach(() => {
  disableMockAnalysisSimulation()
})

describe('completeMockAnalysis', () => {
  it('termina el análisis con habilidades detectadas, pruebas por cuenta y las declaradas sin detectar aparte', () => {
    const application = newPendingApplication()

    const done = completeMockAnalysis(application.id)

    expect(done?.analysisStatus).toBe('completed')
    expect(done?.analysisFinishedAt).not.toBeNull()
    const detected = done?.verifiedProfile.detectedSkills ?? []
    expect(detected.map((item) => item.skill.slug)).toEqual(['react'])
    expect(detected[0]?.evidence.length).toBeGreaterThan(0)
    expect(detected[0]?.evidence.every((item) => item.provider === 'github')).toBe(true)
    expect(detected[0]?.evidence[0]?.evidenceUrl).toMatch(/^https:\/\/github\.com\/verified-dev\//)
    expect(done?.verifiedProfile.declaredOnlySkills.map((item) => item.slug)).toEqual(['aws'])
  })

  it('el nivel con cuentas verificadas es débil si ninguna cuenta está verificada y fuerte si lo está', () => {
    const unverified = newPendingApplication()
    expect(completeMockAnalysis(unverified.id)?.verifiedProfile.detectedSkills[0]).toMatchObject({
      evidenceLevel: 'strong',
      verifiedEvidenceLevel: 'weak',
    })

    const verified = newPendingApplication({
      id: '20000000-0000-4000-8000-0000000000a2',
      candidateEmail: 'sim2@example.com',
      trackingToken: 'mock-tracking-simulation-000000000000000000000000a2',
      verifiedProfile: {
        accounts: [
          {
            provider: 'github',
            username: 'verified-dev',
            ownershipStatus: 'verified',
            ownershipVerifiedAt: '2026-11-23T10:00:00.000Z',
          },
        ],
        detectedSkills: [],
        declaredOnlySkills: [],
      },
    })
    expect(completeMockAnalysis(verified.id)?.verifiedProfile.detectedSkills[0]).toMatchObject({
      evidenceLevel: 'strong',
      verifiedEvidenceLevel: 'strong',
    })
  })

  it('sin habilidades declaradas detectables detecta Python', () => {
    const application = newPendingApplication({ declaredSkillIds: [] })
    expect(completeMockAnalysis(application.id)?.verifiedProfile.detectedSkills.map((item) => item.skill.slug)).toEqual([
      'python',
    ])
  })

  it('no toca análisis que no están en curso ni postulaciones que no existen', () => {
    expect(completeMockAnalysis(LAURA.id)).toBeUndefined()
    expect(completeMockAnalysis('20000000-0000-4000-8000-00000000dead')).toBeUndefined()
    expect(getMockApplication(LAURA.id)?.analysisFinishedAt).toBe(LAURA.analysisFinishedAt)
  })
})

describe('simulación del worker de análisis', () => {
  it('apagada (por defecto en los tests) no termina nada', () => {
    const application = newPendingApplication()
    advanceMockAnalyses(Date.now() + 60_000)
    expect(getMockApplication(application.id)?.analysisStatus).toBe('pending')
  })

  it('encendida termina los análisis empezados en la sesión tras el retraso, no antes', () => {
    enableMockAnalysisSimulation(8_000)
    const start = Date.now()
    const application = newPendingApplication()

    advanceMockAnalyses(start + 7_000)
    expect(getMockApplication(application.id)?.analysisStatus).toBe('pending')

    advanceMockAnalyses(start + 9_000)
    expect(getMockApplication(application.id)?.analysisStatus).toBe('completed')
  })

  it('un relanzamiento también termina; el running de los datos de ejemplo se queda como está', () => {
    enableMockAnalysisSimulation(8_000)
    const start = Date.now()
    relaunchMockAnalysis(ELENA.id)

    advanceMockAnalyses(start + 9_000)

    expect(getMockApplication(ELENA.id)?.analysisStatus).toBe('completed')
    expect(getMockApplication(MARCO.id)?.analysisStatus).toBe('running')
  })
})
