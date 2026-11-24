import type { components as ApplicationComponents } from './applications.mock.gen'
import type { components } from './types.gen'
import type { ApiSchemas } from './pendingContract'

/**
 * Frontera con el contrato real (`openapi/openapi.json`, T-FE-13.02).
 *
 * La API habla `snake_case` y nombres de columna (`seniority_level`,
 * `work_mode`, `requirement_type`…). La interfaz trabaja con nombres de dominio
 * estables (`level`, `modality`, `kind`…). Solo este módulo conoce ambos: así un
 * cambio de contrato se absorbe aquí y no en cada pantalla.
 */

type Schemas = components['schemas']

export type SeniorityLevel = Schemas['SeniorityLevel']
export type WorkMode = Schemas['WorkMode']
export type JobPostingStatus = Schemas['JobOpeningStatus']
export type JobRequirementKind = Schemas['RequirementType']
export type SkillCategory = Schemas['SkillCategory']
export type SkillRef = Schemas['SkillRef']
export type Skill = Schemas['SkillOut']

export interface JobRequirement {
  skill: SkillRef
  kind: JobRequirementKind
}

export interface JobRequirementInput {
  skillId: string
  kind: JobRequirementKind
}

export interface JobPostingSummary {
  id: string
  title: string
  level: SeniorityLevel
  modality: WorkMode
  status: JobPostingStatus
  requiredSkills: SkillRef[]
  publishedAt: string | null
  location?: string | null
  updatedAt?: string
}

export interface JobPostingDetail {
  id: string
  title: string
  description: string
  level: SeniorityLevel
  modality: WorkMode
  location: string | null
  status: JobPostingStatus
  requirements: JobRequirement[]
  createdAt: string
  updatedAt: string
  publishedAt: string | null
  closedAt: string | null
}

export interface JobPostingCreateRequest {
  title: string
  description: string
  level: SeniorityLevel
  modality: WorkMode
  location?: string | null
  requirements: JobRequirementInput[]
}

export type JobPostingUpdateRequest = Partial<JobPostingCreateRequest>

export interface JobPostingPage {
  items: JobPostingSummary[]
  page: number
  pageSize: number
  total: number
}

export interface Recruiter {
  id: string
  email: string
  displayName?: string
}

export interface SessionResponse {
  token: string
  expiresAt: string
  recruiter: Recruiter
}

export function fromWireSummary(summary: Schemas['JobOpeningSummary']): JobPostingSummary {
  return {
    id: summary.id,
    title: summary.title,
    level: summary.seniority_level,
    modality: summary.work_mode,
    location: summary.location ?? null,
    status: summary.status,
    publishedAt: summary.published_at ?? null,
    updatedAt: summary.updated_at,
    requiredSkills: summary.required_skills,
  }
}

/** Une `required_skills` y `preferred_skills` en una sola lista con su tipo. */
export function fromWireDetail(detail: Schemas['JobOpeningDetail']): JobPostingDetail {
  return {
    id: detail.id,
    title: detail.title,
    description: detail.description,
    level: detail.seniority_level,
    modality: detail.work_mode,
    location: detail.location ?? null,
    status: detail.status,
    requirements: [
      ...detail.required_skills.map((skill): JobRequirement => ({ skill, kind: 'required' })),
      ...detail.preferred_skills.map((skill): JobRequirement => ({ skill, kind: 'preferred' })),
    ],
    createdAt: detail.created_at,
    updatedAt: detail.updated_at,
    publishedAt: detail.published_at ?? null,
    closedAt: detail.closed_at ?? null,
  }
}

export function fromWirePage(page: Schemas['Page_JobOpeningSummary_']): JobPostingPage {
  return {
    items: page.items.map(fromWireSummary),
    page: page.page,
    pageSize: page.page_size,
    total: page.total,
  }
}

/**
 * `POST /auth/login` devuelve el token; `GET /auth/session` no, así que se
 * conserva el que ya tenía la sesión.
 */
export function fromWireSession(
  session: Schemas['SessionOut'] | Schemas['SessionInfo'],
  currentToken?: string,
): SessionResponse {
  const token = 'token' in session ? session.token : currentToken

  return {
    token: token ?? '',
    expiresAt: session.expires_at,
    recruiter: {
      id: session.recruiter.id,
      email: session.recruiter.email,
      ...(session.recruiter.full_name ? { displayName: session.recruiter.full_name } : {}),
    },
  }
}

