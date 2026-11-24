import type {
  AnalysisError,
  AnalysisStatus,
  ApplicationFit,
  ApplicationStage,
  FitRequirement,
  CandidateVisibleStage,
  EvidenceLevel,
  FeedbackFallbackReason,
  FeedbackSource,
  JobPostingDetail,
  OwnershipCheck,
  OwnershipCheckResult,
  OwnershipStatus,
  PreferredLanguage,
  RecruiterFeedback,
  RejectionReason,
  JobPostingSummary,
  JobPostingUpdateRequest,
  Skill,
  SkillRef,
  VerifiedProfileRecruiter,
  VerifiedProfileSkill,
} from '../../lib/api/wire'
import { ANALYSIS_STATUSES } from '../../features/verified-profile/analysisLabels'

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
    applications = structuredClone(candidate.applications as unknown[]).map(normalizeMockApplication)
  }
  return true
}

const VALID_ANALYSIS_STATUSES: readonly string[] = ANALYSIS_STATUSES

type StoredAccount = {
  provider?: string
  username?: string
  ownershipStatus?: OwnershipStatus
  ownershipVerifiedAt?: string | null
}
type StoredProfile = Partial<VerifiedProfileRecruiter> & { accounts?: StoredAccount[] }

/**
 * Copia guardada en `sessionStorage` por una versión anterior: la de 002 no
 * tiene los campos de 003/004 y la de 003 v0.3 guardaba `accounts` con
 * `provider`. Sin normalizar, el listado recibe `analysis_status` vacío y la
 * pantalla se cae al pintar el estado. Se completan como lo haría el backend.
 */
function normalizeMockApplication(raw: unknown): MockApplication {
  const stored = raw as Partial<MockApplication> & { verifiedProfile?: StoredProfile }
  const github = stored.githubUsername ?? null
  const analysisStatus =
    stored.analysisStatus && VALID_ANALYSIS_STATUSES.includes(stored.analysisStatus)
      ? stored.analysisStatus
      : github && stored.repoAnalysisConsent
        ? 'pending'
        : 'not_applicable'

  return {
    ...(stored as MockApplication),
    githubUsername: github,
    ownershipChallengeCode:
      stored.ownershipChallengeCode !== undefined
        ? stored.ownershipChallengeCode
        : github
          ? syntheticChallengeCode()
          : null,
    analysisStatus,
    analysisError: stored.analysisError ?? null,
    analysisFinishedAt: stored.analysisFinishedAt ?? null,
    verifiedProfile: normalizeStoredProfile(stored.verifiedProfile, github),
    fit: stored.fit ?? null,
    // Como la migración de la 005: los descartes anteriores toman `updated_at`.
    rejectedAt:
      stored.rejectedAt !== undefined
        ? stored.rejectedAt
        : stored.stage === 'rejected'
          ? (stored.updatedAt ?? null)
          : null,
    feedback: stored.feedback ?? null,
  }
}

function normalizeStoredProfile(
  profile: StoredProfile | undefined,
  github: string | null,
): VerifiedProfileRecruiter {
  let account: VerifiedProfileRecruiter['account'] = null
  if (profile && 'account' in profile) {
    account = profile.account ?? null
  } else if (Array.isArray(profile?.accounts)) {
    const old = profile.accounts.find((item) => (item.provider ?? 'github') === 'github')
    account = old?.username
      ? profileAccount(old.username, old.ownershipStatus, old.ownershipVerifiedAt ?? null)
      : null
  } else if (github) {
    account = profileAccount(github)
  }

  return {
    account,
    detectedSkills: (profile?.detectedSkills ?? []).map((detected) => ({
      ...detected,
      evidence: (detected.evidence ?? [])
        .filter((item) => !item.repositoryUrl.startsWith('https://gitlab.com/'))
        .map(({ repositoryFullName, repositoryUrl, filePath, evidenceUrl }) => ({
          repositoryFullName,
          repositoryUrl,
          filePath,
          evidenceUrl,
        })),
    })),
    declaredOnlySkills: profile?.declaredOnlySkills ?? [],
  }
}

// ---------------------------------------------------------------------------
// 002 · Postulaciones (alineadas con el backend real, T-FE-27.04)
// ---------------------------------------------------------------------------

export const MOCK_DRAFT_JOB_OPENING_ID = '10000000-0000-4000-8000-000000000001'
export const MOCK_PUBLISHED_JOB_OPENING_ID = '10000000-0000-4000-8000-000000000002'
export const MOCK_CLOSED_JOB_OPENING_ID = '10000000-0000-4000-8000-000000000003'

/**
 * Usuarios de GitHub con los que el mock simula cada resultado de la
 * comprobación externa. Cualquier otro usuario existe y es personal.
 */
export const MOCK_CODE_HOST_USERNAMES = {
  /** El mock simula que la bio contiene el código de verificación. */
  verified: 'verified-dev',
  userNotFound: 'no-such-user',
  organization: 'nexotech-org',
  unavailable: 'host-down',
} as const

