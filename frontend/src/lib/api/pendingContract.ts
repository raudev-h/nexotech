import type { components } from './types.gen'

/**
 * Esquemas que el frontend ya usa pero que el `/openapi.json` del backend
 * todavía no expone: el perfil verificado y la verificación de propiedad de la
 * spec 003 (§11, v0.4), el encaje de la spec 004 (§8) y la retroalimentación
 * de la spec 005 (plan frontend 005 §3).
 *
 * Se escriben a mano, en `snake_case`, tal como los define la spec, y se
 * mezclan con `types.gen.ts` en `wire.ts`. No es un contrato simulado
 * (T-FE-27.05): cuando el backend publique estos campos, se regenera
 * `types.gen.ts`, se borra el esquema correspondiente de aquí y `tsc` señala
 * cualquier diferencia.
 *
 * v0.4: GitLab sale del MVP. La postulación tiene como mucho una cuenta, la
 * de GitHub, así que no hay `provider` y `account` es un objeto o `null`.
 */

type Generated = components['schemas']

// ---------------------------------------------------------------------------
// 003 · Perfil verificado (spec 003 §11)
// ---------------------------------------------------------------------------

export type AnalysisStatus = 'pending' | 'running' | 'completed' | 'failed' | 'not_applicable'
export type AnalysisError = 'no_public_repos' | 'rate_limited' | 'network_error' | 'unexpected_error'
export type OwnershipStatus = 'verified' | 'not_verified'
export type OwnershipCheckResult = 'verified' | 'code_not_found' | 'user_not_found' | 'unavailable'
export type EvidenceLevel = 'strong' | 'weak'

export interface VerifiedProfileSkillRef {
  slug: string
  name: string
  category: Generated['SkillCategory']
}

/** §11.1: sin `provider` desde la v0.4. */
export interface SkillEvidence {
  repository_full_name: string
  repository_url: string
  file_path: string
  evidence_url: string
}

export interface DetectedSkillCandidate {
  skill: VerifiedProfileSkillRef
  evidence_level: EvidenceLevel
  verified_evidence_level: EvidenceLevel
  repository_count: number
  last_activity_at: string | null
}

export interface DetectedSkillRecruiter extends DetectedSkillCandidate {
  evidence: SkillEvidence[]
}

/** §11.2: el candidato no recibe usuario ni fecha de verificación. */
export interface VerifiedProfileAccountCandidate {
  ownership_status: OwnershipStatus
}

export interface VerifiedProfileAccountRecruiter extends VerifiedProfileAccountCandidate {
  username: string
  ownership_verified_at: string | null
}

/** Siempre con esta forma, nunca `null` (H-21). Sin cuenta: `account: null`. */
export interface VerifiedProfileCandidate {
  account: VerifiedProfileAccountCandidate | null
  detected_skills: DetectedSkillCandidate[]
  declared_only_skills: VerifiedProfileSkillRef[]
}

export interface VerifiedProfileRecruiter {
  account: VerifiedProfileAccountRecruiter | null
  detected_skills: DetectedSkillRecruiter[]
  declared_only_skills: VerifiedProfileSkillRef[]
}

export interface OwnershipCheck {
  result: OwnershipCheckResult
}

// ---------------------------------------------------------------------------
// 004 · Matching explicable (spec 004 §8)
// ---------------------------------------------------------------------------

export type ApplicationSort = 'newest' | 'best_fit'
export type MatchExplanation = 'met' | 'partial' | 'declared' | 'no_evidence'

export interface FitCoverageCount {
  covered: number
  total: number
}

export interface FitRequirement {
  skill: VerifiedProfileSkillRef
  requirement_type: Generated['RequirementType']
  status: MatchExplanation
  repository_count: number
  last_activity_at: string | null
  evidence_count: number
  unverified_evidence_count: number
  evidence: SkillEvidence[]
}

export interface ApplicationFit {
  score: number
  covers_all_required_skills: boolean
  computed_at: string
  required: FitCoverageCount
  preferred: FitCoverageCount
  requirements: FitRequirement[]
}

// ---------------------------------------------------------------------------
// 005 · Retroalimentación al candidato descartado (plan frontend 005 §3)
//
// PROPUESTA del frontend (T-FE-113): no hay `backend/plan.md` de la 005 y las
// rutas pueden cambiar (plan §9, riesgo 1). Se sustituye por `types.gen.ts`
// en T-FE-139 a T-FE-141.
// ---------------------------------------------------------------------------

export type FeedbackSource = 'llm' | 'template'
export type FeedbackFallbackReason =
  | 'no_llm_configured'
  | 'llm_error'
  | 'llm_timeout'
  | 'output_rejected'

/** Bloque `feedback` del detalle (spec 005 §6, "Datos que añade la 005"). Sin la nota interna. */
export interface RecruiterFeedback {
  text: string | null
  source: FeedbackSource | null
  fallback_reason: FeedbackFallbackReason | null
  generated_without_analysis: boolean
  learning_path_shortened: boolean
  generated_at: string | null
  edited: boolean
  published_at: string | null
}

/** Lo único que recibe el seguimiento del candidato (RF-F6-04.10). */
export interface PublishedFeedback {
  text: string
  published_at: string
}

export interface SaveFeedbackRequest {
  text: string
}

export interface PublishFeedbackRequest {
  text: string
}

export interface GenerateFeedbackRequest {
  discard_edits: boolean
}

