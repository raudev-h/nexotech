import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import { JobPostingForm } from './JobPostingForm'

const label = (key: TranslationKey) => translate('es', key)

function renderForm() {
  render(
    <I18nProvider initialLocale="es">
      <JobPostingForm onSubmit={vi.fn()} />
    </I18nProvider>,
  )
}

/** Texto de las descripciones asociadas al control (pista, contador y error). */
function description(element: HTMLElement): string {
  return (element.getAttribute('aria-describedby') ?? '')
    .split(/\s+/)
    .filter(Boolean)
    .map((id) => document.getElementById(id)?.textContent ?? '')
    .join(' ')
}

function section(key: TranslationKey) {
  const heading = screen.getByRole('heading', { level: 2, name: label(key) })
  return heading.closest('section') as HTMLElement
}

describe('formulario por secciones (T-FE-17.10)', () => {
  it('agrupa los campos en Datos, Ubicación y Requisitos con encabezados', async () => {
    renderForm()
    await screen.findAllByRole('checkbox')

    const details = section('jobPosting.form.sectionDetails')
    expect(within(details).getByLabelText(label('jobPosting.form.title'))).toBeInTheDocument()
    expect(within(details).getByLabelText(label('jobPosting.form.description'))).toBeInTheDocument()
    expect(within(details).getByLabelText(label('jobPosting.form.level'))).toBeInTheDocument()
    expect(within(details).getByLabelText(label('jobPosting.form.modality'))).toBeInTheDocument()

    const location = section('jobPosting.form.sectionLocation')
    expect(within(location).getByLabelText(label('jobPosting.form.location'))).toBeInTheDocument()

    const requirements = section('jobPosting.form.sectionRequirements')
    expect(
      within(requirements).getByRole('group', { name: label('jobPosting.form.requirements') }),
    ).toBeInTheDocument()

    expect(screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)).toEqual([
      label('jobPosting.form.sectionDetails'),
      label('jobPosting.form.sectionLocation'),
      label('jobPosting.form.sectionRequirements'),
    ])
  })

  it('el título muestra un contador de caracteres asociado al campo', async () => {
    renderForm()
    const user = userEvent.setup()
    const title = screen.getByLabelText(label('jobPosting.form.title'))

    expect(description(title)).toContain('0/120')
    await user.type(title, 'Backend')
    expect(description(title)).toContain('7/120')
  })

  it('la descripción muestra su contador con el máximo de 5000', async () => {
    renderForm()
    const user = userEvent.setup()
    const field = screen.getByLabelText(label('jobPosting.form.description'))

    await user.type(field, 'Hola')
    expect(description(field)).toContain('4/5000')
  })

  it('el contador no es una región viva: no interrumpe al escribir', () => {
    renderForm()
    const title = screen.getByLabelText(label('jobPosting.form.title'))
    const counter = (title.getAttribute('aria-describedby') ?? '')
      .split(/\s+/)
      .map((id) => document.getElementById(id))
      .find((element) => element?.textContent?.includes('/120'))!

    expect(counter).not.toHaveAttribute('aria-live')
    expect(counter).not.toHaveAttribute('role')
  })

  it('al pasarse del máximo, el contador lo marca también con texto, no solo con color', async () => {
    renderForm()
    const user = userEvent.setup()
    const title = screen.getByLabelText(label('jobPosting.form.title'))

    await user.click(title)
    await user.paste('x'.repeat(121))

    expect(description(title)).toContain('121/120')
    expect(description(title)).toContain(label('jobPosting.form.overLimit'))
  })
})
