import { delay, http } from 'msw'
import { API_URL } from '../../lib/api'
import { containsHtmlTag } from '../../features/job-postings/jobPostingValidation'
import type { components as ApplicationComponents } from '../../lib/api/applications.mock.gen'
import type { components } from '../../lib/api/types.gen'
import type {
  ApplicationFit,
  ApplicationStage,
  FitRequirement,
  RecruiterFeedback,
  JobPostingDetail,
  JobRequirement,
  SkillEvidence,
  SkillRef,
  VerifiedProfileRecruiter,
  VerifiedProfileSkill,
} from '../../lib/api/wire'
import {
  addMockApplication,
  addMockJobPostingDetail,
  advanceMockApplication,
  checkMockFeedbackGeneration,
  findMockApplicationByToken,
  getMockFeedbackScenario,
  isMockFeedbackOverdue,
  type MockFeedbackFailure,
  publishMockFeedback,
  publishMockFeedbackFromOtherTab,
  regenerateMockFeedback,
  saveMockFeedback,
  getMockApplication,
  getMockApplicationsOf,
  type MockApplicationSort,
  MOCK_CODE_HOST_USERNAMES,
  mockCandidateVisibleStage,
  mockEmailExists,
  rejectMockApplication,
  relaunchMockAnalysis,
  syntheticChallengeCode,
  verifyMockOwnership,
  type MockApplication,
  addMockPanelJobPosting,
  deleteMockJobPosting,
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  getMockPublicJobPostings,
  isMockTokenValid,
  MOCK_CREDENTIALS,
  MOCK_INVALID_FIELD_EMAIL,
  MOCK_RATE_LIMITED_EMAIL,
  MOCK_RECRUITER_ID,
  MOCK_SKILLS,
  MOCK_TOKEN,
  MOCK_UNAVAILABLE_EMAIL,
  revokeMockToken,
  transitionMockJobPosting,
  updateMockJobPosting,
} from './state'
import {
  fromWireCreate,
  fromWireUpdate,
  toWireDetail,
  toWirePage,
  wirePageOf,
} from './wire'

/**
 * Simulación del contrato real (`openapi/openapi.json`): prefijo `/v1`,
 * `snake_case`, errores `{ code, message, fields? }`. El estado interno usa
 * nombres de dominio y se serializa con `./wire`.
 */

type Schemas = components['schemas']
type ErrorResponse = Schemas['ErrorResponse']

const V1 = `${API_URL}/v1`
const OPENINGS = `${V1}/recruiter/job-openings`

/** Campos de `JobOpeningUpdate` que llegan en el cuerpo, con su nombre real. */
const UPDATE_FIELDS = [
  'title',
  'description',
  'seniority_level',
  'work_mode',
  'location',
  'requirements',
] as const

const PUBLISHED_EDITABLE_FIELDS = ['title', 'description'] as const

function presentFields(body: Schemas['JobOpeningUpdate']): string[] {
  return UPDATE_FIELDS.filter((field) => body[field] !== undefined)
}

/** Campos rechazados según el estado (C-07). */
function blockedFields(status: JobPostingDetail['status'], fields: string[]): string[] {
  if (status === 'closed') return fields
  if (status === 'published') {
    return fields.filter(
      (field) => !(PUBLISHED_EDITABLE_FIELDS as readonly string[]).includes(field),
    )
  }
  return []
}

const recruiter: Schemas['RecruiterOut'] = {
  id: MOCK_RECRUITER_ID,
  email: MOCK_CREDENTIALS.email,
  full_name: 'Ana Reclutadora',
}

