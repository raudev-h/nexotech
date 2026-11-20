import type {
  JobPostingDetail,
  JobPostingSummary,
  JobPostingUpdateRequest,
  Skill,
  SkillRef,
} from '../../lib/api/wire'

export type { JobPostingDetail, JobPostingSummary, JobPostingUpdateRequest, Skill, SkillRef }

/** Id del reclutador simulado (UUID, como en el contrato real). */
export const MOCK_RECRUITER_ID = '30000000-0000-4000-8000-000000000001'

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

export const MOCK_PANEL_JOB_POSTINGS: JobPostingSummary[] = [
  {
    id: '10000000-0000-4000-8000-000000000001',
    title: 'Backend engineer',
    level: 'semi_senior',
    modality: 'remote',
    status: 'draft',
    requiredSkills: [
      {
        id: '00000000-0000-4000-8000-000000000001',
        slug: 'python',
        name: 'Python',
      },
    ],
    publishedAt: null,
  },
  {
    id: '10000000-0000-4000-8000-000000000002',
    title: 'Data analyst',
    level: 'junior',
    modality: 'onsite',
    status: 'published',
    requiredSkills: [
      {
        id: '00000000-0000-4000-8000-000000000004',
        slug: 'postgresql',
        name: 'PostgreSQL',
      },
    ],
    publishedAt: '2026-11-01T09:00:00.000Z',
  },
  {
    id: '10000000-0000-4000-8000-000000000003',
    title: 'Platform lead',
    level: 'senior',
    modality: 'hybrid',
    status: 'closed',
    requiredSkills: [
      {
        id: '00000000-0000-4000-8000-000000000005',
        slug: 'docker',
        name: 'Docker',
      },
      {
        id: '00000000-0000-4000-8000-000000000006',
        slug: 'aws',
        name: 'AWS',
      },
    ],
    publishedAt: '2026-09-15T09:00:00.000Z',
  },
]

function skillRef(slug: string): SkillRef {
  const skill = MOCK_SKILLS.find((item) => item.slug === slug)

  if (!skill) {
    throw new Error(`Falta la habilidad ${slug} en el mock`)
  }

  return { id: skill.id, slug: skill.slug, name: skill.name }
}

export const MOCK_JOB_POSTING_DETAILS: JobPostingDetail[] = [
  {
    id: '10000000-0000-4000-8000-000000000001',
    title: 'Backend engineer',
    description:
      'Buscamos una persona para construir servicios con Python y PostgreSQL.',
    level: 'semi_senior',
    modality: 'remote',
    location: null,
    status: 'draft',
    requirements: [{ skill: skillRef('python'), kind: 'required' }],
    createdAt: '2026-11-10T09:00:00.000Z',
    updatedAt: '2026-11-10T09:00:00.000Z',
    publishedAt: null,
    closedAt: null,
  },
  {
    id: '10000000-0000-4000-8000-000000000002',
    title: 'Data analyst',
    description:
      'Buscamos una persona analítica para construir informes con PostgreSQL.',
    level: 'junior',
    modality: 'onsite',
    location: 'Madrid',
    status: 'published',
    requirements: [
      { skill: skillRef('postgresql'), kind: 'required' },
      { skill: skillRef('docker'), kind: 'preferred' },
    ],
    createdAt: '2026-10-20T09:00:00.000Z',
    updatedAt: '2026-11-01T09:00:00.000Z',
    publishedAt: '2026-11-01T09:00:00.000Z',
    closedAt: null,
  },
  {
    id: '10000000-0000-4000-8000-000000000003',
    title: 'Platform lead',
    description:
      'Lidera la plataforma sobre Docker y AWS para el equipo de producto.',
    level: 'senior',
    modality: 'hybrid',
    location: 'Barcelona',
    status: 'closed',
    requirements: [
      { skill: skillRef('docker'), kind: 'required' },
      { skill: skillRef('aws'), kind: 'required' },
    ],
    createdAt: '2026-09-01T09:00:00.000Z',
    updatedAt: '2026-09-15T09:00:00.000Z',
    publishedAt: '2026-09-15T09:00:00.000Z',
    closedAt: '2026-10-01T09:00:00.000Z',
  },
]

let revokedTokens = new Set<string>()
let panelJobPostings: JobPostingSummary[] = [...MOCK_PANEL_JOB_POSTINGS]
let jobPostingDetails: JobPostingDetail[] = MOCK_JOB_POSTING_DETAILS.map((detail) => ({
  ...detail,
  requirements: detail.requirements.map((requirement) => ({ ...requirement })),
}))

export function isMockTokenValid(token: string | null): boolean {
  return token === MOCK_TOKEN && !revokedTokens.has(token)
}

export function revokeMockToken(token: string): void {
  revokedTokens.add(token)
}

export function resetMockAuthState(): void {
  revokedTokens = new Set<string>()
}

export function getMockPanelJobPostings(): JobPostingSummary[] {
  return panelJobPostings
}

export function addMockPanelJobPosting(posting: JobPostingSummary): void {
  panelJobPostings = [posting, ...panelJobPostings]
}

export function getMockJobPostingDetail(
  jobPostingId: string,
): JobPostingDetail | undefined {
  return jobPostingDetails.find((detail) => detail.id === jobPostingId)
}

export function addMockJobPostingDetail(detail: JobPostingDetail): void {
  jobPostingDetails = [detail, ...jobPostingDetails]
}

export function summaryFromDetail(detail: JobPostingDetail): JobPostingSummary {
  return {
    id: detail.id,
    title: detail.title,
    level: detail.level,
    modality: detail.modality,
    location: detail.location,
    status: detail.status,
    updatedAt: detail.updatedAt,
    requiredSkills: detail.requirements
      .filter((requirement) => requirement.kind === 'required')
      .map((requirement) => requirement.skill),
    publishedAt: detail.publishedAt,
  }
}

