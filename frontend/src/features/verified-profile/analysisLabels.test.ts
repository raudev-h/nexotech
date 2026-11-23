import { describe, expect, it } from 'vitest'
import {
  ANALYSIS_ERROR_CODES,
  ANALYSIS_STATUSES,
  OWNERSHIP_CHECK_RESULTS,
  analysisErrorKey,
  analysisStatusKey,
  evidenceLevelKey,
  noEvidenceKey,
  ownershipCheckKey,
  ownershipStatusKey,
} from './analysisLabels'
import { translate } from '../i18n/i18n'

const LABEL_KEYS = [
  ...ANALYSIS_STATUSES.map(analysisStatusKey),
  ...ANALYSIS_ERROR_CODES.map(analysisErrorKey),
  evidenceLevelKey('strong'),
  evidenceLevelKey('weak'),
  ...OWNERSHIP_CHECK_RESULTS.map(ownershipCheckKey),
  ownershipStatusKey('verified'),
  ownershipStatusKey('not_verified'),
  noEvidenceKey(),
]

describe('etiquetas puras del perfil verificado (T-FE-28)', () => {
  it('recorre todos los estados del análisis', () => {
    expect(ANALYSIS_STATUSES).toEqual([
      'pending',
      'running',
      'completed',
      'failed',
      'not_applicable',
    ])
  })

  it('recorre todos los motivos de fallo', () => {
    expect(ANALYSIS_ERROR_CODES).toEqual([
      'no_public_repos',
      'rate_limited',
      'network_error',
      'unexpected_error',
    ])
  })

  it('recorre los cuatro resultados de la comprobación de propiedad', () => {
    expect(OWNERSHIP_CHECK_RESULTS).toEqual([
      'verified',
      'code_not_found',
      'user_not_found',
      'unavailable',
    ])
  })

  it.each(LABEL_KEYS)('%s existe con texto en los dos idiomas', (key) => {
    for (const locale of ['es', 'en'] as const) {
      const text = translate(locale, key)
      expect(text).not.toBe(key)
      expect(text.trim()).not.toBe('')
    }
  })
})
