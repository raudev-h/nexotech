import type {
  ApplicationStage,
  CandidateVisibleStage,
  JobPostingDetail,
  PreferredLanguage,
  RejectionReason,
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
  /** Opcional: una copia guardada antes de 002 no la tiene. */
  applications?: MockApplication[]
}

/** Copia de las vacantes simuladas, para guardarla entre recargas en desarrollo. */
export function exportMockDatabase(): MockDatabase {
  return structuredClone({ panelJobPostings, jobPostingDetails, applications })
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
  if (Array.isArray(candidate.applications)) {
    applications = structuredClone(candidate.applications as MockApplication[])
  }
  return true
}

// ---------------------------------------------------------------------------
// 002 · Postulaciones (contrato simulado, D-FE-33)
// ---------------------------------------------------------------------------

export const MOCK_DRAFT_JOB_OPENING_ID = '10000000-0000-4000-8000-000000000001'
export const MOCK_PUBLISHED_JOB_OPENING_ID = '10000000-0000-4000-8000-000000000002'
export const MOCK_CLOSED_JOB_OPENING_ID = '10000000-0000-4000-8000-000000000003'

/**
 * Usuarios de GitHub o GitLab con los que el mock simula cada resultado de la
 * comprobación externa. Cualquier otro usuario existe y es personal.
 */
export const MOCK_CODE_HOST_USERNAMES = {
  userNotFound: 'no-such-user',
  organization: 'nexotech-org',
  unavailable: 'host-down',
} as const

/** Postulación tal como la guardaría el backend (con el token en claro, solo en el mock). */
export interface MockApplication {
  id: string
  jobOpeningId: string
  candidateName: string
  candidateEmail: string
  githubUsername: string | null
  gitlabUsername: string | null
  repoAnalysisConsent: boolean
  preferredLanguage: PreferredLanguage
  stage: ApplicationStage
  declaredSkillIds: string[]
  rejectionReasons: RejectionReason[]
  rejectionInternalNote: string | null
  createdAt: string
  updatedAt: string
  trackingToken: string
}

function skillId(slug: string): string {
  return skillRef(slug).id
}

export const MOCK_APPLICATIONS: readonly MockApplication[] = [
  {
    id: '20000000-0000-4000-8000-000000000001',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Laura Pérez',
    candidateEmail: 'laura@example.com',
    githubUsername: 'laura-dev',
    gitlabUsername: null,
    repoAnalysisConsent: true,
    preferredLanguage: 'es',
    stage: 'received',
    declaredSkillIds: [skillId('postgresql'), skillId('python')],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-18T10:00:00.000Z',
    updatedAt: '2026-11-18T10:00:00.000Z',
    trackingToken: 'mock-tracking-received-0000000000000000000000000001',
  },
  {
    id: '20000000-0000-4000-8000-000000000002',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Marco Ruiz',
    candidateEmail: 'marco@example.com',
    githubUsername: null,
    gitlabUsername: 'marco.gl',
    repoAnalysisConsent: true,
    preferredLanguage: 'en',
    stage: 'in_review',
    declaredSkillIds: [],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-17T10:00:00.000Z',
    updatedAt: '2026-11-18T12:00:00.000Z',
    trackingToken: 'mock-tracking-in-review-000000000000000000000000002',
  },
  {
    id: '20000000-0000-4000-8000-000000000003',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Sofía Gómez',
    candidateEmail: 'sofia@example.com',
    githubUsername: 'sofia-g',
    gitlabUsername: null,
    repoAnalysisConsent: true,
    preferredLanguage: 'es',
    stage: 'interview',
    declaredSkillIds: [skillId('postgresql'), skillId('docker')],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-16T10:00:00.000Z',
    updatedAt: '2026-11-19T09:00:00.000Z',
    trackingToken: 'mock-tracking-interview-000000000000000000000000003',
  },
  {
    id: '20000000-0000-4000-8000-000000000004',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Iván Torres',
    candidateEmail: 'ivan@example.com',
    githubUsername: null,
    gitlabUsername: null,
    repoAnalysisConsent: false,
    preferredLanguage: 'es',
    stage: 'rejected',
    declaredSkillIds: [skillId('javascript')],
    rejectionReasons: ['missing_required_skills'],
    rejectionInternalNote: 'No declara PostgreSQL.',
    createdAt: '2026-11-15T10:00:00.000Z',
    updatedAt: '2026-11-17T10:00:00.000Z',
    trackingToken: 'mock-tracking-rejected-0000000000000000000000000004',
  },
  {
    id: '20000000-0000-4000-8000-000000000005',
    jobOpeningId: MOCK_CLOSED_JOB_OPENING_ID,
    candidateName: 'Elena Martín',
    candidateEmail: 'elena@example.com',
    githubUsername: 'elena-m',
    gitlabUsername: 'elena.m',
    repoAnalysisConsent: true,
    preferredLanguage: 'en',
    stage: 'offer',
    declaredSkillIds: [skillId('docker'), skillId('aws')],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-09-20T10:00:00.000Z',
    updatedAt: '2026-10-05T10:00:00.000Z',
    trackingToken: 'mock-tracking-offer-0000000000000000000000000000005',
  },
]

