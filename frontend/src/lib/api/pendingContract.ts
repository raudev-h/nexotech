import type { components } from './types.gen'

/**
 * Esquemas que el frontend ya usa pero que el `/openapi.json` del backend
 * todavía no expone: el perfil verificado y la verificación de propiedad de la
 * spec 003 (§11, v0.4) y el encaje de la spec 004 (§8).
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
// Campos que 003 y 004 añaden a los esquemas de 002 (spec 003 §11.3)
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
}

/** §11.4: el seguimiento más el resultado; `null` si no se llamó a GitHub. */
export type OwnershipVerificationResponse = ApplicationTracking & {
  ownership_check: OwnershipCheck | null
}

export type ApplicationSummary = Generated['ApplicationSummary'] & {
  analysis_status?: AnalysisStatus
  fit_score?: number | null
  covers_all_required_skills?: boolean | null
}

export type ApplicationDetail = Generated['ApplicationDetail'] & {
  analysis_status?: AnalysisStatus
  analysis_error?: AnalysisError | null
  analysis_finished_at?: string | null
  verified_profile?: VerifiedProfileRecruiter
  fit_score?: number | null
  covers_all_required_skills?: boolean | null
  fit?: ApplicationFit | null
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