export function updateMockJobPosting(
  jobPostingId: string,
  patch: JobPostingUpdateRequest,
): JobPostingDetail | undefined {
  const current = getMockJobPostingDetail(jobPostingId)

  if (!current) {
    return undefined
  }

  const requirements =
    patch.requirements === undefined
      ? current.requirements
      : patch.requirements.flatMap((requirement) => {
          const skill = MOCK_SKILLS.find((item) => item.id === requirement.skillId)

          if (!skill) {
            return []
          }

          return [
            {
              skill: { id: skill.id, slug: skill.slug, name: skill.name },
              kind: requirement.kind,
            },
          ]
        })

  const updated: JobPostingDetail = {
    ...current,
    title: patch.title ?? current.title,
    description: patch.description ?? current.description,
    level: patch.level ?? current.level,
    modality: patch.modality ?? current.modality,
    location: patch.location === undefined ? current.location : patch.location,
    requirements,
    updatedAt: new Date().toISOString(),
  }

  jobPostingDetails = jobPostingDetails.map((detail) =>
    detail.id === jobPostingId ? updated : detail,
  )
  panelJobPostings = panelJobPostings.map((posting) =>
    posting.id === jobPostingId ? summaryFromDetail(updated) : posting,
  )

  return updated
}

export function resetMockPanelJobPostings(): void {
  panelJobPostings = [...MOCK_PANEL_JOB_POSTINGS]
  jobPostingDetails = MOCK_JOB_POSTING_DETAILS.map((detail) => ({
    ...detail,
    requirements: detail.requirements.map((requirement) => ({ ...requirement })),
  }))
}

function replaceMockJobPosting(updated: JobPostingDetail): void {
  jobPostingDetails = jobPostingDetails.map((detail) =>
    detail.id === updated.id ? updated : detail,
  )
  panelJobPostings = panelJobPostings.map((posting) =>
    posting.id === updated.id ? summaryFromDetail(updated) : posting,
  )
}

/** Aplica `draft` → `published` o `published` → `closed`; sin vuelta atrás. */
export function transitionMockJobPosting(
  jobPostingId: string,
  target: 'published' | 'closed',
): JobPostingDetail | 'not_found' | 'conflict' {
  const current = getMockJobPostingDetail(jobPostingId)

  if (!current) {
    return 'not_found'
  }

  const expected = target === 'published' ? 'draft' : 'published'

  if (current.status !== expected) {
    return 'conflict'
  }

  const now = new Date().toISOString()
  const updated: JobPostingDetail = {
    ...current,
    status: target,
    updatedAt: now,
    publishedAt: target === 'published' ? now : current.publishedAt,
    closedAt: target === 'closed' ? now : current.closedAt,
  }

  replaceMockJobPosting(updated)
  return updated
}

/** Solo se pueden eliminar borradores (CA-04-04). */
export function deleteMockJobPosting(
  jobPostingId: string,
): 'deleted' | 'not_found' | 'conflict' {
  const current = getMockJobPostingDetail(jobPostingId)

  if (!current) {
    return 'not_found'
  }

  if (current.status !== 'draft') {
    return 'conflict'
  }

  jobPostingDetails = jobPostingDetails.filter((detail) => detail.id !== jobPostingId)
  panelJobPostings = panelJobPostings.filter((posting) => posting.id !== jobPostingId)
  return 'deleted'
}

export interface MockPublicQuery {
  page: number
  pageSize: number
  level?: string | null
  /** Slug de la habilidad, como el parámetro `skill` del contrato. */
  skill?: string | null
}

/**
 * Landing: solo `published`, por `publishedAt` DESC e `id` DESC. El filtro de
 * habilidad mira obligatorios y deseables (CA-05-07).
 */
export function getMockPublicJobPostings({ page, pageSize, level, skill }: MockPublicQuery) {
  const matching = jobPostingDetails
    .filter((detail) => detail.status === 'published')
    .filter((detail) => !level || detail.level === level)
    .filter(
      (detail) =>
        !skill ||
        detail.requirements.some((requirement) => requirement.skill.slug === skill),
    )
    .sort(
      (a, b) =>
        (b.publishedAt ?? '').localeCompare(a.publishedAt ?? '') || b.id.localeCompare(a.id),
    )
  const start = (page - 1) * pageSize

  return {
    items: matching.slice(start, start + pageSize).map(summaryFromDetail),
    page,
    pageSize,
    total: matching.length,
  }
}

export interface MockDatabase {
  panelJobPostings: JobPostingSummary[]
  jobPostingDetails: JobPostingDetail[]
}

/** Copia de las vacantes simuladas, para guardarla entre recargas en desarrollo. */
export function exportMockDatabase(): MockDatabase {
  return structuredClone({ panelJobPostings, jobPostingDetails })
}

/** Restaura una copia; si no tiene la forma esperada, no toca nada. */
export function importMockDatabase(snapshot: unknown): boolean {
  if (typeof snapshot !== 'object' || snapshot === null) return false

  const candidate = snapshot as Partial<Record<keyof MockDatabase, unknown>>
  if (!Array.isArray(candidate.panelJobPostings) || !Array.isArray(candidate.jobPostingDetails)) {
    return false
  }

  panelJobPostings = structuredClone(candidate.panelJobPostings as JobPostingSummary[])
  jobPostingDetails = structuredClone(candidate.jobPostingDetails as JobPostingDetail[])
  return true
}
