import type { components } from './types.gen'

/**
 * Esquemas que el frontend ya usa pero que el `/openapi.json` del backend
 * todavía no expone: el encaje de la spec 004 (§8). Los de la spec 003 ya los
 * publica el backend y aquí solo se renombran.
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
// Campos que 004 añade a los esquemas de postulación (spec 004 §8)
//
// Opcionales a propósito: el backend todavía no los publica. `wire.ts` les da
// un valor por defecto.
//
// El backend de la 004 ya los publica con otra forma (backend/plan.md §6.3):
// hasta T-FE-101/102, los tipos de aquí sustituyen a los generados (`Omit`)
// en lugar de intersectarse con ellos.
// ---------------------------------------------------------------------------

export type ApplicationCreated = Generated['ApplicationCreated']

export type ApplicationTracking = Generated['ApplicationTracking']

/** §11.4: el seguimiento más el resultado; `null` si no se llamó a GitHub. */
export type OwnershipVerificationResponse = Generated['OwnershipVerification']

export type ApplicationSummary = Omit<
  Generated['ApplicationSummary'],
  'fit_score' | 'covers_all_required_skills'
> & {
  fit_score?: number | null
  covers_all_required_skills?: boolean | null
}

export type ApplicationDetail = Omit<Generated['ApplicationDetail'], 'fit'> & {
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
