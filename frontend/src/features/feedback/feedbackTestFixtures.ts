import type { RecruiterFeedback } from '../../lib/api/wire'

/** Borrador generado por el LLM, sin avisos ni ediciones. */
export function recruiterFeedback(overrides: Partial<RecruiterFeedback> = {}): RecruiterFeedback {
  return {
    text: 'Gracias por tu interés en la vacante.',
    source: 'llm',
    fallbackReason: null,
    generatedWithoutAnalysis: false,
    learningPathShortened: false,
    generatedAt: '2026-11-24T10:00:00Z',
    edited: false,
    publishedAt: null,
    ...overrides,
  }
}
