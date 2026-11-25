import type { components } from './types.gen'

/**
 * Esquemas que el frontend ya usa pero que el `/openapi.json` del backend
 * todavía no expone: la retroalimentación de la spec 005 (plan frontend 005 §3).
 * Los de las specs 003 y 004 ya los publica y aquí solo se renombran.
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
//
// El backend ya publica estos esquemas: son alias de `types.gen.ts` con los
// nombres que usa el frontend, para no tocar a quien los importa.
// ---------------------------------------------------------------------------

export type AnalysisStatus = Generated['AnalysisStatus']
export type AnalysisError = Generated['AnalysisError']
export type OwnershipStatus = Generated['OwnershipStatus']
export type OwnershipCheckResult = Generated['OwnershipCheckResult']
export type EvidenceLevel = Generated['EvidenceLevel']
export type VerifiedProfileSkillRef = Generated['ProfileSkill']
export type SkillEvidence = Generated['EvidenceItem']
export type DetectedSkillCandidate = Generated['CandidateDetectedSkill']
export type DetectedSkillRecruiter = Generated['RecruiterDetectedSkill']
export type VerifiedProfileAccountCandidate = Generated['CandidateAccount']
export type VerifiedProfileAccountRecruiter = Generated['RecruiterAccount']
export type VerifiedProfileCandidate = Generated['CandidateVerifiedProfile']
export type VerifiedProfileRecruiter = Generated['RecruiterVerifiedProfile']
export type OwnershipCheck = Generated['OwnershipCheck']

// ---------------------------------------------------------------------------
// 004 · Matching explicable (spec 004 §8)
//
// Publicados por el backend (T-FE-101): alias con los nombres del frontend.
// ---------------------------------------------------------------------------

export type ApplicationSort = Generated['ApplicationSort']
export type MatchExplanation = Generated['MatchExplanation']
export type FitCoverageCount = Generated['FitCount']
export type FitRequirement = Generated['FitRequirement']
export type ApplicationFit = Generated['FitDetail']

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
// Opcionales a propósito: el backend todavía no los publica. `wire.ts` les da
// un valor por defecto.
//
// El backend de la 004 ya los publica con otra forma (backend/plan.md §6.3):
// hasta T-FE-101/102, los tipos de aquí sustituyen a los generados (`Omit`)
// en lugar de intersectarse con ellos.
// ---------------------------------------------------------------------------

export type ApplicationCreated = Generated['ApplicationCreated']

export type ApplicationTracking = Generated['ApplicationTracking'] & {
  feedback?: PublishedFeedback | null
}

/**
 * §11.4: el seguimiento más el resultado; `null` si no se llamó a GitHub.
 * Lleva el mismo `feedback` publicado que el seguimiento (005, RF-F6-04.10).
 */
export type OwnershipVerificationResponse = Generated['OwnershipVerification'] & {
  feedback?: PublishedFeedback | null
}

export type ApplicationSummary = Generated['ApplicationSummary'] & {
  feedback_overdue?: boolean
}

export type ApplicationDetail = Generated['ApplicationDetail'] & {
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
