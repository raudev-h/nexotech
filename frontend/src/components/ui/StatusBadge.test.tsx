import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '../../features/i18n/I18nProvider'
import { translate, type Locale } from '../../features/i18n/i18n'
import { StatusBadge } from './StatusBadge'

describe('StatusBadge del panel', () => {
  it.each([
    ['draft', 'jobPosting.status.draft'],
    ['published', 'jobPosting.status.published'],
    ['closed', 'jobPosting.status.closed'],
  ] as const)('muestra %s traducido en los dos idiomas (T-FE-05.02)', (status, key) => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { unmount } = render(
        <I18nProvider initialLocale={locale}>
          <StatusBadge status={status} />
        </I18nProvider>,
      )

      expect(screen.getByText(translate(locale, key))).toBeInTheDocument()
      unmount()
    }
  })

  it('expone el estado para estilos sin escribir texto fijo (T-FE-05.02)', () => {
    render(
      <I18nProvider initialLocale="es">
        <StatusBadge status="published" />
      </I18nProvider>,
    )

    expect(document.querySelector('[data-status="published"]')).not.toBeNull()
  })
})