/** Comprobaciones que llaman al proveedor por postulación y ventana (spec §8.2). */
export const MOCK_OWNERSHIP_CHECK_LIMIT = 5

/** Postulación tal como la guardaría el backend (con el token en claro, solo en el mock). */
export interface MockApplication {
  id: string
  jobOpeningId: string
  candidateName: string
  candidateEmail: string
  githubUsername: string | null
  repoAnalysisConsent: boolean
  preferredLanguage: PreferredLanguage
  stage: ApplicationStage
  declaredSkillIds: string[]
  rejectionReasons: RejectionReason[]
  rejectionInternalNote: string | null
  createdAt: string
  updatedAt: string
  trackingToken: string
  ownershipChallengeCode: string | null
  analysisStatus: AnalysisStatus
  analysisError: AnalysisError | null
  analysisFinishedAt: string | null
  verifiedProfile: VerifiedProfileRecruiter
  /**
   * Encaje ya calculado, como lo guarda la caché del backend (spec 004 §7.2). El
   * mock no reproduce `calculate_fit`: lo fija cada postulación. `null` = sin calcular.
   */
  fit: ApplicationFit | null
  /** F6 · lo fija `/reject` (spec 005 §6). `null` en un descarte anterior a la 005. */
  rejectedAt: string | null
  /** F6 · bloque de retroalimentación; `null` si nunca se generó. */
  feedback: RecruiterFeedback | null
}

function skillId(slug: string): string {
  return skillRef(slug).id
}

function profileSkill(slug: string): VerifiedProfileSkill {
  const skill = MOCK_SKILLS.find((item) => item.slug === slug)
  if (!skill) throw new Error(`Falta la habilidad ${slug} en el mock`)
  return { slug: skill.slug, name: skill.name, category: skill.category }
}

function profileEvidence(
  provider: CodeHostProvider,
  repositoryFullName: string,
  filePath: string,
) {
  const repositoryUrl = `https://github.com/${repositoryFullName}`
  return {
    repositoryFullName,
    repositoryUrl,
    filePath,
    evidenceUrl: `${repositoryUrl}/blob/main/${filePath}`,
  }
}

/** La cuenta de GitHub: desde la spec 003 v0.4 hay como mucho una. */
function profileAccount(
  username: string,
  ownershipStatus: OwnershipStatus = 'not_verified',
  ownershipVerifiedAt: string | null = null,
) {
  return { username, ownershipStatus, ownershipVerifiedAt }
}

function emptyProfile(
  account: VerifiedProfileRecruiter['account'] = null,
): VerifiedProfileRecruiter {
  return { account, detectedSkills: [], declaredOnlySkills: [] }
}

function detectedSkill(
  slug: string,
  evidenceLevel: EvidenceLevel,
  verifiedEvidenceLevel: EvidenceLevel,
  repositoryCount: number,
  lastActivityAt: string | null,
  evidence: VerifiedProfileRecruiter['detectedSkills'][number]['evidence'],
): VerifiedProfileRecruiter['detectedSkills'][number] {
  return {
    skill: profileSkill(slug),
    evidenceLevel,
    verifiedEvidenceLevel,
    repositoryCount,
    lastActivityAt,
    evidence,
  }
}

function fitRequirement(
  slug: string,
  requirementType: FitRequirement['requirementType'],
  status: FitRequirement['status'],
  extra: Partial<FitRequirement> = {},
): FitRequirement {
  return {
    skill: profileSkill(slug),
    requirementType,
    status,
    repositoryCount: 0,
    lastActivityAt: null,
    evidenceCount: 0,
    unverifiedEvidenceCount: 0,
    evidence: [],
    ...extra,
  }
}

/**
 * Encaje con la vacante "Data analyst": PostgreSQL obligatorio (peso 3) y
 * Docker deseable (peso 1), máximo 4 (spec 004 §7.1). Puntuaciones fijadas a mano.
 */
function dataAnalystFit(
  score: number,
  computedAt: string,
  postgresql: FitRequirement,
  docker: FitRequirement,
): ApplicationFit {
  const covered = (item: FitRequirement) => item.status === 'met' || item.status === 'partial'
  return {
    score,
    coversAllRequiredSkills: covered(postgresql),
    computedAt,
    required: { covered: covered(postgresql) ? 1 : 0, total: 1 },
    preferred: { covered: covered(docker) ? 1 : 0, total: 1 },
    requirements: [postgresql, docker],
  }
}