function jsonResponse(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function sessionInfo(): Schemas['SessionInfo'] {
  return {
    expires_at: new Date(Date.now() + 8 * 60 * 60 * 1000).toISOString(),
    recruiter,
  }
}

/** El `message` es solo para depurar: la interfaz nunca lo muestra. */
function errorResponse(
  code: string,
  status: number,
  fields?: ErrorResponse['fields'],
): Response {
  const body: ErrorResponse = { code, message: `mock: ${code}`, ...(fields ? { fields } : {}) }
  return jsonResponse(body, status)
}

function bearerToken(request: Request): string | null {
  const header = request.headers.get('Authorization')
  if (!header?.startsWith('Bearer ')) {
    return null
  }
  return header.slice('Bearer '.length)
}

function unauthorized(request: Request): Response | null {
  return isMockTokenValid(bearerToken(request))
    ? null
    : errorResponse('authentication_required', 401)
}

function toRequirements(body: Schemas['JobOpeningCreate']): JobRequirement[] {
  return fromWireCreate(body).requirements.flatMap((requirement) => {
    const skill = MOCK_SKILLS.find((item) => item.id === requirement.skillId)
    if (!skill) return []
    const ref: SkillRef = { id: skill.id, slug: skill.slug, name: skill.name }
    return [{ skill: ref, kind: requirement.kind }]
  })
}

function readPagination(params: URLSearchParams): { page: number; pageSize: number } | null {
  const page = Number(params.get('page') ?? '1')
  const pageSize = Number(params.get('page_size') ?? '20')

  if (
    !Number.isInteger(page) ||
    !Number.isInteger(pageSize) ||
    page < 1 ||
    page > 100000 ||
    pageSize < 1 ||
    pageSize > 50
  ) {
    return null
  }

  return { page, pageSize }
}

// ---------------------------------------------------------------------------
// 002 · Postulaciones, alineadas con el backend real (T-FE-27.04)
//
// Orden de comprobaciones y motivos de `fields` de
// `backend/app/services/applications.py` y `app/schemas/applications.py`.
// Desde la spec v0.5 solo hay cuenta de GitHub: `gitlab_username` es un campo
// desconocido (`extra="forbid"`). Los campos de 003 y 004 se tipan con el mock
// (superconjunto aditivo del contrato real) hasta que el backend los publique.
// ---------------------------------------------------------------------------

type AppSchemas = ApplicationComponents['schemas']

const APPLICATION_STAGES: readonly ApplicationStage[] = [
  'received',
  'in_review',
  'interview',
  'offer',
  'rejected',
]
const ADVANCE_STAGES: readonly string[] = ['in_review', 'interview', 'offer']
const REJECTION_REASONS: readonly string[] = [
  'missing_required_skills',
  'seniority_mismatch',
  'position_filled',
  'other',
]
const MAX_DECLARED_SKILLS = 15
const GITHUB_PATTERN = /^[A-Za-z0-9-]+$/
const GITHUB_MAX_LENGTH = 39
const INTERNAL_NOTE_MAX_LENGTH = 2000
const CREATE_FIELDS = [
  'candidate_name',
  'candidate_email',
  'github_username',
  'declared_skill_ids',
  'preferred_language',
  'repo_analysis_consent',
] as const
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const NO_STORE = { 'Cache-Control': 'no-store' }

function noStore(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...NO_STORE },
  })
}

async function readBody<T>(request: Request): Promise<Partial<T>> {
  try {
    const body: unknown = await request.json()
    return typeof body === 'object' && body !== null ? (body as Partial<T>) : {}
  } catch {
    return {}
  }
}

/**
 * Como el `GitHubUsername` del backend: solo `""` pasa a `null`. El usuario no
 * se recorta; un espacio lo rechaza el patrón.
 */
function githubOrNull(value: unknown): string | null {
  return typeof value === 'string' && value !== '' ? value : null
}

/** `extra="forbid"`: cada campo que el esquema no declara da `extra_forbidden`. */
function extraFields(body: object, allowed: readonly string[]): Record<string, string[]> {
  return Object.fromEntries(
    Object.keys(body)
      .filter((key) => !allowed.includes(key))
      .map((key) => [key, ['extra_forbidden']]),
  )
}

/**
 * Un `422` de Pydantic: `html_not_allowed` si algún campo lo lleva (como
 * `_from_request_validation` del backend) y `validation_error` si no.
 */
function invalidBody(fields: Record<string, string[]>): Response | null {
  if (Object.keys(fields).length === 0) return null
  const html = Object.values(fields).some((codes) => codes.includes('html_not_allowed'))
  return errorResponse(html ? 'html_not_allowed' : 'validation_error', 422, fields)
}

/** Paso 1 de plan backend §7.3: lo que Pydantic rechazaría con `422`. */
function validateApplicationBody(
  body: Partial<AppSchemas['ApplicationCreate']>,
): Record<string, string[]> {
  const fields = extraFields(body, CREATE_FIELDS)
  const name = typeof body.candidate_name === 'string' ? body.candidate_name.trim() : ''
  const email = typeof body.candidate_email === 'string' ? body.candidate_email.trim() : ''
  const github = githubOrNull(body.github_username)

  if (name.length === 0) fields.candidate_name = ['string_too_short']
  else if (name.length > 100) fields.candidate_name = ['string_too_long']
  else if (containsHtmlTag(name)) fields.candidate_name = ['html_not_allowed']
  if (!EMAIL_PATTERN.test(email) || email.length > 254) fields.candidate_email = ['value_error']
  if (github && github.length > GITHUB_MAX_LENGTH) fields.github_username = ['string_too_long']
  else if (github && !GITHUB_PATTERN.test(github)) fields.github_username = ['string_pattern_mismatch']
  if (body.preferred_language !== 'es' && body.preferred_language !== 'en') {
    fields.preferred_language = ['enum']
  }
  if (body.declared_skill_ids !== undefined && !Array.isArray(body.declared_skill_ids)) {
    fields.declared_skill_ids = ['list_type']
  }

  return fields
}

