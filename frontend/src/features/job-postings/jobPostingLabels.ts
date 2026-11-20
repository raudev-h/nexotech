import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import type { TranslationKey } from '../i18n/i18n'
import type { JobPostingStatus } from './panelApi'

export { levelKeys, modalityKeys } from '../../components/ui/jobPostingLabelKeys'

/** Una vacante cerrada no admite cambios (CA-03-11). */
export function canEditJobPosting(status: JobPostingStatus): boolean {
  return status === 'draft' || status === 'published'
}

export interface JobPostingActions {
  publish: boolean
  close: boolean
  delete: boolean
}

/**
 * Acciones de ciclo de vida válidas por estado: `draft` → `published` → `closed`,
 * sin vuelta atrás, y solo se eliminan borradores (CA-04-01, CA-04-03, CA-04-04).
 */
export function jobPostingActions(status: JobPostingStatus): JobPostingActions {
  return {
    publish: status === 'draft',
    close: status === 'published',
    delete: status === 'draft',
  }
}

const JOB_POSTING_ERROR_CODES = [
  'job_opening_not_found',
  'job_opening_not_editable',
  'job_opening_not_deletable',
  'invalid_status_transition',
  'service_unavailable',
  'network',
  'authentication_required',
] as const satisfies readonly ErrorMessageCode[]

export function jobPostingErrorKey(code: string): TranslationKey {
  return errorMessageKey(code, JOB_POSTING_ERROR_CODES)
}
