import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'
import { OwnershipCodeCopy } from './OwnershipCodeCopy'
import { copyWithFallback } from './copyWithFallback'

const CODE = 'ABCDEFGHIJKL'

function text(key: TranslationKey, locale: Locale = 'es') {
  return translate(locale, key)
}

function setClipboard(writeText?: (value: string) => Promise<void>) {
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: writeText ? { writeText } : undefined,
  })
}

function renderCopy(locale: Locale = 'es', writeText?: (value: string) => Promise<void>) {
  const user = userEvent.setup()
  setClipboard(writeText)
  render(
    <I18nProvider initialLocale={locale}>
      <OwnershipCodeCopy code={CODE} />
    </I18nProvider>,
  )
  return user
}

afterEach(() => {
  vi.restoreAllMocks()
  Object.defineProperty(navigator, 'clipboard', {
    configurable: true,
    value: undefined,
  })
})

describe('copyWithFallback (T-FE-31, CA-F1-06-11)', () => {
  it('usa navigator.clipboard.writeText cuando está disponible', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    setClipboard(writeText)

    expect(await copyWithFallback(CODE)).toBe('copied')
    expect(writeText).toHaveBeenCalledWith(CODE)
  })

  it('devuelve manual si writeText falla', async () => {
    setClipboard(vi.fn().mockRejectedValue(new Error('denied')))

    expect(await copyWithFallback(CODE)).toBe('manual')
  })

  it('devuelve manual si no hay clipboard', async () => {
    setClipboard(undefined)

    expect(await copyWithFallback(CODE)).toBe('manual')
  })
})

describe('OwnershipCodeCopy (T-FE-31, CA-F1-06-11)', () => {
  it('deja el código seleccionable y anuncia la copia con texto traducido', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    const user = renderCopy('es', writeText)

    const code = screen.getByTestId('ownership-code')
    expect(code.tagName).toBe('CODE')
    expect(code).toHaveClass('select-all')
    expect(screen.getByText('ABCD')).toBeInTheDocument()
    expect(screen.getByText('EFGH')).toBeInTheDocument()
    expect(screen.getByText('IJKL')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: text('ownershipVerification.copy.copy') }))

    expect(writeText).toHaveBeenCalledWith(CODE)
    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        text('ownershipVerification.copy.copied'),
      )
    })
  })

  it('si falla la copia, mantiene el código visible y anuncia la copia manual', async () => {
    const user = renderCopy('es', vi.fn().mockRejectedValue(new Error('denied')))

    await user.click(screen.getByRole('button', { name: text('ownershipVerification.copy.copy') }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        text('ownershipVerification.copy.manual'),
      )
    })
    expect(screen.getByText('ABCD')).toBeInTheDocument()
    expect(screen.getByText('EFGH')).toBeInTheDocument()
    expect(screen.getByText('IJKL')).toBeInTheDocument()
  })

  it('sin clipboard anuncia la copia manual en el idioma activo', async () => {
    const user = renderCopy('en', undefined)

    await user.click(
      screen.getByRole('button', { name: text('ownershipVerification.copy.copy', 'en') }),
    )

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        text('ownershipVerification.copy.manual', 'en'),
      )
    })
  })

  it('conserva los guiones del código agrupado que devuelve la API (T-FE-43, CA-F1-06-01)', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    const user = userEvent.setup()
    setClipboard(writeText)
    render(
      <I18nProvider initialLocale="es">
        <OwnershipCodeCopy code="7f3a-9c0d-a2" />
      </I18nProvider>,
    )

    // La copia manual selecciona lo visible: tiene que ser el código exacto.
    expect(screen.getByTestId('ownership-code').textContent).toBe('7f3a-9c0d-a2')

    await user.click(screen.getByRole('button', { name: text('ownershipVerification.copy.copy') }))

    expect(writeText).toHaveBeenCalledWith('7f3a-9c0d-a2')
  })

  it('el botón usa el botón común con altura táctil mínima (revisión fase 3, punto 5)', () => {
    renderCopy('es', vi.fn().mockResolvedValue(undefined))

    const button = screen.getByRole('button', { name: text('ownershipVerification.copy.copy') })
    expect(button).toHaveAttribute('type', 'button')
    expect(button).toHaveClass('min-h-11')
    expect(button).toHaveClass('disabled:opacity-50')
  })

  it('copiar dos veces cambia el aviso para que se vuelva a anunciar (revisión fase 3, punto 5)', async () => {
    const user = renderCopy('es', vi.fn().mockResolvedValue(undefined))
    const button = screen.getByRole('button', { name: text('ownershipVerification.copy.copy') })
    const status = screen.getByRole('status')

    await user.click(button)
    await waitFor(() => expect(status).toHaveTextContent(text('ownershipVerification.copy.copied')))
    const first = status.textContent

    await user.click(button)
    await waitFor(() => expect(status.textContent).not.toBe(first))
    expect(status).toHaveTextContent(text('ownershipVerification.copy.copied'))
  })
})
