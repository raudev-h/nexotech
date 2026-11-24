import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import {
  ANALYSIS_ERROR_CODES,
  ANALYSIS_STATUSES,
  analysisErrorKey,
  analysisStatusKey,
} from './analysisLabels'
import { AnalysisStatusBadge } from './AnalysisStatusBadge'

describe('AnalysisStatusBadge (T-FE-41, CA-F1-04-02)', () => {
  it.each(ANALYSIS_STATUSES)('muestra %s traducido en los dos idiomas', (status) => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { unmount } = render(
        <I18nProvider initialLocale={locale}>
          <AnalysisStatusBadge status={status} />
        </I18nProvider>,
      )

      expect(screen.getByText(translate(locale, analysisStatusKey(status)))).toBeInTheDocument()
      expect(document.querySelector(`[data-status="${status}"]`)).not.toBeNull()
      unmount()
    }
  })

  it.each(ANALYSIS_ERROR_CODES)('con failed muestra el motivo %s traducido', (error) => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { unmount } = render(
        <I18nProvider initialLocale={locale}>
          <AnalysisStatusBadge status="failed" error={error} />
        </I18nProvider>,
      )

      expect(screen.getByText(translate(locale, analysisErrorKey(error)))).toBeInTheDocument()
      unmount()
    }
  })

  it('el motivo solo aparece con failed: en completed se ignora', () => {
    render(
      <I18nProvider initialLocale="es">
        <AnalysisStatusBadge status="completed" error="rate_limited" />
      </I18nProvider>,
    )

    expect(
      screen.queryByText(translate('es', analysisErrorKey('rate_limited'))),
    ).not.toBeInTheDocument()
  })

  it('failed sin motivo muestra solo el estado', () => {
    render(
      <I18nProvider initialLocale="es">
        <AnalysisStatusBadge status="failed" />
      </I18nProvider>,
    )

    expect(screen.getByText(translate('es', analysisStatusKey('failed')))).toBeInTheDocument()
    for (const error of ANALYSIS_ERROR_CODES) {
      expect(screen.queryByText(translate('es', analysisErrorKey(error)))).not.toBeInTheDocument()
    }
  })
})