// F6 · textos fijos del borrador simulado (T-FE-116); el resto de F6 va al final.
/** Borrador fijo "del LLM", en el idioma preferido del candidato. */
export const MOCK_FEEDBACK_DRAFT_TEXT: Record<PreferredLanguage, string> = {
  es: [
    'Hola:',
    '',
    'Gracias por tu interés en la vacante y por el tiempo que has dedicado a postularte. Esta vez hemos seguido adelante con otras candidaturas.',
    '',
    'Lo que más destaca de tu perfil: tu experiencia con Python se ve en tus repositorios.',
    'Lo que te recomendamos reforzar: PostgreSQL, que la vacante pide como obligatorio.',
    '',
    'Un buen punto de partida: https://www.postgresql.org/docs/current/tutorial.html',
    '',
    'Te deseamos mucha suerte en tus próximos pasos.',
  ].join('\n'),
  en: [
    'Hi,',
    '',
    'Thank you for your interest in the role and for the time you spent applying. This time we have moved forward with other candidates.',
    '',
    'What stands out in your profile: your Python experience shows in your repositories.',
    'What we suggest strengthening: PostgreSQL, which the role lists as required.',
    '',
    'A good place to start: https://www.postgresql.org/docs/current/tutorial.html',
    '',
    'We wish you the best of luck in your next steps.',
  ].join('\n'),
}

/** Borrador fijo de la plantilla de reserva (RF-F6-02.14). */
export const MOCK_FEEDBACK_TEMPLATE_TEXT: Record<PreferredLanguage, string> = {
  es: [
    'Hola:',
    '',
    'Gracias por postularte. En esta ocasión no seguimos adelante con tu candidatura.',
    '',
    'Requisitos de la vacante que te recomendamos reforzar: PostgreSQL.',
    '',
    'Te animamos a seguir practicando y a volver a postularte.',
  ].join('\n'),
  en: [
    'Hi,',
    '',
    'Thank you for applying. On this occasion we will not move forward with your application.',
    '',
    'Requirements of the role we suggest strengthening: PostgreSQL.',
    '',
    'We encourage you to keep practising and to apply again.',
  ].join('\n'),
}

