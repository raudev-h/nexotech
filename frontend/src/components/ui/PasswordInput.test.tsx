import { describe, expect, it, vi } from 'vitest'
import { useState } from 'react'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { translate, type Locale } from '../../features/i18n/i18n'
import { I18nProvider } from '../../features/i18n/I18nProvider'
import { Field } from './Field'
import { PasswordInput } from './PasswordInput'

function Harness({ error = null, onSubmit }: { error?: string | null; onSubmit?: () => void }) {
  const [value, setValue] = useState('')
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit?.()
      }}
    >
      <Field id="pw" label="Contraseña" error={error}>
        <PasswordInput
          id="pw"
          name="password"
          autoComplete="current-password"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          aria-invalid={Boolean(error)}
        />
      </Field>
    </form>
  )
}

function renderInput(locale: Locale = 'es', props: Parameters<typeof Harness>[0] = {}) {
  return render(
    <I18nProvider initialLocale={locale}>
      <Harness {...props} />
    </I18nProvider>,
  )
}

describe('PasswordInput', () => {
  it.each(['es', 'en'] as const)('en %s alterna entre ocultar y mostrar la contraseña', async (locale) => {
    const user = userEvent.setup()
    renderInput(locale)
    const input = screen.getByLabelText('Contraseña')
    await user.type(input, 'secreto123')

    expect(input).toHaveAttribute('type', 'password')
    const show = screen.getByRole('button', { name: translate(locale, 'auth.showPassword') })
    expect(show).toHaveAttribute('aria-pressed', 'false')
    expect(show).toHaveAttribute('aria-controls', 'pw')

    await user.click(show)

    expect(input).toHaveAttribute('type', 'text')
    expect(input).toHaveValue('secreto123')
    const hide = screen.getByRole('button', { name: translate(locale, 'auth.hidePassword') })
    expect(hide).toHaveAttribute('aria-pressed', 'true')

    await user.click(hide)

    expect(input).toHaveAttribute('type', 'password')
  })

  it('el botón no envía el formulario', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn()
    renderInput('es', { onSubmit })

    await user.click(screen.getByRole('button', { name: translate('es', 'auth.showPassword') }))

    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('se activa con el teclado', async () => {
    const user = userEvent.setup()
    renderInput()
    const input = screen.getByLabelText('Contraseña')

    await user.click(input)
    await user.tab()
    expect(screen.getByRole('button', { name: translate('es', 'auth.showPassword') })).toHaveFocus()
    await user.keyboard(' ')

    expect(input).toHaveAttribute('type', 'text')
  })

  it('el error de Field sigue asociado al input', () => {
    renderInput('es', { error: 'Mínimo 8 caracteres' })
    const input = screen.getByLabelText('Contraseña')

    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription('Mínimo 8 caracteres')
  })
})