/**
 * Paso 6: todos los motivos a la vez (spec §10.3). Como `_load_declared_skills`:
 * con más de 15 no se consulta el catálogo, así que no hay `unknown_skill`.
 */
function declaredSkillErrors(ids: string[]): Record<string, string[]> | null {
  const reasons: string[] = []
  if (ids.length > MAX_DECLARED_SKILLS) reasons.push('too_many_declared_skills')
  if (new Set(ids).size !== ids.length) reasons.push('duplicate_skill')
  const unknown =
    ids.length > MAX_DECLARED_SKILLS
      ? []
      : [...new Set(ids.filter((id) => !MOCK_SKILLS.some((skill) => skill.id === id)))]
  if (unknown.length > 0) reasons.push('unknown_skill')

  if (reasons.length === 0) return null
  return {
    ...(unknown.length > 0 ? { unknown_skill_ids: unknown } : {}),
    declared_skill_ids: reasons,
  }
}

type AccountOutcome = 'valid' | 'user_not_found' | 'account_is_organization' | 'unavailable'

/** Simula la comprobación de GitHub con los usuarios de `MOCK_CODE_HOST_USERNAMES`. */
function verifyAccount(username: string): AccountOutcome {
  switch (username.toLowerCase()) {
    case MOCK_CODE_HOST_USERNAMES.userNotFound:
      return 'user_not_found'
    case MOCK_CODE_HOST_USERNAMES.organization:
      return 'account_is_organization'
    case MOCK_CODE_HOST_USERNAMES.unavailable:
      return 'unavailable'
    default:
      return 'valid'
  }
}

/** Paso 8: `422` si la cuenta no existe o es una organización; `503` si no se pudo comprobar (spec §6.4). */
function accountErrors(github: string | null): Response | null {
  if (!github) return null
  const outcome = verifyAccount(github)
  if (outcome === 'valid') return null

  const fields = { github_username: [outcome] }
  if (outcome === 'unavailable') return errorResponse('code_host_unavailable', 503, fields)
  return errorResponse('invalid_code_host_accounts', 422, fields)
}

/** Token sintético de 256 bits en hex, como `new_session_token()` del backend. */
function syntheticTrackingToken(): string {
  return `${crypto.randomUUID()}${crypto.randomUUID()}`.replaceAll('-', '')
}

function profileAccount(provider: 'github', username: string) {
  return {
    username,
    ownershipStatus: 'not_verified' as const,
    ownershipVerifiedAt: null,
  }
}

function declaredSkillsOf(application: MockApplication): AppSchemas['DeclaredSkill'][] {
  return application.declaredSkillIds.flatMap((id) => {
    const skill = MOCK_SKILLS.find((item) => item.id === id)
    return skill ? [{ slug: skill.slug, name: skill.name }] : []
  })
}

function applicationJobOpening(jobOpeningId: string): AppSchemas['TrackedJobOpening'] {
  const detail = getMockJobPostingDetail(jobOpeningId)
  return { id: jobOpeningId, title: detail?.title ?? '', status: detail?.status ?? 'closed' }
}

function toWireProfileSkill(
  skill: VerifiedProfileSkill,
): AppSchemas['VerifiedProfileSkillRef'] {
  return { slug: skill.slug, name: skill.name, category: skill.category }
}

function toWireEvidence(evidence: SkillEvidence): AppSchemas['SkillEvidence'] {
  return {
    repository_full_name: evidence.repositoryFullName,
    repository_url: evidence.repositoryUrl,
    file_path: evidence.filePath,
    evidence_url: evidence.evidenceUrl,
  }
}

/** Variante del candidato (spec §11.2): sin usuario, fecha ni evidencia. */
function toWireVerifiedProfileCandidate(
  profile: VerifiedProfileRecruiter,
): AppSchemas['VerifiedProfileCandidate'] {
  return {
    account: profile.account ? { ownership_status: profile.account.ownershipStatus } : null,
    detected_skills: profile.detectedSkills.map((detected) => ({
      skill: toWireProfileSkill(detected.skill),
      evidence_level: detected.evidenceLevel,
      verified_evidence_level: detected.verifiedEvidenceLevel,
      repository_count: detected.repositoryCount,
      last_activity_at: detected.lastActivityAt,
    })),
    declared_only_skills: profile.declaredOnlySkills.map(toWireProfileSkill),
  }
}