export const MOCK_APPLICATIONS: readonly MockApplication[] = [
  {
    id: '20000000-0000-4000-8000-000000000001',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Laura Pérez',
    candidateEmail: 'laura@example.com',
    githubUsername: 'laura-dev',
    repoAnalysisConsent: true,
    preferredLanguage: 'es',
    stage: 'received',
    declaredSkillIds: [skillId('postgresql'), skillId('python')],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-18T10:00:00.000Z',
    updatedAt: '2026-11-18T10:00:00.000Z',
    trackingToken: 'mock-tracking-received-0000000000000000000000000001',
    rejectedAt: null,
    feedback: null,
    ownershipChallengeCode: '7f3a-9c0d-a2',
    analysisStatus: 'completed',
    analysisError: null,
    analysisFinishedAt: '2026-11-18T10:01:00.000Z',
    verifiedProfile: {
      account: profileAccount('laura-dev'),
      detectedSkills: [
        detectedSkill('python', 'strong', 'weak', 3, '2026-10-02T12:00:00.000Z', [
          profileEvidence('laura-dev/api', 'pyproject.toml'),
          profileEvidence('laura-dev/worker', 'requirements.txt'),
        ]),
        detectedSkill('postgresql', 'weak', 'weak', 1, '2026-09-12T12:00:00.000Z', [
          profileEvidence('laura-dev/api', 'migrations/0001.sql'),
        ]),
      ],
      declaredOnlySkills: [profileSkill('docker')],
    },
    // PostgreSQL parcial (1 repo) y Docker declarada: (1,5 + 0,25) / 4.
    fit: dataAnalystFit(
      43.75,
      '2026-11-18T10:01:00.000Z',
      fitRequirement('postgresql', 'required', 'partial', {
        repositoryCount: 1,
        lastActivityAt: '2026-09-12T12:00:00.000Z',
        evidenceCount: 1,
        evidence: [profileEvidence('laura-dev/api', 'migrations/0001.sql')],
      }),
      fitRequirement('docker', 'preferred', 'declared'),
    ),
  },
  {
    id: '20000000-0000-4000-8000-000000000002',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Marco Ruiz',
    candidateEmail: 'marco@example.com',
    githubUsername: 'marco-dev',
    repoAnalysisConsent: true,
    preferredLanguage: 'en',
    stage: 'in_review',
    declaredSkillIds: [],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-17T10:00:00.000Z',
    updatedAt: '2026-11-18T12:00:00.000Z',
    trackingToken: 'mock-tracking-in-review-000000000000000000000000002',
    rejectedAt: null,
    feedback: null,
    ownershipChallengeCode: '1b2c-3d4e-5f',
    analysisStatus: 'running',
    analysisError: null,
    analysisFinishedAt: null,
    verifiedProfile: emptyProfile([profileAccount('github', 'marco-dev')]),
    // Análisis en curso y nada declarado: 0 provisional (marca de §10.1).
    fit: dataAnalystFit(
      0,
      '2026-11-17T10:00:00.000Z',
      fitRequirement('postgresql', 'required', 'no_evidence'),
      fitRequirement('docker', 'preferred', 'no_evidence'),
    ),
  },
  {
    id: '20000000-0000-4000-8000-000000000003',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Sofía Gómez',
    candidateEmail: 'sofia@example.com',
    githubUsername: 'sofia-g',
    repoAnalysisConsent: true,
    preferredLanguage: 'es',
    stage: 'interview',
    declaredSkillIds: [skillId('postgresql'), skillId('docker')],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-11-16T10:00:00.000Z',
    updatedAt: '2026-11-19T09:00:00.000Z',
    trackingToken: 'mock-tracking-interview-000000000000000000000000003',
    rejectedAt: null,
    feedback: null,
    ownershipChallengeCode: 'a1b2-c3d4-e5',
    analysisStatus: 'completed',
    analysisError: null,
    analysisFinishedAt: '2026-11-16T10:01:30.000Z',
    verifiedProfile: {
      account: profileAccount('sofia-g'),
      detectedSkills: [
        detectedSkill('react', 'strong', 'strong', 4, '2026-11-01T12:00:00.000Z', [
          profileEvidence('sofia-g/dashboard', 'package.json'),
          profileEvidence('sofia-g/landing', 'src/App.tsx'),
        ]),
        detectedSkill('javascript', 'weak', 'weak', 1, '2026-08-20T12:00:00.000Z', [
          profileEvidence('sofia-g/landing', 'src/main.tsx'),
        ]),
      ],
      declaredOnlySkills: [profileSkill('docker')],
    },
    // Las dos declaradas, sin código que las pruebe: (0,75 + 0,25) / 4.
    fit: dataAnalystFit(
      25,
      '2026-11-16T10:01:30.000Z',
      fitRequirement('postgresql', 'required', 'declared'),
      fitRequirement('docker', 'preferred', 'declared'),
    ),
  },
  {
    id: '20000000-0000-4000-8000-000000000004',
    jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
    candidateName: 'Iván Torres',
    candidateEmail: 'ivan@example.com',
    githubUsername: null,
    repoAnalysisConsent: false,
    preferredLanguage: 'es',
    stage: 'rejected',
    declaredSkillIds: [skillId('javascript')],
    rejectionReasons: ['missing_required_skills'],
    rejectionInternalNote: 'No declara PostgreSQL.',
    createdAt: '2026-11-15T10:00:00.000Z',
    updatedAt: '2026-11-17T10:00:00.000Z',
    trackingToken: 'mock-tracking-rejected-0000000000000000000000000004',
    // Descartado hace más de N días sin publicar: pendiente (CA-F6-05-01).
    rejectedAt: '2026-11-17T10:00:00.000Z',
    feedback: {
      text: MOCK_FEEDBACK_DRAFT_TEXT.es,
      source: 'llm',
      fallbackReason: null,
      generatedWithoutAnalysis: false,
      learningPathShortened: false,
      generatedAt: '2026-11-17T10:00:05.000Z',
      edited: false,
      publishedAt: null,
    },
    ownershipChallengeCode: null,
    analysisStatus: 'not_applicable',
    analysisError: null,
    analysisFinishedAt: null,
    verifiedProfile: {
      account: null,
      detectedSkills: [],
      declaredOnlySkills: [profileSkill('javascript')],
    },
    fit: dataAnalystFit(
      0,
      '2026-11-15T10:00:00.000Z',
      fitRequirement('postgresql', 'required', 'no_evidence'),
      fitRequirement('docker', 'preferred', 'no_evidence'),
    ),
  },
  {
    id: '20000000-0000-4000-8000-000000000005',
    jobOpeningId: MOCK_CLOSED_JOB_OPENING_ID,
    candidateName: 'Elena Martín',
    candidateEmail: 'elena@example.com',
    githubUsername: 'elena-m',
    repoAnalysisConsent: true,
    preferredLanguage: 'en',
    stage: 'offer',
    declaredSkillIds: [skillId('docker'), skillId('aws')],
    rejectionReasons: [],
    rejectionInternalNote: null,
    createdAt: '2026-09-20T10:00:00.000Z',
    updatedAt: '2026-10-05T10:00:00.000Z',
    trackingToken: 'mock-tracking-offer-0000000000000000000000000000005',
    rejectedAt: null,
    feedback: null,
    ownershipChallengeCode: 'ffee-0011-22',
    analysisStatus: 'failed',
    analysisError: 'rate_limited',
    analysisFinishedAt: '2026-09-20T10:02:00.000Z',
    verifiedProfile: emptyProfile([profileAccount('github', 'elena-m')]),
    // Sin calcular (CA-F3-02-05): el listado la pone al final con best_fit.
    fit: null,
  },
]

let applications: MockApplication[] = structuredClone([...MOCK_APPLICATIONS])

/**
 * Comprobaciones que han llamado al proveedor en la ventana simulada. En el
 * mock no corre el reloj de 10 minutos: se vacía con `resetMockApplications`.
 */
