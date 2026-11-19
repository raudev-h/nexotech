import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Field } from '../components/ui/Field'
import { FormError } from '../components/ui/FormError'
import { translate, type TranslationKey } from '../features/i18n/i18n'
import { I18nProvider } from '../features/i18n/I18nProvider'
import { JobPostingForm } from '../features/job-postings/JobPostingForm'
import type { ApiFailure } from '../lib/api/errors'
import { MOCK_CREDENTIALS } from '../test/msw/state'
import App from './App'

function label(key: TranslationKey): string {
  return translate('es', key)
}

/** Ids que `aria-describedby` asocia al control. */
function describedByIds(element: HTMLElement): string[] {
  return (element.getAttribute('aria-describedby') ?? '').split(/\s+/).filter(Boolean)
}

function describedByText(element: HTMLElement): string {
  return describedByIds(element)
    .map((id) => document.getElementById(id)?.textContent ?? '')
    .join(' ')
}

function renderLogin() {
  window.history.replaceState({}, '', '/login')
  render(<App />)
}

function renderJobForm(apiError: ApiFailure | null = null) {
  const onSubmit = vi.fn()
  const view = render(
    <I18nProvider initialLocale="es">
      <JobPostingForm onSubmit={onSubmit} apiError={apiError} />
    </I18nProvider>,
  )
  return { onSubmit, ...view }
}

