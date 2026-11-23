import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import { StageBadge } from './StageBadge'
import { REJECTION_REASON_KEYS, REJECTION_REASONS, STAGE_LABEL_KEYS } from './stageLabels'
import { STAGES } from './stageTransitions'

describe('etiquetas y badge de etapa (T-FE-24.01, RF-B-09)', () => {
  it('stageLabels cubre las cinco etapas y los cuatro motivos', () => {
    expect(Object.keys(STAGE_LABEL_KEYS).sort()).toEqual([...STAGES].sort())
    expect(REJECTION_REASONS).toEqual([
      'missing_required_skills',
      'seniority_mismatch',
      'position_filled',
      'other',
    ])
    expect(Object.keys(REJECTION_REASON_KEYS).sort()).toEqual([...REJECTION_REASONS].sort())

    for (const locale of ['es', 'en'] as const) {
      for (const key of [...Object.values(STAGE_LABEL_KEYS), ...Object.values(REJECTION_REASON_KEYS)]) {
        expect(translate(locale, key), key).not.toBe(key)
      }
    }
  })

  it.each(
    (['es', 'en'] as const).flatMap((locale) => STAGES.map((stage) => [locale, stage] as const)),
  )('en %s la etapa %s muestra su texto visible', (locale: Locale, stage) => {
    render(
      <I18nProvider initialLocale={locale}>
        <StageBadge stage={stage} />
      </I18nProvider>,
    )

    const badge = screen.getByText(translate(locale, STAGE_LABEL_KEYS[stage]))
    expect(badge).toBeVisible()
    expect(badge).toHaveAttribute('data-stage', stage)
  })

  it('cada etapa tiene un texto distinto: el color no es la única pista', () => {
    for (const locale of ['es', 'en'] as const) {
      const texts = STAGES.map((stage) => translate(locale, STAGE_LABEL_KEYS[stage]))
      expect(new Set(texts).size).toBe(STAGES.length)
    }
  })
})