let ownershipChecksUsed = new Map<string, number>()

export function resetMockApplications(): void {
  applications = structuredClone([...MOCK_APPLICATIONS])
  ownershipChecksUsed = new Map<string, number>()
  analysisStartedAt = new Map<string, number>()
  resetMockFeedbackScenario()
}

/** Postulaciones de una vacante con el orden del backend: `created_at` DESC, `id` DESC (P-08). */
export type MockApplicationSort = 'newest' | 'best_fit'

export interface MockApplicationQuery {
  stage?: ApplicationStage | null
  sort?: MockApplicationSort
  onlyCoveringRequiredSkills?: boolean
}

function byNewest(a: MockApplication, b: MockApplication): number {
  return b.createdAt.localeCompare(a.createdAt) || b.id.localeCompare(a.id)
}

/** `fit_score DESC NULLS LAST`, luego `created_at DESC` e `id DESC` (spec 004 §8.1). */
function byBestFit(a: MockApplication, b: MockApplication): number {
  const scoreA = a.fit?.score ?? null
  const scoreB = b.fit?.score ?? null
  if (scoreA !== scoreB) {
    if (scoreA === null) return 1
    if (scoreB === null) return -1
    return scoreB - scoreA
  }
  return byNewest(a, b)
}

/**
 * Postulaciones de una vacante con el orden y los filtros del backend. Sin
 * `sort`, `newest`, como la API (spec 004 §8.1). Con la casilla, las que no
 * cubren o están sin calcular quedan fuera (M-69).
 */
export function getMockApplicationsOf(
  jobOpeningId: string,
  query: ApplicationStage | null | MockApplicationQuery = {},
): MockApplication[] {
  const { stage = null, sort = 'newest', onlyCoveringRequiredSkills = false } =
    typeof query === 'object' && query !== null ? query : { stage: query }
  advanceMockAnalyses()
  return applications
    .filter((item) => item.jobOpeningId === jobOpeningId)
    .filter((item) => !stage || item.stage === stage)
    .filter((item) => !onlyCoveringRequiredSkills || item.fit?.coversAllRequiredSkills === true)
    .sort(sort === 'best_fit' ? byBestFit : byNewest)
}

export function getMockApplication(applicationId: string): MockApplication | undefined {
  advanceMockAnalyses()
  return applications.find((item) => item.id === applicationId)
}

export function findMockApplicationByToken(token: string): MockApplication | undefined {
  advanceMockAnalyses()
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
  if (isInProgress(application)) analysisStartedAt.set(application.id, Date.now())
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

  // F6 · el descarte genera ya el borrador (RF-F6-02.1); si falla todo queda
  // el bloque con `text: null` (RF-F6-02.10).
  const now = new Date().toISOString()
  return replaceMockApplication({
    ...current,
    stage: 'rejected',
    rejectionReasons: reasons,
    rejectionInternalNote: internalNote,
    updatedAt: now,
    rejectedAt: now,
    feedback: generatedFeedback(current, now) ?? emptyFeedback(),
  })
}

/** Código de 10 caracteres hex en grupos, como el que genera la base (spec §8.1). */
export function syntheticChallengeCode(): string {
  const hex = crypto.randomUUID().replaceAll('-', '').slice(0, 10)
  return `${hex.slice(0, 4)}-${hex.slice(4, 8)}-${hex.slice(8, 10)}`
}

function ownershipResult(username: string): OwnershipCheckResult {
  switch (username) {
    case MOCK_CODE_HOST_USERNAMES.verified:
      return 'verified'
    case MOCK_CODE_HOST_USERNAMES.userNotFound:
      return 'user_not_found'
    case MOCK_CODE_HOST_USERNAMES.unavailable:
      return 'unavailable'
    default:
      return 'code_not_found'
  }
}

export type MockOwnershipOutcome =
  /** `check` es `null` si la cuenta ya estaba verificada y no se llamó a GitHub. */
  | { status: 'ok'; check: OwnershipCheck | null }
  | { status: 'no_accounts' }
  | { status: 'rate_limited' }
  | { status: 'unavailable' }

/**
 * Simula `POST /tracking/ownership-verification` (spec §8.2): primero el
 * límite, después una llamada a GitHub si la cuenta no está verificada. El
 * resultado se decide por el usuario.
 */
export function verifyMockOwnership(application: MockApplication): MockOwnershipOutcome {
  const account = application.verifiedProfile.account
  if (!account) {
    return { status: 'no_accounts' }
  }
  if (account.ownershipStatus === 'verified') {
    return { status: 'ok', check: null }
  }

  const used = ownershipChecksUsed.get(application.id) ?? 0
  if (used + 1 > MOCK_OWNERSHIP_CHECK_LIMIT) {
    return { status: 'rate_limited' }
  }
  ownershipChecksUsed.set(application.id, used + 1)

  const check: OwnershipCheck = { result: ownershipResult(account.username) }
  if (check.result === 'unavailable') {
    return { status: 'unavailable' }
  }

  if (check.result === 'verified') {
    const now = new Date().toISOString()
    replaceMockApplication({
      ...application,
      updatedAt: now,
      verifiedProfile: {
        ...application.verifiedProfile,
        account: { ...account, ownershipStatus: 'verified', ownershipVerifiedAt: now },
      },
    })
  }

  return { status: 'ok', check }
}

