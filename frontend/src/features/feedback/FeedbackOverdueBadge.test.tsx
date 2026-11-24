import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { translate } from '../i18n/i18n'
import { FeedbackOverdueBadge } from './FeedbackOverdueBadge'
import { renderInLocale } from './feedbackRenderHelpers'

describe('FeedbackOverdueBadge (T-FE-119, D-FE-64)', () => {
  it.each(['es', 'en'] as const)(
    'CA-F6-05-01 con overdue = true muestra feedback.overdueBadge como texto visible en %s',
    (locale) => {
      renderInLocale(<FeedbackOverdueBadge overdue />, locale)

      const badge = screen.getByText(translate(locale, 'feedback.overdueBadge'))
      expect(badge).toBeVisible()
      expect(badge).not.toHaveClass('sr-only')
    },
  )

  it('CA-F6-05-01 con overdue = false no pinta nada', () => {
    const { container } = renderInLocale(<FeedbackOverdueBadge overdue={false} />)
    expect(container).toBeEmptyDOMElement()
  })
})
