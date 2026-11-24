import type { RecruiterFeedback } from '../../lib/api/wire'

export type FeedbackViewMode = 'generationFailed' | 'draft' | 'published'

/** Qué vista pinta la sección de F6 (plan 005 §4.2). Publicada manda sobre todo. */
export function feedbackViewMode(feedback: RecruiterFeedback): FeedbackViewMode {
  if (feedback.publishedAt !== null) return 'published'
  if (feedback.text === null) return 'generationFailed'
  return 'draft'
}
