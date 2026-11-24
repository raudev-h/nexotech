import { describe, expect, it } from 'vitest'
import { API_URL } from '../../lib/api'
import {
  loadMockDatabase,
  MOCK_DB_STORAGE_KEY,
  saveMockDatabase,
} from './persistence'
import {
  exportMockDatabase,
  getMockApplication,
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  getMockPublicJobPostings,
  importMockDatabase,
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
  resetMockPanelJobPostings,
  transitionMockJobPosting,
} from './state'

const draftId = MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === 'draft')?.id ?? ''

describe('base de datos simulada: exportar e importar', () => {
  it('ida y vuelta conserva una vacante publicada tras reiniciar', () => {
    transitionMockJobPosting(draftId, 'published')
    const snapshot = exportMockDatabase()

    resetMockPanelJobPostings()
    expect(getMockJobPostingDetail(draftId)?.status).toBe('draft')

    expect(importMockDatabase(snapshot)).toBe(true)
    expect(getMockJobPostingDetail(draftId)?.status).toBe('published')
    expect(getMockPanelJobPostings().find((item) => item.id === draftId)?.status).toBe(
      'published',
    )
    expect(
      getMockPublicJobPostings({ page: 1, pageSize: 20 }).items.map((item) => item.id),
    ).toContain(draftId)
  })

  it('rechaza un snapshot inválido sin tocar el estado', () => {
    const before = exportMockDatabase()

    expect(importMockDatabase(null)).toBe(false)
    expect(importMockDatabase({ panelJobPostings: 'x' })).toBe(false)
    expect(importMockDatabase({ panelJobPostings: [], jobPostingDetails: {} })).toBe(false)
    expect(exportMockDatabase()).toEqual(before)
  })
})

describe('persistencia en sessionStorage (solo navegador en desarrollo)', () => {
  it('guarda y recupera la base simulada como si se recargara la página', () => {
    transitionMockJobPosting(draftId, 'published')
    saveMockDatabase(sessionStorage)

    // Recarga: el módulo vuelve a los datos de ejemplo…
    resetMockPanelJobPostings()
    // …y el arranque del worker recupera lo guardado.
    expect(loadMockDatabase(sessionStorage)).toBe(true)

    expect(getMockJobPostingDetail(draftId)?.status).toBe('published')
  })

  it('sin nada guardado arranca con los datos de ejemplo', () => {
    expect(loadMockDatabase(sessionStorage)).toBe(false)
    expect(getMockJobPostingDetail(draftId)?.status).toBe('draft')
  })

  it('ignora un valor corrupto', () => {
    sessionStorage.setItem(MOCK_DB_STORAGE_KEY, '{no es json')

    expect(loadMockDatabase(sessionStorage)).toBe(false)
    expect(getMockJobPostingDetail(draftId)?.status).toBe('draft')
  })

  it('no rompe si el almacenamiento no está disponible', () => {
    const broken = {
      getItem: () => {
        throw new Error('bloqueado')
      },
      setItem: () => {
        throw new Error('bloqueado')
      },
    } as unknown as Storage

    expect(() => saveMockDatabase(broken)).not.toThrow()
    expect(loadMockDatabase(broken)).toBe(false)
  })
})

/**
 * Una copia de `sessionStorage` guardada por una versión anterior (002 sin
 * análisis, o 003 v0.3 con `accounts`) no debe tumbar el listado: sin
 * `analysis_status`, `AnalysisStatusBadge` llamaba a `t(undefined)` y la
 * pantalla se quedaba en negro.
 */