function toWireVerifiedProfileRecruiter(
  profile: VerifiedProfileRecruiter,
): AppSchemas['VerifiedProfileRecruiter'] {
  return {
    account: profile.account
      ? {
          username: profile.account.username,
          ownership_status: profile.account.ownershipStatus,
          ownership_verified_at: profile.account.ownershipVerifiedAt,
        }
      : null,
    detected_skills: profile.detectedSkills.map((detected) => ({
      skill: toWireProfileSkill(detected.skill),
      evidence_level: detected.evidenceLevel,
      verified_evidence_level: detected.verifiedEvidenceLevel,
      repository_count: detected.repositoryCount,
      last_activity_at: detected.lastActivityAt,
      evidence: detected.evidence.map(toWireEvidence),
    })),
    declared_only_skills: profile.declaredOnlySkills.map(toWireProfileSkill),
  }
}

function toWireFitRequirement(requirement: FitRequirement): AppSchemas['FitRequirement'] {
  return {
    skill: toWireProfileSkill(requirement.skill),
    requirement_type: requirement.requirementType,
    status: requirement.status,
    repository_count: requirement.repositoryCount,
    last_activity_at: requirement.lastActivityAt,
    evidence_count: requirement.evidenceCount,
    unverified_evidence_count: requirement.unverifiedEvidenceCount,
    evidence: requirement.evidence.slice(0, 5).map(toWireEvidence),
  }
}

function toWireFit(fit: ApplicationFit | null): AppSchemas['ApplicationFit'] | null {
  if (!fit) return null
  return {
    score: fit.score,
    covers_all_required_skills: fit.coversAllRequiredSkills,
    computed_at: fit.computedAt,
    required: { ...fit.required },
    preferred: { ...fit.preferred },
    requirements: fit.requirements.map(toWireFitRequirement),
  }
}

function toWireApplicationSummary(
  application: MockApplication,
): AppSchemas['ApplicationSummary'] {
  return {
    id: application.id,
    candidate_name: application.candidateName,
    created_at: application.createdAt,
    stage: application.stage,
    github_username: application.githubUsername,
    analysis_status: application.analysisStatus,
    fit_score: application.fit?.score ?? null,
    covers_all_required_skills: application.fit?.coversAllRequiredSkills ?? null,
    feedback_overdue: isMockFeedbackOverdue(application),
  }
}

function toWireRecruiterFeedback(feedback: RecruiterFeedback): AppSchemas['RecruiterFeedback'] {
  return {
    text: feedback.text,
    source: feedback.source,
    fallback_reason: feedback.fallbackReason,
    generated_without_analysis: feedback.generatedWithoutAnalysis,
    learning_path_shortened: feedback.learningPathShortened,
    generated_at: feedback.generatedAt,
    edited: feedback.edited,
    published_at: feedback.publishedAt,
  }
}

/** Solo lo publicado llega al candidato, y solo texto y fecha (RF-F6-04.3, .10). */
function toWirePublishedFeedback(
  application: MockApplication,
): AppSchemas['PublishedFeedback'] | null {
  const feedback = application.feedback
  if (application.stage !== 'rejected' || !feedback?.publishedAt || feedback.text === null) {
    return null
  }
  return { text: feedback.text, published_at: feedback.publishedAt }
}

function toWireApplicationTracking(
  application: MockApplication,
): AppSchemas['ApplicationTracking'] {
  return {
    job_opening: applicationJobOpening(application.jobOpeningId),
    applied_at: application.createdAt,
    stage: mockCandidateVisibleStage(application),
    declared_skills: declaredSkillsOf(application),
    analysis_status: application.analysisStatus,
    analysis_error: application.analysisError,
    ownership_challenge_code: application.ownershipChallengeCode,
    verified_profile: toWireVerifiedProfileCandidate(application.verifiedProfile),
    feedback: toWirePublishedFeedback(application),
  }
}

function toWireApplicationDetail(application: MockApplication): AppSchemas['ApplicationDetail'] {
  return {
    ...toWireApplicationSummary(application),
    job_opening: applicationJobOpening(application.jobOpeningId),
    candidate_email: application.candidateEmail,
    repo_analysis_consent: application.repoAnalysisConsent,
    preferred_language: application.preferredLanguage,
    declared_skills: declaredSkillsOf(application),
    rejection_reasons: application.rejectionReasons,
    rejection_internal_note: application.rejectionInternalNote,
    updated_at: application.updatedAt,
    analysis_error: application.analysisError,
    analysis_finished_at: application.analysisFinishedAt,
    verified_profile: toWireVerifiedProfileRecruiter(application.verifiedProfile),
    fit: toWireFit(application.fit),
    // F6 · nulo si la postulación no está descartada (plan 005 §4.1).
    feedback:
      application.stage === 'rejected' && application.feedback
        ? toWireRecruiterFeedback(application.feedback)
        : null,
  }
}