function toWireRequirements(requirements: JobRequirementInput[]): Schemas['RequirementIn'][] {
  return requirements.map((requirement) => ({
    skill_id: requirement.skillId,
    requirement_type: requirement.kind,
  }))
}

export function toWireCreate(body: JobPostingCreateRequest): Schemas['JobOpeningCreate'] {
  return {
    title: body.title,
    description: body.description,
    seniority_level: body.level,
    work_mode: body.modality,
    location: body.location ?? null,
    requirements: toWireRequirements(body.requirements),
  }
}

/** Un `PATCH` parcial: solo viajan los campos presentes (C-07). */
export function toWireUpdate(body: JobPostingUpdateRequest): Schemas['JobOpeningUpdate'] {
  const update: Schemas['JobOpeningUpdate'] = {}
  if (body.title !== undefined) update.title = body.title
  if (body.description !== undefined) update.description = body.description
  if (body.level !== undefined) update.seniority_level = body.level
  if (body.modality !== undefined) update.work_mode = body.modality
  if (body.location !== undefined) update.location = body.location
  if (body.requirements !== undefined) update.requirements = toWireRequirements(body.requirements)
  return update
}

/** Nombres de campo del contrato → nombres del formulario. */
const FIELD_ALIASES: Record<string, string> = {
  seniority_level: 'level',
  work_mode: 'modality',
  candidate_name: 'candidateName',
  candidate_email: 'candidateEmail',
  github_username: 'githubUsername',
  declared_skill_ids: 'declaredSkillIds',
  internal_note: 'internalNote',
}

/**
 * `fields` usa rutas de Pydantic (`requirements.0.skill_id`): el formulario
 * solo necesita el campo raíz, con su nombre de dominio.
 */
export function fromWireFieldKey(key: string): string {
  const root = key.split('.')[0] ?? key
  return FIELD_ALIASES[root] ?? root
}

// ---------------------------------------------------------------------------
// 002 · Postulaciones
//
// La parte de 002 coincide con el contrato real (`types.gen.ts`, T-FE-27.03).
// Los campos y endpoints de 003 y 004 aún no están en el `/openapi.json` del
// backend, así que se tipan con `applications.mock.gen.ts`, que es un
// superconjunto aditivo del contrato real. Cuando el backend los publique, este
// alias vuelve a `Schemas` y se borra el mock. Desde la spec 002 v0.5 la única
// cuenta es la de GitHub: GitLab salió del MVP y del contrato.
// ---------------------------------------------------------------------------

type AppSchemas = ApplicationComponents['schemas']

export type ApplicationStage = AppSchemas['ApplicationStage']
export type CandidateVisibleStage = AppSchemas['CandidateVisibleStage']
export type RejectionReason = AppSchemas['RejectionReason']
export type PreferredLanguage = AppSchemas['PreferredLanguage']
/** Etapas a las que se puede avanzar con `/stage`; `rejected` va por `/reject`. */
export type AdvanceStage = AppSchemas['StageChangeRequest']['stage']
export type DeclaredSkill = AppSchemas['DeclaredSkill']

export type AnalysisStatus = AppSchemas['AnalysisStatus']
export type AnalysisError = AppSchemas['AnalysisError']
export type OwnershipStatus = AppSchemas['OwnershipStatus']
export type OwnershipCheckResult = AppSchemas['OwnershipCheckResult']
export type EvidenceLevel = AppSchemas['EvidenceLevel']

/** Habilidad tal como la devuelve el perfil verificado: sin `id`. */
export interface VerifiedProfileSkill {
  slug: string
  name: string
  category: SkillCategory
}

export type DeclaredOnlySkill = VerifiedProfileSkill

export interface SkillEvidence {
  repositoryFullName: string
  repositoryUrl: string
  /** `null` si la prueba es un lenguaje (spec 003 §7). */
  filePath: string | null
  evidenceUrl: string
}

export interface DetectedSkillCandidate {
  skill: VerifiedProfileSkill
  evidenceLevel: EvidenceLevel
  /** `null` mientras la cuenta no esté verificada (CA-F1-03-04). */
  verifiedEvidenceLevel: EvidenceLevel | null
  repositoryCount: number
  lastActivityAt: string | null
}

