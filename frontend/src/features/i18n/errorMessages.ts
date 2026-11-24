import type { ApiFailureCode } from '../../lib/api/errors'
import type { TranslationKey } from './i18n'

/** Todo error que puede ver el usuario: los 27 `code` de la API, los locales y la caducidad. */
export type ErrorMessageCode = ApiFailureCode | 'sessionExpired'

/**
 * Catálogo único `code` → clave de traducción (CA-10-06). El `message` del
 * backend nunca se muestra: solo sirve para depurar.
 */
export const ERROR_MESSAGE_KEYS: Record<ErrorMessageCode, TranslationKey> = {
  invalid_credentials: 'errors.invalidCredentials',
  authentication_required: 'errors.authenticationRequired',
  too_many_attempts: 'errors.tooManyAttempts',
  validation_error: 'errors.validation',
  html_not_allowed: 'errors.htmlNotAllowed',
  job_opening_not_found: 'errors.jobPostingNotFound',
  job_opening_not_editable: 'errors.jobPostingNotEditable',
  job_opening_not_deletable: 'errors.jobPostingNotDeletable',
  invalid_status_transition: 'errors.transitionConflict',
  invalid_job_requirements: 'errors.invalidRequirements',
  service_unavailable: 'errors.serviceUnavailable',
  application_requires_evidence_source: 'errors.applicationRequiresEvidenceSource',
  repo_analysis_consent_required: 'errors.repoAnalysisConsentRequired',
  invalid_declared_skills: 'errors.invalidDeclaredSkills',
  invalid_code_host_accounts: 'errors.invalidCodeHostAccounts',
  code_host_unavailable: 'errors.codeHostUnavailable',
  application_already_exists: 'errors.applicationAlreadyExists',
  job_opening_not_accepting_applications: 'errors.jobOpeningNotAcceptingApplications',
  application_not_found: 'errors.applicationNotFound',
  invalid_stage_transition: 'errors.invalidStageTransition',
  rejection_reason_required: 'errors.rejectionReasonRequired',
  analysis_not_relaunchable: 'errors.analysisNotRelaunchable',
  application_has_no_accounts: 'errors.applicationHasNoAccounts',
  too_many_ownership_checks: 'errors.tooManyOwnershipChecks',
  feedback_already_published: 'errors.feedbackAlreadyPublished',
  feedback_has_edits: 'errors.feedbackHasEdits',
  application_not_rejected: 'errors.applicationNotRejected',
  network: 'errors.network',
  unknown: 'errors.unknown',
  sessionExpired: 'errors.sessionExpired',
}

export const ERROR_MESSAGE_CODES = Object.keys(ERROR_MESSAGE_KEYS) as ErrorMessageCode[]

function isErrorMessageCode(code: string): code is ErrorMessageCode {
  return Object.hasOwn(ERROR_MESSAGE_KEYS, code)
}

/**
 * Clave del texto de un error. Con `allowed`, los códigos que no tienen
 * sentido en esa pantalla se muestran como error inesperado.
 */
export function errorMessageKey(
  code: string,
  allowed?: readonly ErrorMessageCode[],
): TranslationKey {
  if (!isErrorMessageCode(code) || (allowed && !allowed.includes(code))) {
    return ERROR_MESSAGE_KEYS.unknown
  }

  return ERROR_MESSAGE_KEYS[code]
}
