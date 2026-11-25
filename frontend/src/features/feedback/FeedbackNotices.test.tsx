import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { FeedbackFallbackReason, RecruiterFeedback } from '../../lib/api/wire'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'
import { FeedbackNotices } from './FeedbackNotices'
import { recruiterFeedback } from './feedbackTestFixtures'
import { renderInLocale } from './feedbackRenderHelpers'

const LOCALES: Locale[] = ['es', 'en']
const REASONS: FeedbackFallbackReason[] = [
  'no_llm_configured',
  'llm_error',
  'llm_timeout',
  'output_rejected',
]

function itemsText(): string[] {
  const list = screen.queryByRole('list')
  if (!list) return []
  return within(list)
    .getAllByRole('listitem')
    .map((item) => item.textContent ?? '')
}

/** Todas las combinaciones de las tres marcas: origen (con o sin motivo), sin F1 y ruta. */
const COMBINATIONS: { label: string; feedback: Partial<RecruiterFeedback>; keys: TranslationKey[] }[] =
  [null, ...REASONS].flatMap((reason) =>
    [false, true].flatMap((withoutAnalysis) =>
      [false, true].map((shortened) => {
        const keys: TranslationKey[] = []
        if (reason) keys.push(`feedback.notices.fallback.${reason}`)
        if (withoutAnalysis) keys.push('feedback.notices.withoutAnalysis')
        if (shortened) keys.push('feedback.notices.learningPathShortened')
        return {
          label: `${reason ?? 'llm'} / sinF1=${withoutAnalysis} / ruta=${shortened}`,
          feedback: {
            source: reason ? 'template' : 'llm',
            fallbackReason: reason,
            generatedWithoutAnalysis: withoutAnalysis,
            learningPathShortened: shortened,
          },
          keys,
        }
      }),
    ),
  )

describe('FeedbackNotices (T-FE-120)', () => {
  it('cubre las 20 combinaciones', () => {
    expect(COMBINATIONS).toHaveLength(20)
  })

  describe.each(LOCALES)('en %s', (locale) => {
    it.each(COMBINATIONS)(
      'CA-F6-02-12, 13, 14, CA-F6-03-04 · $label',
      ({ feedback, keys }) => {
        renderInLocale(<FeedbackNotices feedback={recruiterFeedback(feedback)} />, locale)

        expect(itemsText()).toEqual(keys.map((key) => translate(locale, key)))
      },
    )
  })

  it('sin avisos no pinta nada', () => {
    const { container } = renderInLocale(<FeedbackNotices feedback={recruiterFeedback()} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('RF-F6-04.12 con la retroalimentación publicada no pinta ningún aviso', () => {
    const { container } = renderInLocale(
      <FeedbackNotices
        feedback={recruiterFeedback({
          source: 'template',
          fallbackReason: 'llm_error',
          generatedWithoutAnalysis: true,
          publishedAt: '2026-11-24T12:00:00Z',
        })}
      />,
    )
    expect(container).toBeEmptyDOMElement()
  })

  it.each(LOCALES)(
    'RF-F6-02.17 el aviso de output_rejected no dice qué regla falló (%s)',
    (locale) => {
      renderInLocale(
        <FeedbackNotices
          feedback={recruiterFeedback({ source: 'template', fallbackReason: 'output_rejected' })}
        />,
        locale,
      )
      const text = itemsText().join(' ').toLowerCase()

      expect(text).not.toMatch(/url|enlace|link|habilidad|skill|json|longitud|length|caracteres|characters/)
    },
  )

  it('los avisos son texto visible, no solo color', () => {
    renderInLocale(<FeedbackNotices feedback={recruiterFeedback({ learningPathShortened: true })} />)
    const item = screen.getByText(translate('es', 'feedback.notices.learningPathShortened'))
    expect(item).toBeVisible()
    expect(item).not.toHaveClass('sr-only')
  })
})