export interface DetectedSkillRecruiter extends DetectedSkillCandidate {
  evidence: SkillEvidence[]
}

export interface VerifiedProfileAccountCandidate {
  ownershipStatus: OwnershipStatus
}

export interface VerifiedProfileAccountRecruiter extends VerifiedProfileAccountCandidate {
  username: string
  ownershipVerifiedAt: string | null
}

export interface VerifiedProfileCandidate {
  account: VerifiedProfileAccountCandidate | null
  detectedSkills: DetectedSkillCandidate[]
  declaredOnlySkills: DeclaredOnlySkill[]
}

export interface VerifiedProfileRecruiter {
  account: VerifiedProfileAccountRecruiter | null
  detectedSkills: DetectedSkillRecruiter[]
  declaredOnlySkills: DeclaredOnlySkill[]
}

export interface OwnershipCheck {
  result: OwnershipCheckResult
}

/** Lo que escribe el candidato. Los usuarios vacíos llegan como `''`. */
export interface ApplicationCreateRequest {
  candidateName: string
  candidateEmail: string
  githubUsername: string
  declaredSkillIds: string[]
  preferredLanguage: PreferredLanguage
  repoAnalysisConsent: boolean
}

export interface ApplicationCreated {
  applicationId: string
  trackingToken: string
  jobOpening: { id: string; title: string }
  ownershipChallengeCode: string | null
}

export interface ApplicationJobOpening {
  id: string
  title: string
  status: JobPostingStatus
}

export interface ApplicationTracking {
  jobOpening: ApplicationJobOpening
  appliedAt: string
  stage: CandidateVisibleStage
  declaredSkills: DeclaredSkill[]
  analysisStatus: AnalysisStatus
  analysisError: AnalysisError | null
  ownershipChallengeCode: string | null
  verifiedProfile: VerifiedProfileCandidate
  /** F6 · `null` hasta que el reclutador publica (RF-F6-04.3). */
  feedback: PublishedFeedback | null
}

export interface OwnershipVerificationResponse extends ApplicationTracking {
  /** `null` si no se llamó a GitHub (spec 003 §11.4). */
  ownershipCheck: OwnershipCheck | null
}

// ---------------------------------------------------------------------------
// 005 · Retroalimentación al candidato descartado (F6)
//
// PROVISIONALES (T-FE-108, plan 005 §4.1): el backend de la 005 aún no publica
// su contrato; los enums salen de `pendingContract.ts` (T-FE-113). Se derivan
// de `types.gen.ts` en T-FE-139/T-FE-140. Ningún tipo de F6 lleva la nota interna
// (RF-F6-02.8): sigue solo en `ApplicationDetail.rejectionInternalNote`.
// ---------------------------------------------------------------------------

export type FeedbackSource = AppSchemas['FeedbackSource']
export type FeedbackFallbackReason = AppSchemas['FeedbackFallbackReason']

/** Bloque `feedback` del detalle del reclutador. `text = null` es el fallo total. */
export interface RecruiterFeedback {
  text: string | null
  source: FeedbackSource | null
  fallbackReason: FeedbackFallbackReason | null
  generatedWithoutAnalysis: boolean
  learningPathShortened: boolean
  generatedAt: string | null
  edited: boolean
  publishedAt: string | null
}

/** Lo único que ve el candidato (RF-F6-04.10). */
export interface PublishedFeedback {
  text: string
  publishedAt: string
}

export interface SaveFeedbackRequest {
  text: string
}

export interface PublishFeedbackRequest {
  text: string
}

export interface GenerateFeedbackRequest {
  discardEdits: boolean
}

// ---------------------------------------------------------------------------
// 004 · Matching explicable (F3)
//
// Derivados del contrato SIMULADO ampliado con F3 (T-FE-81, spec 004 §8). En la
// Fase 7 de la 004 (T-FE-102) pasan a `types.gen.ts`, como el resto de AppSchemas.
// `null` significa "todavía sin calcular", nunca "sin encaje" (CA-F3-02-05).
// ---------------------------------------------------------------------------

export type ApplicationSort = AppSchemas['ApplicationSort']
export type MatchExplanation = AppSchemas['MatchExplanation']

export interface FitCoverageCount {
  covered: number
  total: number
}

