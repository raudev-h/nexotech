import type { MatchExplanation } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'

const STATUS_KEYS: Record<MatchExplanation, TranslationKey> = {
  met: 'fit.statusMet',
  partial: 'fit.statusPartial',
  declared: 'fit.statusDeclared',
  no_evidence: 'fit.statusNoEvidence',
}

/** Etiqueta del estado de un requisito; el estado lo decide el backend (D-FE-45). */
export function fitStatusLabelKey(status: MatchExplanation): TranslationKey {
  return STATUS_KEYS[status]
}
