import type { ApiFailure } from '../../lib/api/errors'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import type { TranslationKey } from '../i18n/i18n'

/** Errores con sentido al cambiar de etapa o descartar; el resto, `unknown`. */
export const ACTION_ERROR_CODES = [
  'invalid_stage_transition',
  'application_not_found',
  'rejection_reason_required',
  'html_not_allowed',
  'validation_error',
  'service_unavailable',
  'network',
] as const satisfies readonly ErrorMessageCode[]

/**
 * Error de `/stage` o `/reject` → texto (plan §8, T-FE-26.01).
 *
 * `duplicate_value` en `reasons` (backend P-07) tiene su texto aunque en la
 * práctica no ocurre: los motivos viajan en un `Set`. `html_not_allowed` llega
 * cuando la nota interna lleva etiquetas HTML.
 */
export function rejectErrorKey(failure: Pick<ApiFailure, 'code' | 'fieldErrors'>): TranslationKey {
  if (failure.code === 'validation_error' && failure.fieldErrors?.reasons?.includes('duplicate_value')) {
    return 'recruiterApplications.rejectDialog.duplicateReason'
  }
  return errorMessageKey(failure.code, ACTION_ERROR_CODES)
}
