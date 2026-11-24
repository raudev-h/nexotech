import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { AnalysisStatus } from '../../lib/api/wire'
import { formatFitScore } from '../i18n/format'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import { CoversRequiredBadge } from './CoversRequiredBadge'
import { FitScore } from './FitScore'

function renderScore(score: number | null, status: AnalysisStatus, locale: Locale = 'es') {
  return render(
    <I18nProvider initialLocale={locale}>
      <FitScore score={score} analysisStatus={status} />
    </I18nProvider>,
  )
}

describe('FitScore (T-FE-74)', () => {
  it.each(['es', 'en'] as const)('CA-F3-03-07 muestra el número truncado en %s', (locale) => {
    renderScore(67.86, 'completed', locale)

    expect(screen.getByText(formatFitScore(locale, 67.86))).toBeInTheDocument()
    expect(screen.getByText('67')).toBeInTheDocument()
  })

  it('sin puntuación muestra "—" oculto y fit.notComputed como texto accesible', () => {
    renderScore(null, 'completed')

    expect(screen.getByText('—')).toHaveAttribute('aria-hidden', 'true')
    expect(screen.getByText(translate('es', 'fit.notComputed'))).toHaveClass('sr-only')
    expect(screen.queryByText('0')).not.toBeInTheDocument()
  })

  it.each<[AnalysisStatus, 'fit.provisionalScoreNotice' | 'fit.analysisFailedScoreNotice']>([
    ['pending', 'fit.provisionalScoreNotice'],
    ['running', 'fit.provisionalScoreNotice'],
    ['failed', 'fit.analysisFailedScoreNotice'],
  ])('CA-F3-02-06 con %s muestra la marca como texto visible', (status, key) => {
    renderScore(25, status)

    const notice = screen.getByText(translate('es', key))
    expect(notice).toBeVisible()
    expect(notice).not.toHaveClass('sr-only')
  })

  it.each<AnalysisStatus>(['completed', 'not_applicable'])(
    'CA-F3-02-06 con %s no hay marca',
    (status) => {
      renderScore(25, status)

      expect(screen.queryByText(translate('es', 'fit.provisionalScoreNotice'))).not.toBeInTheDocument()
      expect(
        screen.queryByText(translate('es', 'fit.analysisFailedScoreNotice')),
      ).not.toBeInTheDocument()
    },
  )
})

describe('CoversRequiredBadge (T-FE-75)', () => {
  function renderBadge(covers: boolean | null) {
    return render(
      <I18nProvider initialLocale="es">
        <CoversRequiredBadge covers={covers} />
      </I18nProvider>,
    )
  }

  it('con true muestra fit.coversRequired como texto', () => {
    renderBadge(true)

    expect(screen.getByText(translate('es', 'fit.coversRequired'))).toBeVisible()
  })

  it.each([false, null])('con %s no muestra nada', (covers) => {
    const { container } = renderBadge(covers)

    expect(screen.queryByText(translate('es', 'fit.coversRequired'))).not.toBeInTheDocument()
    expect(container).toBeEmptyDOMElement()
  })
})