const FEEDBACK_MAX_CHARACTERS = 8000

/**
 * `{ text }` de guardar y publicar (spec 005 §10). Se cuentan puntos de código,
 * como el `len()` de Python; el HTML da `html_not_allowed`.
 */
function feedbackTextFields(body: Partial<{ text: unknown }>): Record<string, string[]> {
  const fields = extraFields(body, ['text'])
  const text = body.text
  if (typeof text !== 'string') fields.text = ['string_type']
  else if (text.trim() === '') fields.text = ['string_too_short']
  else if (text.includes('\u0000')) fields.text = ['null_character']
  else if (Array.from(text).length > FEEDBACK_MAX_CHARACTERS) fields.text = ['string_too_long']
  else if (containsHtmlTag(text)) fields.text = ['html_not_allowed']
  return fields
}

function feedbackResult(result: MockApplication | MockFeedbackFailure): Response {
  switch (result) {
    case 'not_found':
      return errorResponse('application_not_found', 404)
    case 'not_rejected':
      return errorResponse('application_not_rejected', 409)
    case 'already_published':
      return errorResponse('feedback_already_published', 409)
    case 'has_edits':
      return errorResponse('feedback_has_edits', 409)
    case 'generation_failed':
      return errorResponse('service_unavailable', 503)
    default:
      return jsonResponse(toWireApplicationDetail(result), 200)
  }
}

/** Retraso del escenario, como la espera del LLM (D-FE-57). */
async function feedbackDelay(): Promise<void> {
  const { delayMs } = getMockFeedbackScenario()
  if (delayMs > 0) await delay(delayMs)
}

const APPLICATION_SORTS: readonly string[] = ['newest', 'best_fit']

/**
 * `sort` y `only_covering_required_skills` como el backend (spec 004 §8.1): solo
 * los literales válidos; `1`, `yes`, etc. dan 422 con el campo (CA-API-44, CA-API-49).
 */
function readFitQuery(
  query: URLSearchParams,
): { sort: MockApplicationSort; onlyCovering: boolean } | Response {
  const sort = query.get('sort') ?? 'newest'
  if (!APPLICATION_SORTS.includes(sort)) {
    return errorResponse('validation_error', 422, { sort: ['validation_error'] })
  }
  const onlyCovering = query.get('only_covering_required_skills') ?? 'false'
  if (onlyCovering !== 'true' && onlyCovering !== 'false') {
    return errorResponse('validation_error', 422, {
      only_covering_required_skills: ['validation_error'],
    })
  }
  return { sort: sort as MockApplicationSort, onlyCovering: onlyCovering === 'true' }
}

function applicationResult(
  result: MockApplication | 'not_found' | 'conflict',
): Response {
  if (result === 'not_found') return errorResponse('application_not_found', 404)
  if (result === 'conflict') return errorResponse('invalid_stage_transition', 409)
  return jsonResponse(toWireApplicationDetail(result), 200)
}

const RECRUITER_APPLICATIONS = `${V1}/recruiter/applications`