export interface FitRequirement {
  skill: VerifiedProfileSkill
  requirementType: AppSchemas['RequirementType']
  status: MatchExplanation
  repositoryCount: number
  lastActivityAt: string | null
  evidenceCount: number
  unverifiedEvidenceCount: number
  /** Como mucho 5, en el orden de la API (spec §7.1); el cliente no reordena. */
  evidence: SkillEvidence[]
}

export interface ApplicationFit {
  score: number
  coversAllRequiredSkills: boolean
  computedAt: string
  required: FitCoverageCount
  preferred: FitCoverageCount
  requirements: FitRequirement[]
}

export interface ApplicationSummary {
  id: string
  candidateName: string
  createdAt: string
  stage: ApplicationStage
  githubUsername: string | null
  analysisStatus: AnalysisStatus
  fitScore: number | null
  coversAllRequiredSkills: boolean | null
  /** F6 · lo calcula el servidor con su reloj; el cliente no repite la regla (D-FE-64). */
  feedbackOverdue: boolean
}

export interface ApplicationDetail extends ApplicationSummary {
  jobOpening: ApplicationJobOpening
  candidateEmail: string
  repoAnalysisConsent: boolean
  preferredLanguage: PreferredLanguage
  declaredSkills: DeclaredSkill[]
  rejectionReasons: RejectionReason[]
  rejectionInternalNote: string | null
  updatedAt: string
  analysisError: AnalysisError | null
  analysisFinishedAt: string | null
  verifiedProfile: VerifiedProfileRecruiter
  fit: ApplicationFit | null
  /** F6 · `null` si la postulación no está `rejected`. */
  feedback: RecruiterFeedback | null
}

export interface ApplicationPage {
  items: ApplicationSummary[]
  page: number
  pageSize: number
  total: number
}

export interface RejectApplicationRequest {
  reasons: RejectionReason[]
  internalNote: string
}

/** Un usuario vacío o con solo espacios no se indica, igual que en la API. */
function usernameOrNull(value: string): string | null {
  const trimmed = value.trim()
  return trimmed === '' ? null : trimmed
}

/**
 * Sin ninguna cuenta no hay repositorios que analizar, así que el
 * consentimiento viaja en `false` aunque la casilla se marcara antes.
 */
export function toWireApplicationCreate(
  body: ApplicationCreateRequest,
): AppSchemas['ApplicationCreate'] {
  const github = usernameOrNull(body.githubUsername)

  return {
    candidate_name: body.candidateName,
    candidate_email: body.candidateEmail,
    github_username: github,
    declared_skill_ids: body.declaredSkillIds,
    preferred_language: body.preferredLanguage,
    repo_analysis_consent: github !== null ? body.repoAnalysisConsent : false,
  }
}

export function fromWireApplicationCreated(
  created: AppSchemas['ApplicationCreated'],
): ApplicationCreated {
  return {
    applicationId: created.application_id,
    trackingToken: created.tracking_token,
    jobOpening: { id: created.job_opening.id, title: created.job_opening.title },
    ownershipChallengeCode: created.ownership_challenge_code ?? null,
  }
}

function fromWireProfileSkill(
  skill: AppSchemas['VerifiedProfileSkillRef'],
): VerifiedProfileSkill {
  return { slug: skill.slug, name: skill.name, category: skill.category }
}

function fromWireEvidence(evidence: AppSchemas['SkillEvidence']): SkillEvidence {
  return {
    repositoryFullName: evidence.repository_full_name,
    repositoryUrl: evidence.repository_url,
    filePath: evidence.file_path,
    evidenceUrl: evidence.evidence_url,
  }
}

/**
 * El candidato nunca recibe usuarios, fechas de verificación ni evidencia:
 * se construye solo con los campos que acepta la variante de §11.2.
 */
/**
 * Sin análisis en el backend (antes de 003) no hay análisis que mostrar:
 * `not_applicable` pinta las declaradas y nunca la marca de "provisional".
 */
const NO_ANALYSIS: AnalysisStatus = 'not_applicable'

const EMPTY_PROFILE = { account: null, detected_skills: [], declared_only_skills: [] }

