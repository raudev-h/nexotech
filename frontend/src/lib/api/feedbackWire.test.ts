import { describe, expectTypeOf, it } from 'vitest'
import type {
  ApplicationDetail,
  ApplicationSummary,
  ApplicationTracking,
  FeedbackFallbackReason,
  FeedbackSource,
  GenerateFeedbackRequest,
  PublishedFeedback,
  PublishFeedbackRequest,
  RecruiterFeedback,
  SaveFeedbackRequest,
} from './wire'

describe('tipos de dominio provisionales de F6 (T-FE-108)', () => {
  it('FeedbackSource y FeedbackFallbackReason son los enums del plan §4.1', () => {
    expectTypeOf<FeedbackSource>().toEqualTypeOf<'llm' | 'template'>()
    expectTypeOf<FeedbackFallbackReason>().toEqualTypeOf<
      'no_llm_configured' | 'llm_error' | 'llm_timeout' | 'output_rejected'
    >()
  })

  it('RecruiterFeedback tiene los campos del bloque feedback del detalle', () => {
    expectTypeOf<RecruiterFeedback>().toEqualTypeOf<{
      text: string | null
      source: FeedbackSource | null
      fallbackReason: FeedbackFallbackReason | null
      generatedWithoutAnalysis: boolean
      learningPathShortened: boolean
      generatedAt: string | null
      edited: boolean
      publishedAt: string | null
    }>()
  })

  it('RF-F6-02.8 ningún tipo de F6 lleva la nota interna', () => {
    expectTypeOf<RecruiterFeedback>().not.toHaveProperty('internalNote')
    expectTypeOf<PublishedFeedback>().not.toHaveProperty('internalNote')
  })

  it('RF-F6-04.10 PublishedFeedback solo tiene texto y fecha', () => {
    expectTypeOf<PublishedFeedback>().toEqualTypeOf<{ text: string; publishedAt: string }>()
  })

  it('las peticiones tienen la forma del plan', () => {
    expectTypeOf<SaveFeedbackRequest>().toEqualTypeOf<{ text: string }>()
    expectTypeOf<PublishFeedbackRequest>().toEqualTypeOf<{ text: string }>()
    expectTypeOf<GenerateFeedbackRequest>().toEqualTypeOf<{ discardEdits: boolean }>()
  })

  it('RF-F6-05.1 resumen y detalle declaran feedbackOverdue', () => {
    expectTypeOf<ApplicationSummary['feedbackOverdue']>().toEqualTypeOf<boolean>()
    expectTypeOf<ApplicationDetail['feedbackOverdue']>().toEqualTypeOf<boolean>()
  })

  it('el detalle y el seguimiento declaran su bloque feedback', () => {
    expectTypeOf<ApplicationDetail['feedback']>().toEqualTypeOf<RecruiterFeedback | null>()
    expectTypeOf<ApplicationTracking['feedback']>().toEqualTypeOf<PublishedFeedback | null>()
  })
})