const applicationHandlers = [
  http.post(`${V1}/job-openings/:id/applications`, async ({ request, params }) => {
    const body = await readBody<AppSchemas['ApplicationCreate']>(request)

    const invalid = invalidBody(validateApplicationBody(body))
    if (invalid) return invalid

    const jobOpeningId = String(params.id)
    const jobOpening = getMockJobPostingDetail(jobOpeningId)
    if (!jobOpening || jobOpening.status === 'draft') {
      return errorResponse('job_opening_not_found', 404)
    }
    if (jobOpening.status === 'closed') {
      return errorResponse('job_opening_not_accepting_applications', 409)
    }

    const github = githubOrNull(body.github_username)
    const skillIds = body.declared_skill_ids ?? []
    const hasAccount = github !== null

    if (!hasAccount && skillIds.length === 0) {
      return errorResponse('application_requires_evidence_source', 422)
    }
    if (hasAccount && body.repo_analysis_consent !== true) {
      return errorResponse('repo_analysis_consent_required', 422)
    }

    const email = String(body.candidate_email).trim().toLowerCase()
    if (mockEmailExists(jobOpeningId, email)) {
      return errorResponse('application_already_exists', 409)
    }

    const skillErrors = declaredSkillErrors(skillIds)
    if (skillErrors) return errorResponse('invalid_declared_skills', 422, skillErrors)

    const accountFailure = accountErrors(github)
    if (accountFailure) return accountFailure

    const now = new Date().toISOString()
    const application: MockApplication = {
      id: crypto.randomUUID(),
      jobOpeningId,
      candidateName: String(body.candidate_name).trim(),
      candidateEmail: email,
      githubUsername: github,
      repoAnalysisConsent: hasAccount,
      preferredLanguage: body.preferred_language as AppSchemas['PreferredLanguage'],
      stage: 'received',
      declaredSkillIds: skillIds,
      rejectionReasons: [],
      rejectionInternalNote: null,
      createdAt: now,
      updatedAt: now,
      trackingToken: syntheticTrackingToken(),
      ownershipChallengeCode: hasAccount ? syntheticChallengeCode() : null,
      analysisStatus: hasAccount ? 'pending' : 'not_applicable',
      analysisError: null,
      analysisFinishedAt: null,
      verifiedProfile: {
        accounts: github ? [profileAccount('github', github)] : [],
        detectedSkills: [],
        declaredOnlySkills: [],
      },
      // El mock no calcula el encaje: una postulación nueva queda sin calcular.
      fit: null,
      rejectedAt: null,
      feedback: null,
    }
    addMockApplication(application)

    const created: AppSchemas['ApplicationCreated'] = {
      application_id: application.id,
      tracking_token: application.trackingToken,
      job_opening: { id: jobOpening.id, title: jobOpening.title },
      ownership_challenge_code: application.ownershipChallengeCode,
    }
    return noStore(created, 201)
  }),

  // Sin cabecera, vacía o desconocida: siempre el mismo 404 (spec §10.4).
  http.get(`${V1}/applications/tracking`, ({ request }) => {
    const application = findMockApplicationByToken(
      request.headers.get('X-Tracking-Token')?.trim() ?? '',
    )
    if (!application) return errorResponse('application_not_found', 404)

    return noStore(toWireApplicationTracking(application), 200)
  }),

  // Público: token de seguimiento, sin `Bearer` (spec §8.2).
  http.post(`${V1}/applications/tracking/ownership-verification`, ({ request }) => {
    const application = findMockApplicationByToken(
      request.headers.get('X-Tracking-Token')?.trim() ?? '',
    )
    if (!application) return errorResponse('application_not_found', 404)

    const outcome = verifyMockOwnership(application)
    if (outcome.status === 'no_accounts') {
      return errorResponse('application_has_no_accounts', 409)
    }
    if (outcome.status === 'rate_limited') {
      return errorResponse('too_many_ownership_checks', 429)
    }
    if (outcome.status === 'unavailable') {
      return errorResponse('code_host_unavailable', 503)
    }

    const updated = getMockApplication(application.id) ?? application
    const response: AppSchemas['OwnershipVerificationResponse'] = {
      ...toWireApplicationTracking(updated),
      ownership_check: outcome.check,
    }
    return noStore(response, 200)
  }),

  http.get(`${OPENINGS}/:id/applications`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const query = new URL(request.url).searchParams
    const pagination = readPagination(query)
    const stage = query.get('stage')
    if (stage !== null && !(APPLICATION_STAGES as string[]).includes(stage)) {
      return errorResponse('validation_error', 422, { stage: ['enum'] })
    }
    if (!pagination) return errorResponse('validation_error', 422)

    const fitQuery = readFitQuery(query)
    if (fitQuery instanceof Response) return fitQuery

    const jobOpeningId = String(params.id)
    if (!getMockJobPostingDetail(jobOpeningId)) {
      return errorResponse('job_opening_not_found', 404)
    }

    const all = getMockApplicationsOf(jobOpeningId, {
      stage: stage as ApplicationStage | null,
      sort: fitQuery.sort,
      onlyCoveringRequiredSkills: fitQuery.onlyCovering,
    })
    const start = (pagination.page - 1) * pagination.pageSize
    const page: AppSchemas['Page_ApplicationSummary_'] = {
      items: all.slice(start, start + pagination.pageSize).map(toWireApplicationSummary),
      page: pagination.page,
      page_size: pagination.pageSize,
      total: all.length,
    }
    return jsonResponse(page, 200)
  }),

  http.get(`${RECRUITER_APPLICATIONS}/:id`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const application = getMockApplication(String(params.id))
    return applicationResult(application ?? 'not_found')
  }),

  http.post(`${RECRUITER_APPLICATIONS}/:id/stage`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = await readBody<AppSchemas['StageChangeRequest']>(request)
    const fields = extraFields(body, ['stage'])
    if (typeof body.stage !== 'string' || !ADVANCE_STAGES.includes(body.stage)) {
      fields.stage = ['literal_error']
    }
    const invalid = invalidBody(fields)
    if (invalid) return invalid

    return applicationResult(advanceMockApplication(String(params.id), body.stage as ApplicationStage))
  }),

  http.post(`${RECRUITER_APPLICATIONS}/:id/reject`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = await readBody<AppSchemas['RejectRequest']>(request)
    const reasons: unknown[] = Array.isArray(body.reasons) ? body.reasons : []
    const note = typeof body.internal_note === 'string' ? body.internal_note.trim() : ''

    const fields = extraFields(body, ['reasons', 'internal_note'])
    if (!Array.isArray(body.reasons) || reasons.some((reason) => !REJECTION_REASONS.includes(String(reason)))) {
      fields.reasons = ['enum']
    } else if (new Set(reasons).size !== reasons.length) {
      fields.reasons = ['duplicate_value']
    }
    if (note.length > INTERNAL_NOTE_MAX_LENGTH) fields.internal_note = ['string_too_long']
    else if (containsHtmlTag(note)) fields.internal_note = ['html_not_allowed']
    const invalid = invalidBody(fields)
    if (invalid) return invalid
    // P-06: la regla del cuerpo va antes de leer la postulación.
    if (reasons.length === 0) {
      return errorResponse('rejection_reason_required', 422)
    }

    // F6 · el descarte espera a que se genere el borrador (RF-F6-02.1).
    await feedbackDelay()
    return applicationResult(
      rejectMockApplication(
        String(params.id),
        reasons as AppSchemas['RejectionReason'][],
        note === '' ? null : note,
      ),
    )
  }),

  // F6 · guardar el borrador (spec 005 §10). El cuerpo se valida antes de leer la postulación.
  http.put(`${RECRUITER_APPLICATIONS}/:id/feedback`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = await readBody<AppSchemas['SaveFeedbackRequest']>(request)
    const invalid = invalidBody(feedbackTextFields(body))
    if (invalid) return invalid

    return feedbackResult(saveMockFeedback(String(params.id), body.text as string))
  }),

  // F6 · publicar el texto enviado, sin guardar antes (RF-F6-04.4).
  http.post(`${RECRUITER_APPLICATIONS}/:id/feedback/publish`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = await readBody<AppSchemas['PublishFeedbackRequest']>(request)
    const invalid = invalidBody(feedbackTextFields(body))
    if (invalid) return invalid

    return feedbackResult(publishMockFeedback(String(params.id), body.text as string))
  }),

  // F6 · generar o regenerar (RF-F6-02.20, .21, .23).
  http.post(`${RECRUITER_APPLICATIONS}/:id/feedback/generate`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = await readBody<AppSchemas['GenerateFeedbackRequest']>(request)
    const fields = extraFields(body, ['discard_edits'])
    if (typeof body.discard_edits !== 'boolean') fields.discard_edits = ['bool_type']
    const invalid = invalidBody(fields)
    if (invalid) return invalid

    const applicationId = String(params.id)
    const checked = checkMockFeedbackGeneration(applicationId, body.discard_edits as boolean)
    if (typeof checked === 'string') return feedbackResult(checked)

    // La "llamada al LLM" va fuera de la transacción: otra pestaña puede publicar mientras.
    if (getMockFeedbackScenario().publishDuringGenerate) {
      publishMockFeedbackFromOtherTab(applicationId)
    }
    await feedbackDelay()
    return feedbackResult(regenerateMockFeedback(applicationId))
  }),

  // Solo `failed` se relanza; responde `202` con el detalle en `running` (spec §6.4).
  http.post(`${RECRUITER_APPLICATIONS}/:id/analysis`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const result = relaunchMockAnalysis(String(params.id))
    if (result === 'not_found') return errorResponse('application_not_found', 404)
    if (result === 'conflict') return errorResponse('analysis_not_relaunchable', 409)
    return jsonResponse(toWireApplicationDetail(result), 202)
  }),
]