export function fromWireVerifiedProfileCandidate(
  profile: AppSchemas['VerifiedProfileCandidate'] = EMPTY_PROFILE,
): VerifiedProfileCandidate {
  return {
    account: profile.account ? { ownershipStatus: profile.account.ownership_status } : null,
    detectedSkills: profile.detected_skills.map((detected) => ({
      skill: fromWireProfileSkill(detected.skill),
      evidenceLevel: detected.evidence_level,
      verifiedEvidenceLevel: detected.verified_evidence_level,
      repositoryCount: detected.repository_count,
      lastActivityAt: detected.last_activity_at ?? null,
    })),
    declaredOnlySkills: profile.declared_only_skills.map(fromWireProfileSkill),
  }
}

export function fromWireVerifiedProfileRecruiter(
  profile: AppSchemas['VerifiedProfileRecruiter'] = EMPTY_PROFILE,
): VerifiedProfileRecruiter {
  return {
    account: profile.account
      ? {
          username: profile.account.username,
          ownershipStatus: profile.account.ownership_status,
          ownershipVerifiedAt: profile.account.ownership_verified_at ?? null,
        }
      : null,
    detectedSkills: profile.detected_skills.map((detected) => ({
      skill: fromWireProfileSkill(detected.skill),
      evidenceLevel: detected.evidence_level,
      verifiedEvidenceLevel: detected.verified_evidence_level,
      repositoryCount: detected.repository_count,
      lastActivityAt: detected.last_activity_at ?? null,
      evidence: detected.evidence.map(fromWireEvidence),
    })),
    declaredOnlySkills: profile.declared_only_skills.map(fromWireProfileSkill),
  }
}

export function fromWireOwnershipCheck(
  check: AppSchemas['OwnershipCheck'] | null | undefined,
): OwnershipCheck | null {
  return check ? { result: check.result } : null
}

/** El contrato real la llama `TrackedJobOpening`; el dominio sigue con su nombre. */
function fromWireApplicationJobOpening(
  jobOpening: AppSchemas['TrackedJobOpening'],
): ApplicationJobOpening {
  return { id: jobOpening.id, title: jobOpening.title, status: jobOpening.status }
}

/**
 * Barrera del cliente para RF-F6-04.10 (CA-F6-04-10): del bloque del
 * seguimiento se copian SOLO `text` y `published_at`, aunque la API mandara
 * por error origen, avisos, nota o puntuación.
 */
function fromWirePublishedFeedback(
  feedback: AppSchemas['PublishedFeedback'] | null | undefined,
): PublishedFeedback | null {
  if (!feedback) return null
  return { text: feedback.text, publishedAt: feedback.published_at }
}

/** Sin el bloque (backend sin F6, o postulación no descartada): `null`. */
export function fromWireRecruiterFeedback(
  feedback: AppSchemas['RecruiterFeedback'] | null | undefined,
): RecruiterFeedback | null {
  if (!feedback) return null
  return {
    text: feedback.text ?? null,
    source: feedback.source ?? null,
    fallbackReason: feedback.fallback_reason ?? null,
    generatedWithoutAnalysis: feedback.generated_without_analysis,
    learningPathShortened: feedback.learning_path_shortened,
    generatedAt: feedback.generated_at ?? null,
    edited: feedback.edited,
    publishedAt: feedback.published_at ?? null,
  }
}

function fromWireTrackingBase(
  tracking: AppSchemas['ApplicationTracking'],
): ApplicationTracking {
  return {
    jobOpening: fromWireApplicationJobOpening(tracking.job_opening),
    appliedAt: tracking.applied_at,
    stage: tracking.stage,
    declaredSkills: tracking.declared_skills.map(({ slug, name }) => ({ slug, name })),
    analysisStatus: tracking.analysis_status ?? NO_ANALYSIS,
    analysisError: tracking.analysis_error ?? null,
    ownershipChallengeCode: tracking.ownership_challenge_code ?? null,
    verifiedProfile: fromWireVerifiedProfileCandidate(tracking.verified_profile),
    feedback: fromWirePublishedFeedback(tracking.feedback),
  }
}

export function fromWireTracking(tracking: AppSchemas['ApplicationTracking']): ApplicationTracking {
  return fromWireTrackingBase(tracking)
}

export function fromWireOwnershipVerification(
  response: AppSchemas['OwnershipVerificationResponse'],
): OwnershipVerificationResponse {
  return {
    ...fromWireTrackingBase(response),
    ownershipCheck: fromWireOwnershipCheck(response.ownership_check),
  }
}