/** Solo un análisis `failed` se relanza (spec §6.4); el resto da `409`. */
export function relaunchMockAnalysis(
  applicationId: string,
): MockApplication | 'not_found' | 'conflict' {
  const current = getMockApplication(applicationId)
  if (!current) return 'not_found'
  if (current.analysisStatus !== 'failed') return 'conflict'

  analysisStartedAt.set(applicationId, Date.now())
  return replaceMockApplication({
    ...current,
    analysisStatus: 'running',
    analysisError: null,
    analysisFinishedAt: null,
    updatedAt: new Date().toISOString(),
  })
}

/**
 * Etapa que ve el candidato (spec 002 §8.1, H-05). Un descarte solo se ve
 * como `rejected` cuando su retroalimentación está publicada (RF-F6-04.3).
 */
export function mockCandidateVisibleStage(
  application: Pick<MockApplication, 'stage' | 'feedback'>,
): CandidateVisibleStage {
  if (application.stage === 'received') return 'received'
  if (application.stage === 'rejected' && application.feedback?.publishedAt) return 'rejected'
  return 'in_review'
}

// ---------------------------------------------------------------------------
// 003 · Simulación del worker de análisis (T-FE-56). Sin backend nadie termina
// un análisis: aquí se completa con un perfil sintético. En los tests está
// apagada y se usa `completeMockAnalysis` a mano; `browser.ts` la enciende.
// ---------------------------------------------------------------------------

/** Habilidades que el análisis simulado sabe detectar, con el fichero que lo prueba. */
const DETECTABLE_SKILL_FILES: Record<string, string> = {
  python: 'pyproject.toml',
  javascript: 'src/main.js',
  react: 'package.json',
  postgresql: 'migrations/0001.sql',
  docker: 'Dockerfile',
}

const SEED_APPLICATION_IDS = new Set(MOCK_APPLICATIONS.map((item) => item.id))

let analysisSimulationMs: number | null = null
/** Cuándo empezó cada análisis de esta sesión (alta o relanzamiento). */
let analysisStartedAt = new Map<string, number>()

export function enableMockAnalysisSimulation(delayMs: number): void {
  analysisSimulationMs = delayMs
}

export function disableMockAnalysisSimulation(): void {
  analysisSimulationMs = null
}

function isInProgress(application: MockApplication): boolean {
  return application.analysisStatus === 'pending' || application.analysisStatus === 'running'
}

/**
 * Termina un análisis `pending`/`running` como lo haría el worker: detecta
 * las declaradas que sabe reconocer (o Python si no hay ninguna), con una
 * prueba de la cuenta. El nivel verificado es fuerte solo si la cuenta está
 * verificada (spec §6, CA-F1-03-04).
 */
export function completeMockAnalysis(applicationId: string): MockApplication | undefined {
  const current = getMockApplication(applicationId)
  if (!current || !isInProgress(current)) return undefined

  const account = current.verifiedProfile.account
  const declared = current.declaredSkillIds
    .map((id) => MOCK_SKILLS.find((skill) => skill.id === id))
    .filter((skill): skill is Skill => skill !== undefined)
  const detectable = declared.filter((skill) => skill.slug in DETECTABLE_SKILL_FILES)
  const detectedSlugs = detectable.length > 0 ? detectable.map((skill) => skill.slug) : ['python']
  const verified = account?.ownershipStatus === 'verified'
  const now = new Date().toISOString()

  analysisStartedAt.delete(applicationId)
  return replaceMockApplication({
    ...current,
    analysisStatus: 'completed',
    analysisError: null,
    analysisFinishedAt: now,
    updatedAt: now,
    verifiedProfile: {
      account,
      detectedSkills: detectedSlugs.map((slug) =>
        detectedSkill(
          slug,
          'strong',
          verified ? 'strong' : 'weak',
          account ? 1 : 0,
          now,
          account
            ? [profileEvidence(`${account.username}/portfolio`, DETECTABLE_SKILL_FILES[slug])]
            : [],
        ),
      ),
      declaredOnlySkills: declared
        .filter((skill) => !detectedSlugs.includes(skill.slug))
        .map((skill) => profileSkill(skill.slug)),
    },
  })
}

/**
 * Con la simulación encendida, termina los análisis de esta sesión que llevan
 * en curso al menos el retraso. Un `running` de los datos de ejemplo no se
 * toca salvo que se relance (así se sigue viendo el aviso de los 2 minutos).
 */