export const handlers = [
  http.post(`${V1}/auth/login`, async ({ request }) => {
    const body = (await request.json()) as Schemas['LoginRequest']

    if (body.email === MOCK_RATE_LIMITED_EMAIL) {
      return errorResponse('too_many_attempts', 429)
    }

    if (body.email === MOCK_INVALID_FIELD_EMAIL) {
      return errorResponse('validation_error', 422, { email: ['value_error'] })
    }

    if (body.email === MOCK_UNAVAILABLE_EMAIL) {
      return errorResponse('service_unavailable', 503)
    }

    if (
      body.email === MOCK_CREDENTIALS.email &&
      body.password === MOCK_CREDENTIALS.password
    ) {
      const session: Schemas['SessionOut'] = { token: MOCK_TOKEN, ...sessionInfo() }
      return jsonResponse(session, 200)
    }

    return errorResponse('invalid_credentials', 401)
  }),

  // Igual que el backend: la sesión se describe, pero el token no se repite.
  http.get(`${V1}/auth/session`, ({ request }) => {
    return unauthorized(request) ?? jsonResponse(sessionInfo(), 200)
  }),

  http.post(`${V1}/auth/logout`, ({ request }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    revokeMockToken(bearerToken(request) as string)
    return new Response(null, { status: 204 })
  }),

  http.get(`${V1}/skills`, () => jsonResponse(MOCK_SKILLS, 200)),

  http.get(`${V1}/job-openings`, ({ request }) => {
    const params = new URL(request.url).searchParams
    const pagination = readPagination(params)

    if (!pagination) {
      return errorResponse('validation_error', 422)
    }

    return jsonResponse(
      toWirePage(
        getMockPublicJobPostings({
          ...pagination,
          level: params.get('seniority_level'),
          skill: params.get('skill'),
        }),
      ),
      200,
    )
  }),

  http.get(`${V1}/job-openings/:id`, ({ params }) => {
    const detail = getMockJobPostingDetail(String(params.id))

    // Un borrador se trata igual que una vacante inexistente (CA-06-03).
    if (!detail || detail.status === 'draft') {
      return errorResponse('job_opening_not_found', 404)
    }

    return jsonResponse(toWireDetail(detail), 200)
  }),

  http.get(OPENINGS, ({ request }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const params = new URL(request.url).searchParams
    const pagination = readPagination(params)
    if (!pagination) {
      return errorResponse('validation_error', 422)
    }

    const all = getMockPanelJobPostings()
    const start = (pagination.page - 1) * pagination.pageSize
    return jsonResponse(
      {
        ...wirePageOf(all.slice(start, start + pagination.pageSize)),
        page: pagination.page,
        page_size: pagination.pageSize,
        total: all.length,
      },
      200,
    )
  }),

  http.post(OPENINGS, async ({ request }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const body = (await request.json()) as Schemas['JobOpeningCreate']
    const now = new Date().toISOString()
    const requirements = toRequirements(body)
    const detail: JobPostingDetail = {
      id: crypto.randomUUID(),
      title: body.title,
      description: body.description,
      level: body.seniority_level,
      modality: body.work_mode,
      location: body.location ?? null,
      status: 'draft',
      requirements,
      createdAt: now,
      updatedAt: now,
      publishedAt: null,
      closedAt: null,
    }

    addMockPanelJobPosting({
      id: detail.id,
      title: detail.title,
      level: detail.level,
      modality: detail.modality,
      location: detail.location,
      status: 'draft',
      updatedAt: now,
      requiredSkills: requirements
        .filter((requirement) => requirement.kind === 'required')
        .map((requirement) => requirement.skill),
      publishedAt: null,
    })
    addMockJobPostingDetail(detail)

    return jsonResponse(toWireDetail(detail), 201)
  }),

  http.get(`${OPENINGS}/:id`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const detail = getMockJobPostingDetail(String(params.id))

    if (!detail) {
      return errorResponse('job_opening_not_found', 404)
    }

    return jsonResponse(toWireDetail(detail), 200)
  }),

  http.patch(`${OPENINGS}/:id`, async ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const current = getMockJobPostingDetail(String(params.id))

    if (!current) {
      return errorResponse('job_opening_not_found', 404)
    }

    const body = (await request.json()) as Schemas['JobOpeningUpdate']
    const fields = presentFields(body)

    if (fields.length === 0) {
      return errorResponse('validation_error', 422)
    }

    const blocked = blockedFields(current.status, fields)
    if (blocked.length > 0) {
      return errorResponse(
        'job_opening_not_editable',
        409,
        Object.fromEntries(blocked.map((field) => [field, ['not_editable']])),
      )
    }

    const updated = updateMockJobPosting(current.id, fromWireUpdate(body))

    return jsonResponse(updated && toWireDetail(updated), 200)
  }),

  http.delete(`${OPENINGS}/:id`, ({ request, params }) => {
    const denied = unauthorized(request)
    if (denied) return denied

    const result = deleteMockJobPosting(String(params.id))

    if (result === 'not_found') {
      return errorResponse('job_opening_not_found', 404)
    }

    if (result === 'conflict') {
      return errorResponse('job_opening_not_deletable', 409)
    }

    return new Response(null, { status: 204 })
  }),

  ...(
    [
      ['publish', 'published'],
      ['close', 'closed'],
    ] as const
  ).map(([action, target]) =>
    http.post(`${OPENINGS}/:id/${action}`, ({ request, params }) => {
      const denied = unauthorized(request)
      if (denied) return denied

      const result = transitionMockJobPosting(String(params.id), target)

      if (result === 'not_found') {
        return errorResponse('job_opening_not_found', 404)
      }

      if (result === 'conflict') {
        return errorResponse('invalid_status_transition', 409)
      }

      return jsonResponse(toWireDetail(result), 200)
    }),
  ),
  ...applicationHandlers,
]
