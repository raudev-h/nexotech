import type { ApiFailureCode } from '../../lib/api/errors'
import type { TranslationKey } from './i18n'

/** Todo error que puede ver el usuario: los 11 `code` de la API, los locales y la caducidad. */
export type ErrorMessageCode = ApiFailureCode | 'sessionExpired'

/**
 * Catálogo único `code` → clave de traducción (CA-07-06). El `message` del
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
