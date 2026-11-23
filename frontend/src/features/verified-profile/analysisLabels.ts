import type { CodeHostProvider } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'

export const ANALYSIS_STATUSES = [
  'pending',
  'running',
  'completed',
  'failed',
  'not_applicable',
] as const
export type AnalysisStatus = (typeof ANALYSIS_STATUSES)[number]

export const ANALYSIS_ERROR_CODES = [
  'no_public_repos',
  'rate_limited',
  'network_error',
  'unexpected_error',
] as const
export type AnalysisError = (typeof ANALYSIS_ERROR_CODES)[number]

export const OWNERSHIP_CHECK_RESULTS = [
  'verified',
  'code_not_found',
  'user_not_found',
  'unavailable',
] as const
export type OwnershipCheckResult = (typeof OWNERSHIP_CHECK_RESULTS)[number]

export const OWNERSHIP_STATUSES = ['verified', 'not_verified'] as const
export type OwnershipStatus = (typeof OWNERSHIP_STATUSES)[number]

export type EvidenceLevel = 'strong' | 'weak'

const ANALYSIS_STATUS_KEYS = {
  pending: 'analysis.status.pending',
  running: 'analysis.status.running',
  completed: 'analysis.status.completed',
  failed: 'analysis.status.failed',
  not_applicable: 'analysis.status.not_applicable',
} as const satisfies Record<AnalysisStatus, TranslationKey>

const ANALYSIS_ERROR_KEYS = {
  no_public_repos: 'analysis.error.no_public_repos',
  rate_limited: 'analysis.error.rate_limited',
  network_error: 'analysis.error.network_error',
  unexpected_error: 'analysis.error.unexpected_error',
} as const satisfies Record<AnalysisError, TranslationKey>

const EVIDENCE_LEVEL_KEYS = {
  strong: 'verifiedProfile.evidenceLevel.strong',
  weak: 'verifiedProfile.evidenceLevel.weak',
} as const satisfies Record<EvidenceLevel, TranslationKey>

const OWNERSHIP_CHECK_KEYS = {
  verified: 'ownershipVerification.check.verified',
  code_not_found: 'ownershipVerification.check.code_not_found',
  user_not_found: 'ownershipVerification.check.user_not_found',
  unavailable: 'ownershipVerification.check.unavailable',
} as const satisfies Record<OwnershipCheckResult, TranslationKey>

const OWNERSHIP_STATUS_KEYS = {
  verified: 'ownershipVerification.status.verified',
  not_verified: 'ownershipVerification.status.notVerified',
} as const satisfies Record<OwnershipStatus, TranslationKey>

const CODE_HOST_PROVIDER_KEYS = {
  github: 'verifiedProfile.provider.github',
  gitlab: 'verifiedProfile.provider.gitlab',
} as const satisfies Record<CodeHostProvider, TranslationKey>

export function analysisStatusKey(status: AnalysisStatus): TranslationKey {
  return ANALYSIS_STATUS_KEYS[status]
}

export function analysisErrorKey(error: AnalysisError): TranslationKey {
  return ANALYSIS_ERROR_KEYS[error]
}

export function evidenceLevelKey(level: EvidenceLevel): TranslationKey {
  return EVIDENCE_LEVEL_KEYS[level]
}

export function ownershipCheckKey(result: OwnershipCheckResult): TranslationKey {
  return OWNERSHIP_CHECK_KEYS[result]
}

export function ownershipStatusKey(status: OwnershipStatus): TranslationKey {
  return OWNERSHIP_STATUS_KEYS[status]
}

export function codeHostProviderKey(provider: CodeHostProvider): TranslationKey {
  return CODE_HOST_PROVIDER_KEYS[provider]
}

export function noEvidenceKey(): TranslationKey {
  return 'verifiedProfile.noEvidence'
}
