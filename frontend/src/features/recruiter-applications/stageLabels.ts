import type { RejectionReason } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'
import type { Stage } from './stageTransitions'

/** Etapa real del panel → texto (D-FE-29: el candidato tiene las suyas en `tracking.*`). */
export const STAGE_LABEL_KEYS: Record<Stage, TranslationKey> = {
  received: 'recruiterApplications.stages.received',
  in_review: 'recruiterApplications.stages.in_review',
  interview: 'recruiterApplications.stages.interview',
  offer: 'recruiterApplications.stages.offer',
  rejected: 'recruiterApplications.stages.rejected',
}

/** Motivos de descarte en el orden en que se ofrecen (spec §8). */
export const REJECTION_REASONS: readonly RejectionReason[] = [
  'missing_required_skills',
  'seniority_mismatch',
  'position_filled',
  'other',
]

export const REJECTION_REASON_KEYS: Record<RejectionReason, TranslationKey> = {
  missing_required_skills: 'recruiterApplications.rejectionReasons.missing_required_skills',
  seniority_mismatch: 'recruiterApplications.rejectionReasons.seniority_mismatch',
  position_filled: 'recruiterApplications.rejectionReasons.position_filled',
  other: 'recruiterApplications.rejectionReasons.other',
}
