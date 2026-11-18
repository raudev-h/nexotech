import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { MOCK_SKILLS } from '../../test/msw/state'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate } from '../i18n/i18n'
import { JobPostingForm } from './JobPostingForm'
import type { JobPostingFormValues } from './jobPostingValidation'

function skillId(name: string): string {
  const skill = MOCK_SKILLS.find((item) => item.name === name)
  if (!skill) throw new Error(`Falta la habilidad ${name} en el mock`)
  return skill.id
}

function renderForm(onSubmit = vi.fn()) {
  render(
    <I18nProvider initialLocale="es">
      <JobPostingForm onSubmit={onSubmit} />
    </I18nProvider>,
  )
  return { onSubmit }
}

function label(key: Parameters<typeof translate>[1]): string {
  return translate('es', key)
}

async function fillRequiredFields() {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText(label('jobPosting.form.title')), 'Backend engineer')
  await user.type(
    screen.getByLabelText(label('jobPosting.form.description')),
    'Buscamos una persona para construir servicios con Python.',
  )
  await user.selectOptions(
    screen.getByLabelText(label('jobPosting.form.level')),
    'semi_senior',
  )
  await user.selectOptions(
    screen.getByLabelText(label('jobPosting.form.modality')),
    'remote',
  )
  await user.click(await screen.findByRole('checkbox', { name: 'Python' }))
  return user
}

describe('formulario de vacante (CA-03-01 a CA-03-05)', () => {
  it('es controlado y no aplica valores por defecto (T-FE-06.02)', () => {
    renderForm()

    expect(screen.getByLabelText(label('jobPosting.form.title'))).toHaveValue('')
    expect(screen.getByLabelText(label('jobPosting.form.description'))).toHaveValue('')
    expect(screen.getByLabelText(label('jobPosting.form.level'))).toHaveValue('')
    expect(screen.getByLabelText(label('jobPosting.form.modality'))).toHaveValue('')
    expect(screen.getByLabelText(label('jobPosting.form.location'))).toHaveValue('')
  })

  it('actualiza los campos al escribir (T-FE-06.02)', async () => {
    renderForm()
    const user = userEvent.setup()

    const title = screen.getByLabelText(label('jobPosting.form.title'))
    await user.type(title, 'Data engineer')

    expect(title).toHaveValue('Data engineer')
  })

  it('no envía si faltan obligatorios (T-FE-06.02)', async () => {
    const { onSubmit } = renderForm()
    const user = userEvent.setup()

    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getAllByRole('alert').length).toBeGreaterThanOrEqual(4)
    expect(screen.getAllByText(label('validation.required')).length).toBeGreaterThan(0)
  })

  it('exige ubicación con onsite y la admite vacía con remote (T-FE-06.02)', async () => {
    const { onSubmit } = renderForm()
    const user = await fillRequiredFields()

    await user.selectOptions(
      screen.getByLabelText(label('jobPosting.form.modality')),
      'onsite',
    )
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText(label('validation.locationRequired'))).toBeInTheDocument()

    await user.selectOptions(
      screen.getByLabelText(label('jobPosting.form.modality')),
      'remote',
    )
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(onSubmit).toHaveBeenCalledTimes(1)
  })

  it('envía los valores recortados y sin estado (T-FE-06.02)', async () => {
    const { onSubmit } = renderForm()
    const user = userEvent.setup()

    await user.type(
      screen.getByLabelText(label('jobPosting.form.title')),
      '  Backend engineer  ',
    )
    await user.type(
      screen.getByLabelText(label('jobPosting.form.description')),
      '  Buscamos una persona para construir servicios.  ',
    )
    await user.selectOptions(
      screen.getByLabelText(label('jobPosting.form.level')),
      'senior',
    )
    await user.selectOptions(
      screen.getByLabelText(label('jobPosting.form.modality')),
      'remote',
    )
    await user.click(await screen.findByRole('checkbox', { name: 'Python' }))
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(onSubmit).toHaveBeenCalledTimes(1)
    const values = onSubmit.mock.calls[0]?.[0] as JobPostingFormValues

    expect(values.title).toBe('Backend engineer')
    expect(values.description).toBe('Buscamos una persona para construir servicios.')
    expect(values.level).toBe('senior')
    expect(values.modality).toBe('remote')
    expect(values.location).toBeNull()
    expect(values.requirements).toEqual([
      { skillId: skillId('Python'), kind: 'required' },
    ])
    expect(values).not.toHaveProperty('status')
  })

  it('exige al menos un requisito obligatorio (T-FE-06.02)', async () => {
    const { onSubmit } = renderForm()
    const user = await fillRequiredFields()

    await user.selectOptions(
      screen.getByRole('combobox', { name: /Python/ }),
      label('jobPosting.form.kindPreferred'),
    )
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(onSubmit).not.toHaveBeenCalled()
    expect(
      screen.getByText(label('validation.requirementsRequired')),
    ).toBeInTheDocument()
  })

  it('deshabilita el envío mientras guarda (T-FE-06.02)', () => {
    render(
      <I18nProvider initialLocale="es">
        <JobPostingForm onSubmit={vi.fn()} submitting />
      </I18nProvider>,
    )

    expect(
      screen.getByRole('button', { name: label('jobPosting.form.creating') }),
    ).toBeDisabled()
  })
})
