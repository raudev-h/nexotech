import type { FeedbackFallbackReason, RecruiterFeedback } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'

const FALLBACK_KEYS: Record<FeedbackFallbackReason, TranslationKey> = {
  no_llm_configured: 'feedback.notices.fallback.no_llm_configured',
  llm_error: 'feedback.notices.fallback.llm_error',
  llm_timeout: 'feedback.notices.fallback.llm_timeout',
  output_rejected: 'feedback.notices.fallback.output_rejected',
}

/**
 * Avisos de la última generación en orden fijo: origen, sin F1, ruta acortada.
 * Publicada no tiene avisos (RF-F6-04.12, D-FE-65).
 */
export function feedbackNoticeKeys(feedback: RecruiterFeedback): TranslationKey[] {
  if (feedback.publishedAt !== null) return []

  const keys: TranslationKey[] = []
  if (feedback.fallbackReason !== null) keys.push(FALLBACK_KEYS[feedback.fallbackReason])
  if (feedback.generatedWithoutAnalysis) keys.push('feedback.notices.withoutAnalysis')
  if (feedback.learningPathShortened) keys.push('feedback.notices.learningPathShortened')
  return keys
}
