import { describe, expect, it } from 'vitest'
import type { FeedbackFallbackReason } from '../../lib/api/wire'
import { recruiterFeedback } from './feedbackTestFixtures'
import { feedbackNoticeKeys } from './feedbackNoticeKeys'

const REASONS: FeedbackFallbackReason[] = [
  'no_llm_configured',
  'llm_error',
  'llm_timeout',
  'output_rejected',
]

describe('feedbackNoticeKeys (T-FE-111)', () => {
  it.each(REASONS)('CA-F6-02-12 fallbackReason %s da su clave', (reason) => {
    expect(
      feedbackNoticeKeys(recruiterFeedback({ source: 'template', fallbackReason: reason })),
    ).toEqual([`feedback.notices.fallback.${reason}`])
  })

  it('source = llm sin otras marcas da una lista vacía', () => {
    expect(feedbackNoticeKeys(recruiterFeedback())).toEqual([])
  })

  it('CA-F6-02-13 sin análisis de F1 da su aviso', () => {
    expect(feedbackNoticeKeys(recruiterFeedback({ generatedWithoutAnalysis: true }))).toEqual([
      'feedback.notices.withoutAnalysis',
    ])
  })

  it('CA-F6-03-04 ruta acortada da su aviso', () => {
    expect(feedbackNoticeKeys(recruiterFeedback({ learningPathShortened: true }))).toEqual([
      'feedback.notices.learningPathShortened',
    ])
  })

  it('CA-F6-02-14 las tres marcas salen en orden fijo: origen, sin F1, ruta acortada', () => {
    expect(
      feedbackNoticeKeys(
        recruiterFeedback({
          source: 'template',
          fallbackReason: 'llm_timeout',
          generatedWithoutAnalysis: true,
          learningPathShortened: true,
        }),
      ),
    ).toEqual([
      'feedback.notices.fallback.llm_timeout',
      'feedback.notices.withoutAnalysis',
      'feedback.notices.learningPathShortened',
    ])
  })

  it('RF-F6-04.12 con publishedAt la lista siempre está vacía', () => {
    expect(
      feedbackNoticeKeys(
        recruiterFeedback({
          source: 'template',
          fallbackReason: 'llm_error',
          generatedWithoutAnalysis: true,
          learningPathShortened: true,
          publishedAt: '2026-11-24T12:00:00Z',
        }),
      ),
    ).toEqual([])
  })
})