describe('copias guardadas por versiones anteriores', () => {
  const legacyId = '29999999-0000-4000-8000-000000000001'

  function legacySnapshot(application: Record<string, unknown>) {
    const current = exportMockDatabase()
    return {
      panelJobPostings: current.panelJobPostings,
      jobPostingDetails: current.jobPostingDetails,
      applications: [application],
    }
  }

  const application002 = {
    id: legacyId,
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Ana Legacy',
    candidateEmail: 'ana@example.com',
    githubUsername: 'ana-dev',
    repoAnalysisConsent: true,
    preferredLanguage: 'es',
    stage: 'received',
    declaredSkillIds: [],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-20T10:00:00.000Z',
    updatedAt: '2026-11-20T10:00:00.000Z',
    trackingToken: 'legacy-tracking-token-000000000000000000000000000001',
  }

  it('una postulación de 002 se completa con los campos de 003 y 004', () => {
    expect(importMockDatabase(legacySnapshot(application002))).toBe(true)

    const imported = getMockApplication(legacyId)
    expect(imported?.analysisStatus).toBe('pending')
    expect(imported?.analysisError).toBeNull()
    expect(imported?.ownershipChallengeCode).toMatch(/^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{2}$/)
    expect(imported?.verifiedProfile).toEqual({
      account: { username: 'ana-dev', ownershipStatus: 'not_verified', ownershipVerifiedAt: null },
      detectedSkills: [],
      declaredOnlySkills: [],
    })
    expect(imported?.fit).toBeNull()
  })

  it('sin cuenta de GitHub queda not_applicable y sin código ni cuenta', () => {
    importMockDatabase(
      legacySnapshot({ ...application002, githubUsername: null, repoAnalysisConsent: false }),
    )

    const imported = getMockApplication(legacyId)
    expect(imported?.analysisStatus).toBe('not_applicable')
    expect(imported?.ownershipChallengeCode).toBeNull()
    expect(imported?.verifiedProfile.account).toBeNull()
  })

  it('el listado de la vacante trae analysis_status en cada fila tras importarla', async () => {
    importMockDatabase(legacySnapshot(application002))

    const response = await fetch(
      `${API_URL}/v1/recruiter/job-openings/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`,
      { headers: { Authorization: `Bearer ${MOCK_TOKEN}` } },
    )
    const body = (await response.json()) as { items: { id: string; analysis_status?: string }[] }

    expect(response.status).toBe(200)
    expect(body.items.find((item) => item.id === legacyId)?.analysis_status).toBe('pending')
  })

  it('accounts de 003 v0.3 pasa a una sola cuenta de GitHub, sin provider', () => {
    importMockDatabase(
      legacySnapshot({
        ...application002,
        ownershipChallengeCode: 'aaaa-bbbb-cc',
        analysisStatus: 'completed',
        analysisError: null,
        analysisFinishedAt: '2026-11-20T10:01:00.000Z',
        fit: null,
        verifiedProfile: {
          accounts: [
            { provider: 'gitlab', username: 'ana.gl', ownershipStatus: 'not_verified', ownershipVerifiedAt: null },
            {
              provider: 'github',
              username: 'ana-dev',
              ownershipStatus: 'verified',
              ownershipVerifiedAt: '2026-11-20T11:00:00.000Z',
            },
          ],
          detectedSkills: [
            {
              skill: { slug: 'python', name: 'Python', category: 'language' },
              evidenceLevel: 'strong',
              verifiedEvidenceLevel: 'strong',
              repositoryCount: 2,
              lastActivityAt: '2026-11-01T12:00:00.000Z',
              evidence: [
                {
                  provider: 'github',
                  repositoryFullName: 'ana-dev/api',
                  repositoryUrl: 'https://github.com/ana-dev/api',
                  filePath: 'pyproject.toml',
                  evidenceUrl: 'https://github.com/ana-dev/api/blob/main/pyproject.toml',
                },
                {
                  provider: 'gitlab',
                  repositoryFullName: 'ana.gl/tool',
                  repositoryUrl: 'https://gitlab.com/ana.gl/tool',
                  filePath: 'setup.py',
                  evidenceUrl: 'https://gitlab.com/ana.gl/tool/-/blob/main/setup.py',
                },
              ],
            },
          ],
          declaredOnlySkills: [],
        },
      }),
    )

    const profile = getMockApplication(legacyId)?.verifiedProfile
    expect(profile?.account).toEqual({
      username: 'ana-dev',
      ownershipStatus: 'verified',
      ownershipVerifiedAt: '2026-11-20T11:00:00.000Z',
    })
    expect(profile).not.toHaveProperty('accounts')
    expect(profile?.detectedSkills[0]?.evidence).toEqual([
      {
        repositoryFullName: 'ana-dev/api',
        repositoryUrl: 'https://github.com/ana-dev/api',
        filePath: 'pyproject.toml',
        evidenceUrl: 'https://github.com/ana-dev/api/blob/main/pyproject.toml',
      },
    ])
    expect(getMockApplication(legacyId)?.ownershipChallengeCode).toBe('aaaa-bbbb-cc')
  })
})
