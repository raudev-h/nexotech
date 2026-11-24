import type { ApplicationFit } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'

export interface FitSummarySegment {
  kind: 'required' | 'preferred'
  key: TranslationKey
  covered: number
  total: number
}

/**
 * Segmentos del resumen: obligatorios y después deseables; sin deseables
 * (`preferred.total = 0`) se omite ese segmento (CA-F3-02-11). No muta `fit`.
 */
export function fitSummarySegments(fit: ApplicationFit): FitSummarySegment[] {
  const segments: FitSummarySegment[] = [
    { kind: 'required', key: 'fit.requiredSummary', ...fit.required },
  ]
  if (fit.preferred.total > 0) {
    segments.push({ kind: 'preferred', key: 'fit.preferredSummary', ...fit.preferred })
  }
  return segments
}
