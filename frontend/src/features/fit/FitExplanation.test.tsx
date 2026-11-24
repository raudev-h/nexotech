import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ApplicationFit, FitRequirement } from '../../lib/api/wire'
import { FIT_A, FIT_E, FIT_WITHOUT_PREFERRED } from '../../test/msw/fitFixtures'
import { formatDate, formatFitScore } from '../i18n/format'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, translateWithValues, type Locale } from '../i18n/i18n'
import { FitExplanation } from './FitExplanation'
import { FitRequirementRow } from './FitRequirementRow'

function renderRow(requirement: FitRequirement, locale: Locale = 'es') {
  return render(
    <I18nProvider initialLocale={locale}>
      <ul>
        <FitRequirementRow requirement={requirement} />
      </ul>
    </I18nProvider>,
  )
}

const [A_FASTAPI, A_POSTGRES, A_DOCKER] = FIT_A.requirements as [
  FitRequirement,
  FitRequirement,
  FitRequirement,
]

describe('FitRequirementRow (T-FE-76)', () => {
  it.each(['es', 'en'] as const)('CA-F3-02-04 muestra estado y tipo traducidos en %s', (locale) => {
    renderRow(A_DOCKER, locale)

    expect(screen.getByText('Docker')).toBeInTheDocument()
    expect(screen.getByText(translate(locale, 'fit.statusDeclared'))).toBeInTheDocument()
    expect(screen.getByText(translate(locale, 'jobPosting.form.kindPreferred'))).toBeInTheDocument()
  })

  it('CA-F3-02-04 en partial muestra repos y última actividad con las etiquetas del perfil', () => {
    renderRow(A_POSTGRES)

    expect(screen.getByText(translate('es', 'fit.statusPartial'))).toBeInTheDocument()
    expect(
      screen.getByText(translate('es', 'verifiedProfile.repositoryCountLabel')),
    ).toBeInTheDocument()
    expect(screen.getByText(String(A_POSTGRES.repositoryCount))).toBeInTheDocument()
    expect(screen.getByText(translate('es', 'verifiedProfile.lastActivityLabel'))).toBeInTheDocument()
    expect(screen.getByText(formatDate('es', A_POSTGRES.lastActivityAt ?? ''))).toBeInTheDocument()
  })

  it('CA-F3-02-04 fuera de partial no muestra repos ni actividad', () => {
    renderRow(A_FASTAPI)

    expect(screen.getByText(translate('es', 'fit.statusMet'))).toBeInTheDocument()
    expect(
      screen.queryByText(translate('es', 'verifiedProfile.repositoryCountLabel')),
    ).not.toBeInTheDocument()
  })

  it('CA-F3-02-07 avisa de evidencias sin verificar y no las enlaza', () => {
    renderRow(FIT_E.requirements[0] as FitRequirement)

    expect(screen.getByText(translate('es', 'fit.unverifiedEvidenceNotice'))).toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('CA-F3-02-07 sin evidencias sin verificar no hay aviso', () => {
    renderRow(A_FASTAPI)

    expect(
      screen.queryByText(translate('es', 'fit.unverifiedEvidenceNotice')),
    ).not.toBeInTheDocument()
  })

  it('CA-F3-02-08 muestra "Mostrando 5 de 7" y enlaces en pestaña nueva', () => {
    renderRow(A_FASTAPI)

    expect(
      screen.getByText(translateWithValues('es', 'fit.evidenceTruncated', { count: 7 })),
    ).toBeInTheDocument()
    const links = screen.getAllByRole('link')
    expect(links).toHaveLength(5)
    for (const link of links) {
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    }
  })

  it('CA-F3-02-08 no muestra el aviso cuando evidenceCount = evidence.length', () => {
    renderRow(A_POSTGRES)

    expect(A_POSTGRES.evidenceCount).toBe(A_POSTGRES.evidence.length)
    expect(
      screen.queryByText(
        translateWithValues('es', 'fit.evidenceTruncated', { count: A_POSTGRES.evidenceCount }),
      ),
    ).not.toBeInTheDocument()
    expect(screen.getAllByRole('link')).toHaveLength(A_POSTGRES.evidence.length)
  })
})

describe('FitExplanation (T-FE-77)', () => {
  function renderExplanation(fit: ApplicationFit | null = FIT_A, locale: Locale = 'es') {
    return render(
      <I18nProvider initialLocale={locale}>
        <FitExplanation fit={fit} analysisStatus="completed" />
      </I18nProvider>,
    )
  }

  it.each(['es', 'en'] as const)(
    'CA-F3-02-13 muestra puntuación y fecha de cálculo formateada en %s',
    (locale) => {
      renderExplanation(FIT_A, locale)

      expect(screen.getByText(formatFitScore(locale, FIT_A.score))).toBeInTheDocument()
      expect(
        screen.getByText(
          translateWithValues(locale, 'fit.computedAt', {
            date: formatDate(locale, FIT_A.computedAt),
          }),
        ),
      ).toBeInTheDocument()
    },
  )

  it('CA-F3-02-11 el resumen dice "2 de 2 · 0 de 1" en ese orden', () => {
    renderExplanation()

    const required = translateWithValues('es', 'fit.requiredSummary', {
      count: 2,
      covered: 2,
      total: 2,
    })
    const preferred = translateWithValues('es', 'fit.preferredSummary', {
      count: 1,
      covered: 0,
      total: 1,
    })
    expect(screen.getByTestId('fit-summary')).toHaveTextContent(`${required} · ${preferred}`)
  })

  it('CA-F3-02-11 sin deseables omite su segmento', () => {
    renderExplanation(FIT_WITHOUT_PREFERRED)

    const summary = screen.getByTestId('fit-summary')
    expect(summary).toHaveTextContent(
      translateWithValues('es', 'fit.requiredSummary', { count: 2, covered: 1, total: 2 }),
    )
    expect(summary).not.toHaveTextContent('·')
  })

  it('una fila por requisito en el orden recibido', () => {
    renderExplanation()

    const names = screen
      .getAllByTestId('fit-requirement')
      .map((row) => within(row).getByTestId('fit-requirement-skill').textContent)
    expect(names).toEqual(['FastAPI', 'PostgreSQL', 'Docker'])
  })

  it('CA-F3-02-05 con fit null muestra solo fit.notComputed', () => {
    const { container } = renderExplanation(null)

    expect(container).toHaveTextContent(translate('es', 'fit.notComputed'))
    expect(screen.queryByTestId('fit-summary')).not.toBeInTheDocument()
    expect(screen.queryAllByTestId('fit-requirement')).toHaveLength(0)
    expect(screen.queryByText('—')).not.toBeInTheDocument()
  })
})