export function advanceMockAnalyses(now: number = Date.now()): void {
  if (analysisSimulationMs === null) return

  for (const application of applications) {
    if (!isInProgress(application)) continue
    const startedAt = analysisStartedAt.get(application.id)
    if (startedAt === undefined) {
      // Un `running` de ejemplo no se toca; uno relanzado sí está en el mapa.
      // Tras recargar el navegador el mapa se pierde: el reloj vuelve a empezar.
      if (!SEED_APPLICATION_IDS.has(application.id)) analysisStartedAt.set(application.id, now)
    } else if (now - startedAt >= analysisSimulationMs) {
      completeMockAnalysis(application.id)
    }
  }
}

// ---------------------------------------------------------------------------
// 005 · Retroalimentación al candidato descartado (T-FE-116 a T-FE-118)
//
// El mock no llama a ningún LLM: el borrador es un texto fijo y los
// interruptores de escenario deciden su origen, sus avisos, el fallo total y
// el retraso. Reglas de `409`/`422` de la spec 005 §10.
// ---------------------------------------------------------------------------

/** N de "pendiente de publicar" (spec 005 §5, CA-F6-05-01). */
export const MOCK_FEEDBACK_OVERDUE_DAYS = 3

const DAY_MS = 24 * 60 * 60 * 1000

export interface MockFeedbackScenario {
  /** Origen del borrador generado. */
  source: FeedbackSource
  /** Motivo de la plantilla; solo se usa con `source = template`. */
  fallbackReason: FeedbackFallbackReason
  /** Fuerza la marca "sin datos de F1" aunque el análisis esté terminado. */
  withoutAnalysis: boolean
  /** Marca la ruta de aprendizaje como acortada. */
  shortened: boolean
  /** Ni LLM ni plantilla: `/reject` da `200` con `text: null`; `/generate`, `503`. */
  totalFailure: boolean
  /** Retraso de `/reject` y `/generate`, como la espera del LLM. */
  delayMs: number
  /** Otra pestaña publica mientras `/generate` espera (RF-F6-02.23). */
  publishDuringGenerate: boolean
}

const DEFAULT_FEEDBACK_SCENARIO: MockFeedbackScenario = {
  source: 'llm',
  fallbackReason: 'no_llm_configured',
  withoutAnalysis: false,
  shortened: false,
  totalFailure: false,
  delayMs: 0,
  publishDuringGenerate: false,
}

let feedbackScenario: MockFeedbackScenario = { ...DEFAULT_FEEDBACK_SCENARIO }

/** Cambia solo los interruptores indicados; `resetMockApplications` los restaura. */
export function setMockFeedbackScenario(scenario: Partial<MockFeedbackScenario>): void {
  feedbackScenario = { ...feedbackScenario, ...scenario }
}

export function getMockFeedbackScenario(): MockFeedbackScenario {
  return { ...feedbackScenario }
}

function resetMockFeedbackScenario(): void {
  feedbackScenario = { ...DEFAULT_FEEDBACK_SCENARIO }
}

/** "Sin datos de F1" (spec 005 §5): `not_applicable` no cuenta. */
const ANALYSIS_NOT_READY: readonly AnalysisStatus[] = ['pending', 'running', 'failed']

function emptyFeedback(): RecruiterFeedback {
  return {
    text: null,
    source: null,
    fallbackReason: null,
    generatedWithoutAnalysis: false,
    learningPathShortened: false,
    generatedAt: null,
    edited: false,
    publishedAt: null,
  }
}

/** Borrador según el escenario; `null` si falla todo (RF-F6-02.10). */
function generatedFeedback(application: MockApplication, now: string): RecruiterFeedback | null {
  const scenario = feedbackScenario
  if (scenario.totalFailure) return null

  const template = scenario.source === 'template'
  return {
    text: (template ? MOCK_FEEDBACK_TEMPLATE_TEXT : MOCK_FEEDBACK_DRAFT_TEXT)[
      application.preferredLanguage
    ],
    source: scenario.source,
    fallbackReason: template ? scenario.fallbackReason : null,
    generatedWithoutAnalysis:
      scenario.withoutAnalysis || ANALYSIS_NOT_READY.includes(application.analysisStatus),
    learningPathShortened: scenario.shortened,
    generatedAt: now,
    edited: false,
    publishedAt: null,
  }
}

/** Pendiente de publicar (spec 005 §5): `now − rejected_at > N × 24 h`, estricto. */
export function isMockFeedbackOverdue(
  application: Pick<MockApplication, 'stage' | 'rejectedAt' | 'feedback'>,
  now: number = Date.now(),
): boolean {
  if (application.stage !== 'rejected') return false
  if (application.feedback?.publishedAt) return false
  if (!application.rejectedAt) return false
  return now - Date.parse(application.rejectedAt) > MOCK_FEEDBACK_OVERDUE_DAYS * DAY_MS
}