export function fromWireApplicationSummary(
  summary: AppSchemas['ApplicationSummary'],
): ApplicationSummary {
  return {
    id: summary.id,
    candidateName: summary.candidate_name,
    createdAt: summary.created_at,
    stage: summary.stage,
    githubUsername: summary.github_username ?? null,
    analysisStatus: summary.analysis_status,
    fitScore: summary.fit_score ?? null,
    coversAllRequiredSkills: summary.covers_all_required_skills ?? null,
    feedbackOverdue: summary.feedback_overdue ?? false,
  }
}

function fromWireFitRequirement(requirement: AppSchemas['FitRequirement']): FitRequirement {
  return {
    skill: fromWireProfileSkill(requirement.skill),
    requirementType: requirement.requirement_type,
    status: requirement.status,
    repositoryCount: requirement.repository_count,
    lastActivityAt: requirement.last_activity_at ?? null,
    evidenceCount: requirement.evidence_count,
    unverifiedEvidenceCount: requirement.unverified_evidence_count,
    evidence: requirement.evidence.map(fromWireEvidence),
  }
}

/** El orden de `requirements` y de `evidence` es el de la API: no se reordena (spec §7.1). */
export function fromWireFit(fit: AppSchemas['ApplicationFit'] | null | undefined): ApplicationFit | null {
  if (!fit) return null
  return {
    score: fit.score,
    coversAllRequiredSkills: fit.covers_all_required_skills,
    computedAt: fit.computed_at,
    required: { covered: fit.required.covered, total: fit.required.total },
    preferred: { covered: fit.preferred.covered, total: fit.preferred.total },
    requirements: fit.requirements.map(fromWireFitRequirement),
  }
}

export function fromWireApplicationDetail(
  detail: AppSchemas['ApplicationDetail'],
): ApplicationDetail {
  return {
    id: detail.id,
    jobOpening: fromWireApplicationJobOpening(detail.job_opening),
    candidateName: detail.candidate_name,
    candidateEmail: detail.candidate_email,
    githubUsername: detail.github_username ?? null,
    repoAnalysisConsent: detail.repo_analysis_consent,
    preferredLanguage: detail.preferred_language,
    stage: detail.stage,
    declaredSkills: detail.declared_skills.map(({ slug, name }) => ({ slug, name })),
    rejectionReasons: detail.rejection_reasons,
    rejectionInternalNote: detail.rejection_internal_note ?? null,
    createdAt: detail.created_at,
    updatedAt: detail.updated_at,
    analysisStatus: detail.analysis_status ?? NO_ANALYSIS,
    analysisError: detail.analysis_error ?? null,
    analysisFinishedAt: detail.analysis_finished_at ?? null,
    verifiedProfile: fromWireVerifiedProfileRecruiter(detail.verified_profile),
    fitScore: detail.fit_score ?? null,
    coversAllRequiredSkills: detail.covers_all_required_skills ?? null,
    fit: fromWireFit(detail.fit),
    feedbackOverdue: detail.feedback_overdue ?? false,
    feedback: fromWireRecruiterFeedback(detail.feedback),
  }
}

export function fromWireApplicationPage(
  page: AppSchemas['Page_ApplicationSummary_'],
): ApplicationPage {
  return {
    items: page.items.map(fromWireApplicationSummary),
    page: page.page,
    pageSize: page.page_size,
    total: page.total,
  }
}

export function toWireStageChange(stage: AdvanceStage): AppSchemas['StageChangeRequest'] {
  return { stage }
}

/** Motivos sin repetir (P-07) y nota recortada; vacía viaja como `null` (InternalNote). */
export function toWireReject(body: RejectApplicationRequest): AppSchemas['RejectRequest'] {
  const note = body.internalNote.trim()
  return {
    reasons: [...new Set(body.reasons)],
    internal_note: note === '' ? null : note,
  }
}

/** El texto viaja tal cual: el servidor valida y guarda exactamente lo enviado (RF-F6-04.4). */
export function toWireSaveFeedback(body: SaveFeedbackRequest): AppSchemas['SaveFeedbackRequest'] {
  return { text: body.text }
}

export function toWirePublishFeedback(
  body: PublishFeedbackRequest,
): AppSchemas['PublishFeedbackRequest'] {
  return { text: body.text }
}

export function toWireGenerateFeedback(
  body: GenerateFeedbackRequest,
): AppSchemas['GenerateFeedbackRequest'] {
  return { discard_edits: body.discardEdits }
}