let applications: MockApplication[] = structuredClone([...MOCK_APPLICATIONS])

export function resetMockApplications(): void {
  applications = structuredClone([...MOCK_APPLICATIONS])
}

/** Postulaciones de una vacante con el orden del backend: `created_at` DESC, `id` DESC (P-08). */
export function getMockApplicationsOf(
  jobOpeningId: string,
  stage?: ApplicationStage | null,
): MockApplication[] {
  return applications
    .filter((item) => item.jobOpeningId === jobOpeningId)
    .filter((item) => !stage || item.stage === stage)
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt) || b.id.localeCompare(a.id))
}

export function getMockApplication(applicationId: string): MockApplication | undefined {
  return applications.find((item) => item.id === applicationId)
}

export function findMockApplicationByToken(token: string): MockApplication | undefined {
  return token === '' ? undefined : applications.find((item) => item.trackingToken === token)
}

export function mockEmailExists(jobOpeningId: string, email: string): boolean {
  const normalized = email.trim().toLowerCase()
  return applications.some(
    (item) => item.jobOpeningId === jobOpeningId && item.candidateEmail === normalized,
  )
}

export function addMockApplication(application: MockApplication): void {
  applications = [application, ...applications]
}

function replaceMockApplication(updated: MockApplication): MockApplication {
  applications = applications.map((item) => (item.id === updated.id ? updated : item))
  return updated
}

const ACTIVE_STAGE_ORDER: readonly ApplicationStage[] = [
  'received',
  'in_review',
  'interview',
  'offer',
]

/** Solo hacia delante y nunca desde `rejected` (plan backend §7.4). */
export function advanceMockApplication(
  applicationId: string,
  stage: ApplicationStage,
): MockApplication | 'not_found' | 'conflict' {
  const current = getMockApplication(applicationId)
  if (!current) return 'not_found'

  const from = ACTIVE_STAGE_ORDER.indexOf(current.stage)
  const to = ACTIVE_STAGE_ORDER.indexOf(stage)
  if (from === -1 || to <= from) return 'conflict'

  return replaceMockApplication({ ...current, stage, updatedAt: new Date().toISOString() })
}

export function rejectMockApplication(
  applicationId: string,
  reasons: RejectionReason[],
  internalNote: string | null,
): MockApplication | 'not_found' | 'conflict' {
  const current = getMockApplication(applicationId)
  if (!current) return 'not_found'
  if (current.stage === 'rejected') return 'conflict'

  return replaceMockApplication({
    ...current,
    stage: 'rejected',
    rejectionReasons: reasons,
    rejectionInternalNote: internalNote,
    updatedAt: new Date().toISOString(),
  })
}

/**
 * Etapa que ve el candidato (spec §8.1, H-05). En 002 no se publica
 * retroalimentación, así que un descarte se sigue viendo como `in_review`.
 */
export function mockCandidateVisibleStage(stage: ApplicationStage): CandidateVisibleStage {
  return stage === 'received' ? 'received' : 'in_review'
}
