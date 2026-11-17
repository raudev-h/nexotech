import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { formatDate, formatNumber } from './format'
import { I18nProvider } from './I18nProvider'
import { useTranslation } from './useTranslation'

const INSTANT = '2026-03-05T12:00:00.000Z'
const AMOUNT = 12345.6

function FormattedProbe() {
  const { formatDate: showDate, formatNumber: showNumber } = useTranslation()
  return <span>{`${showDate(INSTANT)}|${showNumber(AMOUNT)}`}</span>
}

function LocaleSwitcher() {
  const { locale, setLocale } = useTranslation()
  return (
    <button onClick={() => setLocale(locale === 'es' ? 'en' : 'es')}>
      switch
    </button>
  )
}

describe('formato con Intl (CA-07-07)', () => {
  it('formatea la fecha con Intl en español sin formato manual', () => {
    const result = formatDate('es', INSTANT)

    expect(result).toBe(
      new Intl.DateTimeFormat('es', {
        dateStyle: 'long',
        timeZone: 'UTC',
      }).format(new Date(INSTANT)),
    )
    expect(result).not.toContain('/')
  })

  it('formatea la fecha con Intl en inglés y distingue el idioma', () => {
    const spanish = formatDate('es', INSTANT)
    const english = formatDate('en', INSTANT)

    expect(english).toBe(
      new Intl.DateTimeFormat('en', {
        dateStyle: 'long',
        timeZone: 'UTC',
      }).format(new Date(INSTANT)),
    )
    expect(english).not.toBe(spanish)
    expect(english).not.toContain('/')
  })

  it('formatea el número con Intl en ambos idiomas', () => {
    const spanish = formatNumber('es', AMOUNT)
    const english = formatNumber('en', AMOUNT)

    expect(spanish).toBe(new Intl.NumberFormat('es').format(AMOUNT))
    expect(english).toBe(new Intl.NumberFormat('en').format(AMOUNT))
    expect(spanish).toContain(',6')
    expect(english).toContain('.6')
  })

  it('usa el idioma activo del provider y reacciona al cambio', async () => {
    const user = userEvent.setup()
    render(
      <I18nProvider initialLocale="es">
        <FormattedProbe />
        <LocaleSwitcher />
      </I18nProvider>,
    )

    expect(
      screen.getByText(`${formatDate('es', INSTANT)}|${formatNumber('es', AMOUNT)}`),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'switch' }))

    expect(
      screen.getByText(`${formatDate('en', INSTANT)}|${formatNumber('en', AMOUNT)}`),
    ).toBeInTheDocument()
  })
})