export type MockFeedbackFailure =
  | 'not_found'
  | 'not_rejected'
  | 'already_published'
  | 'has_edits'
  | 'generation_failed'

/** Comprobaciones comunes de RF-F6-04.6: existe, está descartada y no está publicada. */
function feedbackTarget(applicationId: string): MockApplication | MockFeedbackFailure {
  const current = getMockApplication(applicationId)
  if (!current) return 'not_found'
  if (current.stage !== 'rejected') return 'not_rejected'
  if (current.feedback?.publishedAt) return 'already_published'
  return current
}

/** "Editado" = se guardó un texto distinto del vigente (spec 005 §5). */
function withText(current: MockApplication, text: string, publishedAt: string | null) {
  const base = current.feedback ?? emptyFeedback()
  const now = new Date().toISOString()
  return replaceMockApplication({
    ...current,
    feedback: { ...base, text, edited: base.edited || text !== base.text, publishedAt },
    updatedAt: now,
  })
}

/** `PUT …/feedback` (RF-F6-04.1, RF-F6-02.11). El texto ya viene validado. */
export function saveMockFeedback(
  applicationId: string,
  text: string,
): MockApplication | MockFeedbackFailure {
  const target = feedbackTarget(applicationId)
  return typeof target === 'string' ? target : withText(target, text, null)
}

/** `POST …/feedback/publish`: guarda y publica el texto enviado (RF-F6-04.4). */
export function publishMockFeedback(
  applicationId: string,
  text: string,
): MockApplication | MockFeedbackFailure {
  const target = feedbackTarget(applicationId)
  return typeof target === 'string' ? target : withText(target, text, new Date().toISOString())
}

/** Primera parte de `/generate`, antes de "llamar al LLM" (RF-F6-02.21). */
export function checkMockFeedbackGeneration(
  applicationId: string,
  discardEdits: boolean,
): MockApplication | MockFeedbackFailure {
  const target = feedbackTarget(applicationId)
  if (typeof target === 'string') return target
  if (target.feedback?.edited && !discardEdits) return 'has_edits'
  return target
}

/**
 * Segunda parte de `/generate`, tras la espera: vuelve a comprobar que no se
 * ha publicado mientras tanto (RF-F6-02.23). Si falla todo, conserva el
 * borrador anterior (plan 005 §9, riesgo 2).
 */
export function regenerateMockFeedback(
  applicationId: string,
): MockApplication | MockFeedbackFailure {
  const target = feedbackTarget(applicationId)
  if (typeof target === 'string') return target

  const feedback = generatedFeedback(target, new Date().toISOString())
  if (!feedback) return 'generation_failed'
  return replaceMockApplication({ ...target, feedback, updatedAt: new Date().toISOString() })
}

/** Simula otra pestaña que publica el texto vigente (escenario `publishDuringGenerate`). */
export function publishMockFeedbackFromOtherTab(applicationId: string): void {
  const current = getMockApplication(applicationId)
  if (!current) return
  publishMockFeedback(
    applicationId,
    current.feedback?.text ?? MOCK_FEEDBACK_DRAFT_TEXT[current.preferredLanguage],
  )
}

/**
 * Descartada y ya publicada, así que NO está pendiente (CA-F6-05-03). No forma
 * parte de los datos de ejemplo para no cambiar los listados existentes: un
 * test la añade con `addMockApplication(structuredClone(...))`.
 */
export const MOCK_PUBLISHED_FEEDBACK_APPLICATION: MockApplication = {
  id: '20000000-0000-4000-8000-000000000006',
  jobOpeningId: MOCK_PUBLISHED_JOB_OPENING_ID,
  candidateName: 'Pablo Núñez',
  candidateEmail: 'pablo@example.com',
  githubUsername: null,
  repoAnalysisConsent: false,
  preferredLanguage: 'es',
  stage: 'rejected',
  declaredSkillIds: [skillId('python')],
  rejectionReasons: ['position_filled'],
  rejectionInternalNote: 'Puesto cubierto internamente.',
  createdAt: '2026-11-10T10:00:00.000Z',
  updatedAt: '2026-11-12T10:00:00.000Z',
  rejectedAt: '2026-11-11T10:00:00.000Z',
  trackingToken: 'mock-tracking-published-feedback-00000000000000006',
  ownershipChallengeCode: null,
  analysisStatus: 'not_applicable',
  analysisError: null,
  analysisFinishedAt: null,
  verifiedProfile: emptyProfile(null),
  fit: null,
  feedback: {
    text: MOCK_FEEDBACK_TEMPLATE_TEXT.es,
    source: 'template',
    fallbackReason: 'no_llm_configured',
    generatedWithoutAnalysis: false,
    learningPathShortened: false,
    generatedAt: '2026-11-11T10:00:05.000Z',
    edited: false,
    publishedAt: '2026-11-12T10:00:00.000Z',
  },
}
