import { describe, expect, it } from 'vitest'
import { recruiterFeedback } from './feedbackTestFixtures'
import { feedbackViewMode } from './feedbackViewMode'

describe('feedbackViewMode (T-FE-110)', () => {
  it('RF-F6-04.6 con publishedAt es published, aunque text sea nulo', () => {
    expect(feedbackViewMode(recruiterFeedback({ publishedAt: '2026-11-24T12:00:00Z' }))).toBe(
      'published',
    )
    expect(
      feedbackViewMode(recruiterFeedback({ publishedAt: '2026-11-24T12:00:00Z', text: null })),
    ).toBe('published')
  })

  it('RF-F6-02.10 sin publicar y sin texto es generationFailed', () => {
    expect(feedbackViewMode(recruiterFeedback({ text: null }))).toBe('generationFailed')
  })

  it('RF-F6-04.12 sin publicar y con texto es draft', () => {
    expect(feedbackViewMode(recruiterFeedback())).toBe('draft')
  })
})
