import { beforeEach, describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { LanguageSelector } from '../../components/ui/LanguageSelector'
import { I18nProvider } from './I18nProvider'
import { formatMessage, LOCALE_STORAGE_KEY, translateWithValues, type TranslationKey } from './i18n'
import { useTranslation } from './useTranslation'

function Probe() {
  const { locale, t } = useTranslation()
  return <span>{`${locale}:${t('common.appName')}`}</span>
}

function renderApp() {
  return render(
    <I18nProvider>
      <LanguageSelector />
      <Probe />
    </I18nProvider>,
  )
}

describe('i18n base', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('arranca en español e ignora el idioma del navegador', () => {
    renderApp()

    expect(screen.getByText('es:NEXOTECH')).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Idioma' })).toHaveValue('es')
  })

  it('cambia a inglés, persiste y mantiene el selector accesible', async () => {
    const user = userEvent.setup()
    const { unmount } = renderApp()

    await user.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')

    expect(screen.getByRole('combobox', { name: 'Language' })).toHaveValue('en')
    expect(screen.getByText('en:NEXOTECH')).toBeInTheDocument()
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBe('en')

    unmount()
    renderApp()

    expect(screen.getByRole('combobox', { name: 'Language' })).toHaveValue('en')
    expect(screen.getByText('en:NEXOTECH')).toBeInTheDocument()
  })

  it('resuelve las claves anidadas de los textos', () => {
    renderApp()

    expect(screen.getByRole('option', { name: 'Español' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'English' })).toBeInTheDocument()
  })
})

describe('interpolación {{nombre}} (T-FE-65)', () => {
  it('sustituye varios valores en el mismo texto', () => {
    expect(
      formatMessage('es', '{{covered}} de {{total}} · {{covered}}', { covered: 2, total: 3 }),
    ).toBe('2 de 3 · 2')
  })

  it('deja intacto un texto sin marcadores', () => {
    expect(formatMessage('es', 'Sin marcadores', { covered: 2 })).toBe('Sin marcadores')
  })

  it('deja el marcador si falta su valor', () => {
    expect(formatMessage('es', 'Hola {{name}}', {})).toBe('Hola {{name}}')
  })

  it('no evalúa HTML: el valor se inserta como texto', () => {
    const injected = '<img src=x onerror="alert(1)">'
    function HtmlProbe() {
      const { translateWithValues: tv } = useTranslation()
      return <p data-testid="html-probe">{tv('fit.computedAt', { date: injected })}</p>
    }
    render(
      <I18nProvider initialLocale="es">
        <HtmlProbe />
      </I18nProvider>,
    )

    const probe = screen.getByTestId('html-probe')
    expect(probe.querySelector('img')).toBeNull()
    expect(probe).toHaveTextContent(injected)
  })

  it('resuelve una clave del diccionario en cada idioma', () => {
    expect(translateWithValues('es', 'fit.evidenceTruncated', { count: 7 })).toContain('7')
    expect(translateWithValues('en', 'fit.evidenceTruncated', { count: 7 })).toContain('7')
    expect(translateWithValues('es', 'fit.evidenceTruncated', { count: 7 })).not.toContain('{{')
  })

  it('useTranslation expone la función sin cambiar t', () => {
    function BothProbe() {
      const { t, translateWithValues: tv } = useTranslation()
      return <span>{`${t('common.appName')}|${tv('fit.computedAt', { date: 'X' })}`}</span>
    }
    render(
      <I18nProvider initialLocale="es">
        <BothProbe />
      </I18nProvider>,
    )

    expect(
      screen.getByText(`NEXOTECH|${translateWithValues('es', 'fit.computedAt', { date: 'X' })}`),
    ).toBeInTheDocument()
  })
})

describe('plurales con Intl.PluralRules (T-FE-66)', () => {
  const entry = { one: '{{covered}} de {{total}}: uno', other: '{{covered}} de {{total}}: varios' }

  it.each(['es', 'en'] as const)('elige one con 1 y other con 0, 2 y 5 en %s', (locale) => {
    expect(formatMessage(locale, entry, { count: 1, covered: 1, total: 1 })).toBe('1 de 1: uno')
    for (const count of [0, 2, 5]) {
      expect(formatMessage(locale, entry, { count, covered: 0, total: count })).toBe(
        `0 de ${count}: varios`,
      )
    }
  })

  it('usa other si falta count', () => {
    expect(formatMessage('es', entry, { covered: 1, total: 1 })).toBe('1 de 1: varios')
  })

  it('el tipo TranslationKey admite la clave base de plural y rechaza una inexistente', () => {
    const base: TranslationKey = 'fit.requiredSummary'
    // @ts-expect-error clave inexistente: el compilador la rechaza
    const missing: TranslationKey = 'fit.doesNotExist'

    expect(translateWithValues('es', base, { count: 2, covered: 1, total: 2 })).toContain('1')
    expect(missing).toBe('fit.doesNotExist')
  })
})
