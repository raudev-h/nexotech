import type { TranslationKey } from '../i18n/i18n'
import type { JobPostingDetail, JobPostingStatus } from './panelApi'

type Level = JobPostingDetail['level']
type Modality = JobPostingDetail['modality']

export const levelKeys: Record<Level, TranslationKey> = {
  junior: 'jobPosting.level.junior',
  semi_senior: 'jobPosting.level.semiSenior',
  senior: 'jobPosting.level.senior',
}

export const modalityKeys: Record<Modality, TranslationKey> = {
  remote: 'jobPosting.modality.remote',
  onsite: 'jobPosting.modality.onsite',
  hybrid: 'jobPosting.modality.hybrid',
}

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

export function jobPostingErrorKey(code: string): TranslationKey {
  switch (code) {
    case 'job_posting_not_found':
      return 'errors.jobPostingNotFound'
    case 'job_posting_not_editable':
      return 'errors.jobPostingNotEditable'
    case 'job_posting_transition_conflict':
      return 'errors.transitionConflict'
    case 'service_unavailable':
      return 'errors.serviceUnavailable'
    case 'network':
      return 'errors.network'
    case 'authentication_required':
      return 'errors.authenticationRequired'
    default:
      return 'errors.unknown'
  }
}
