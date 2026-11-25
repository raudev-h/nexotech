import type { components } from './types.gen'

/**
 * Capa de nombres sobre `types.gen.ts`. Las specs 003, 004 y 005 ya están en el
 * `/openapi.json` del backend: aquí solo se les da el nombre que usa el
 * frontend, así que nada de este archivo está escrito a mano frente al
 * contrato. Si el backend cambia un esquema, `npm run generate:api` y `tsc`
 * señalan la diferencia.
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
// ---------------------------------------------------------------------------

// Publicados por el backend (T-FE-139): alias de `types.gen.ts`.
export type FeedbackSource = Generated['FeedbackSource']
export type FeedbackFallbackReason = Generated['FeedbackFallbackReason']
/** Bloque `feedback` del detalle (spec 005 §6). Sin la nota interna. */
export type RecruiterFeedback = Generated['RecruiterFeedback']
/** Lo único que recibe el seguimiento del candidato (RF-F6-04.10). */
export type PublishedFeedback = Generated['PublishedFeedback']
export type SaveFeedbackRequest = Generated['FeedbackTextRequest']
export type PublishFeedbackRequest = Generated['FeedbackTextRequest']
export type GenerateFeedbackRequest = Generated['FeedbackGenerateRequest']

// ---------------------------------------------------------------------------
// Esquemas de postulación: los del backend, con los nombres del frontend.
// ---------------------------------------------------------------------------

export type ApplicationCreated = Generated['ApplicationCreated']

export type ApplicationTracking = Generated['ApplicationTracking']

/**
 * §11.4: el seguimiento más el resultado; `null` si no se llamó a GitHub.
 * Lleva el mismo `feedback` publicado que el seguimiento (005, RF-F6-04.10).
 */
export type OwnershipVerificationResponse = Generated['OwnershipVerification']

export type ApplicationSummary = Generated['ApplicationSummary']

export type ApplicationDetail = Generated['ApplicationDetail']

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