/**
 * Rutas de F6 que el `/openapi.json` real aún no expone. Las tres responden el
 * `ApplicationDetail` completo (D-FE-58). Errores de la spec 005 §10.
 */
export const PENDING_FEEDBACK_OPERATIONS = {
  save: {
    method: 'PUT',
    path: '/v1/recruiter/applications/{application_id}/feedback',
    body: 'SaveFeedbackRequest',
    response: 'ApplicationDetail',
    errors: {
      409: ['feedback_already_published', 'application_not_rejected'],
      422: ['validation_error', 'html_not_allowed'],
    },
  },
  generate: {
    method: 'POST',
    path: '/v1/recruiter/applications/{application_id}/feedback/generate',
    body: 'GenerateFeedbackRequest',
    response: 'ApplicationDetail',
    errors: {
      409: ['feedback_already_published', 'feedback_has_edits', 'application_not_rejected'],
      422: ['validation_error'],
    },
  },
  publish: {
    method: 'POST',
    path: '/v1/recruiter/applications/{application_id}/feedback/publish',
    body: 'PublishFeedbackRequest',
    response: 'ApplicationDetail',
    errors: {
      409: ['feedback_already_published', 'application_not_rejected'],
      422: ['validation_error', 'html_not_allowed'],
    },
  },
} as const satisfies Record<
  string,
  {
    method: 'PUT' | 'POST'
    path: string
    body: keyof PendingSchemas
    response: keyof PendingSchemas
    errors: Partial<Record<409 | 422, readonly string[]>>
  }
>

// ---------------------------------------------------------------------------
// Campos que 003, 004 y 005 añaden a los esquemas de 002 (spec 003 §11.3)
//
// Opcionales a propósito: el backend real todavía responde con la forma de
// 002, sin ellos. `wire.ts` les da un valor por defecto; si se leyeran como
// obligatorios, un `analysis_status` ausente tumba el listado del panel.
// ---------------------------------------------------------------------------

export type ApplicationCreated = Generated['ApplicationCreated'] & {
  ownership_challenge_code?: string | null
}

export type ApplicationTracking = Generated['ApplicationTracking'] & {
  analysis_status?: AnalysisStatus
  analysis_error?: AnalysisError | null
  ownership_challenge_code?: string | null
  verified_profile?: VerifiedProfileCandidate
  feedback?: PublishedFeedback | null
}

/** §11.4: el seguimiento más el resultado; `null` si no se llamó a GitHub. */
export type OwnershipVerificationResponse = ApplicationTracking & {
  ownership_check: OwnershipCheck | null
}

export type ApplicationSummary = Generated['ApplicationSummary'] & {
  analysis_status?: AnalysisStatus
  fit_score?: number | null
  covers_all_required_skills?: boolean | null
  feedback_overdue?: boolean
}

export type ApplicationDetail = Generated['ApplicationDetail'] & {
  analysis_status?: AnalysisStatus
  analysis_error?: AnalysisError | null
  analysis_finished_at?: string | null
  verified_profile?: VerifiedProfileRecruiter
  fit_score?: number | null
  covers_all_required_skills?: boolean | null
  fit?: ApplicationFit | null
  feedback_overdue?: boolean
  feedback?: RecruiterFeedback | null
}

export interface ApplicationPage extends Omit<Generated['Page_ApplicationSummary_'], 'items'> {
  items: ApplicationSummary[]
}

export interface PendingSchemas {
  AnalysisStatus: AnalysisStatus
  AnalysisError: AnalysisError
  OwnershipStatus: OwnershipStatus
  OwnershipCheckResult: OwnershipCheckResult
  EvidenceLevel: EvidenceLevel
  VerifiedProfileSkillRef: VerifiedProfileSkillRef
  SkillEvidence: SkillEvidence
  DetectedSkillCandidate: DetectedSkillCandidate
  DetectedSkillRecruiter: DetectedSkillRecruiter
  VerifiedProfileAccountCandidate: VerifiedProfileAccountCandidate
  VerifiedProfileAccountRecruiter: VerifiedProfileAccountRecruiter
  VerifiedProfileCandidate: VerifiedProfileCandidate
  VerifiedProfileRecruiter: VerifiedProfileRecruiter
  OwnershipCheck: OwnershipCheck
  OwnershipVerificationResponse: OwnershipVerificationResponse
  ApplicationSort: ApplicationSort
  MatchExplanation: MatchExplanation
  FitCoverageCount: FitCoverageCount
  FitRequirement: FitRequirement
  ApplicationFit: ApplicationFit
  FeedbackSource: FeedbackSource
  FeedbackFallbackReason: FeedbackFallbackReason
  RecruiterFeedback: RecruiterFeedback
  PublishedFeedback: PublishedFeedback
  SaveFeedbackRequest: SaveFeedbackRequest
  PublishFeedbackRequest: PublishFeedbackRequest
  GenerateFeedbackRequest: GenerateFeedbackRequest
  ApplicationCreated: ApplicationCreated
  ApplicationTracking: ApplicationTracking
  ApplicationSummary: ApplicationSummary
  ApplicationDetail: ApplicationDetail
  Page_ApplicationSummary_: ApplicationPage
}

/** `types.gen.ts` con los esquemas de arriba encima: lo que usan `wire.ts` y MSW. */
export type ApiSchemas = Omit<Generated, keyof PendingSchemas> & PendingSchemas

/** Mismo acceso que `components` de `types.gen.ts`: `ApiComponents['schemas'][X]`. */
export interface ApiComponents {
  schemas: ApiSchemas
}