describe('foco, aria-live y teclado (T-FE-12.02, RNF-FE-05, CA-07-06)', () => {
  describe('Field', () => {
    it('asocia la pista y el error al control con aria-describedby', () => {
      render(
        <Field id="email" label="Email" hint="Tu correo" error="Obligatorio">
          <input id="email" />
        </Field>,
      )

      const input = screen.getByLabelText('Email')
      expect(describedByText(input)).toContain('Tu correo')
      expect(describedByText(input)).toContain('Obligatorio')
    })

    it('solo referencia el error mientras se muestra', () => {
      render(
        <Field id="email" label="Email" hint="Tu correo">
          <input id="email" />
        </Field>,
      )

      const input = screen.getByLabelText('Email')
      expect(describedByIds(input)).toEqual(['email-hint'])
    })

    it('el error de campo no es una región viva propia: lo anuncia el foco', () => {
      render(
        <Field id="email" label="Email" error="Obligatorio">
          <input id="email" />
        </Field>,
      )

      expect(screen.queryByRole('alert')).not.toBeInTheDocument()
      expect(screen.getByText('Obligatorio')).toBeInTheDocument()
    })

    it('FormError es la región viva que anuncia el resultado del envío', () => {
      render(<FormError>Fallo</FormError>)

      const alert = screen.getByRole('alert')
      expect(alert).toHaveTextContent('Fallo')
    })
  })

  describe('login', () => {
    it('con el formulario vacío lleva el foco al primer error', async () => {
      renderLogin()
      const user = userEvent.setup()

      await user.click(await screen.findByRole('button', { name: label('auth.submit') }))

      const email = screen.getByLabelText(label('auth.email'))
      await waitFor(() => expect(email).toHaveFocus())
      expect(email).toHaveAttribute('aria-invalid', 'true')
      const errorId = describedByIds(email).find((id) => id.endsWith('-error'))
      expect(errorId).toBeDefined()
      expect(document.getElementById(errorId as string)?.textContent?.trim()).not.toBe('')
    })

    it('si solo falla la contraseña, el foco va a la contraseña', async () => {
      renderLogin()
      const user = userEvent.setup()

      await user.type(
        await screen.findByLabelText(label('auth.email')),
        MOCK_CREDENTIALS.email,
      )
      await user.click(screen.getByRole('button', { name: label('auth.submit') }))

      await waitFor(() =>
        expect(screen.getByLabelText(label('auth.password'))).toHaveFocus(),
      )
    })

    it('anuncia el error del servidor con una región viva', async () => {
      renderLogin()
      const user = userEvent.setup()

      await user.type(await screen.findByLabelText(label('auth.email')), 'otra@nexotech.dev')
      await user.type(screen.getByLabelText(label('auth.password')), 'ContraseñaMala1')
      await user.click(screen.getByRole('button', { name: label('auth.submit') }))

      expect(await screen.findByRole('alert')).toHaveTextContent(
        label('errors.invalidCredentials'),
      )
    })

    it('se completa solo con teclado: Tab en orden y Enter envía', async () => {
      renderLogin()
      const user = userEvent.setup()
      const email = await screen.findByLabelText(label('auth.email'))
      const password = screen.getByLabelText(label('auth.password'))
      const remember = screen.getByRole('checkbox', { name: label('auth.rememberMe') })
      const submit = screen.getByRole('button', { name: label('auth.submit') })

      email.focus()
      await user.keyboard(MOCK_CREDENTIALS.email)
      await user.tab()
      expect(password).toHaveFocus()
      await user.keyboard(MOCK_CREDENTIALS.password)
      await user.tab()
      expect(remember).toHaveFocus()
      await user.keyboard(' ')
      expect(remember).toBeChecked()
      await user.tab()
      expect(submit).toHaveFocus()
      await user.keyboard('{Enter}')

      await waitFor(() => expect(window.location.pathname).not.toBe('/login'))
    })
  })

  describe('formulario de vacante', () => {
    it('con el formulario vacío lleva el foco al título y anuncia un único resumen', async () => {
      const { onSubmit } = renderJobForm()
      const user = userEvent.setup()

      await user.click(screen.getByRole('button', { name: label('jobPosting.form.create') }))

      const title = screen.getByLabelText(label('jobPosting.form.title'))
      await waitFor(() => expect(title).toHaveFocus())
      expect(onSubmit).not.toHaveBeenCalled()
      expect(screen.getAllByRole('alert')).toHaveLength(1)
      expect(screen.getByRole('alert')).toHaveTextContent(label('errors.validation'))
      expect(describedByText(title)).toContain(label('jobPosting.form.titleHint'))
      expect(describedByText(title)).toContain(label('validation.required'))
    })

    it('si solo faltan los requisitos, el foco entra en el grupo de requisitos', async () => {
      renderJobForm()
      const user = userEvent.setup()

      await user.type(screen.getByLabelText(label('jobPosting.form.title')), 'Backend engineer')
      await user.type(
        screen.getByLabelText(label('jobPosting.form.description')),
        'Buscamos una persona para construir servicios con Python.',
      )
      await user.selectOptions(screen.getByLabelText(label('jobPosting.form.level')), 'senior')
      await user.selectOptions(
        screen.getByLabelText(label('jobPosting.form.modality')),
        'remote',
      )
      await screen.findAllByRole('checkbox')
      await user.click(screen.getByRole('button', { name: label('jobPosting.form.create') }))

      const group = screen.getByRole('group', { name: label('jobPosting.form.requirements') })
      await waitFor(() => expect(group).toContainElement(document.activeElement as HTMLElement))
      expect(describedByText(group)).toContain(label('validation.requirementsRequired'))
    })

    it('con errores de campo del servidor lleva el foco al primero', async () => {
      renderJobForm({
        code: 'validation_error',
        status: 422,
        fieldErrors: { description: ['too_short'] },
      })

      const description = screen.getByLabelText(label('jobPosting.form.description'))
      await waitFor(() => expect(description).toHaveFocus())
      expect(description).toHaveAttribute('aria-invalid', 'true')
      expect(describedByText(description)).toContain(label('validation.descriptionLength'))
    })

    it('se recorre con Tab hasta el botón de enviar sin trampas de foco', async () => {
      renderJobForm()
      const user = userEvent.setup()
      await screen.findAllByRole('checkbox')
      const submit = screen.getByRole('button', { name: label('jobPosting.form.create') })
      const visited: Element[] = []

      screen.getByLabelText(label('jobPosting.form.title')).focus()
      for (let step = 0; step < 80 && document.activeElement !== submit; step += 1) {
        visited.push(document.activeElement as Element)
        await user.tab()
      }

      expect(submit).toHaveFocus()
      const form = submit.closest('form') as HTMLFormElement
      for (const name of ['title', 'description', 'level', 'modality', 'location']) {
        expect(visited).toContain(within(form).getByRole(name === 'level' || name === 'modality' ? 'combobox' : 'textbox', {
          name: label(`jobPosting.form.${name}` as TranslationKey),
        }))
      }
    })
  })
})
