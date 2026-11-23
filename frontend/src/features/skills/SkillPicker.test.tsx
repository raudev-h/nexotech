import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse, delay } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { API_URL } from '../../lib/api'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import { server } from '../../test/msw/server'
import { MOCK_SKILLS } from '../../test/msw/state'
import { SkillPicker, type SkillPickerProps } from './SkillPicker'

function renderPicker(
  locale: Locale = 'es',
  props: Partial<SkillPickerProps> = {},
) {
  const onSelectionChange = vi.fn()
  render(
    <I18nProvider initialLocale={locale}>
      <SkillPicker
        selectedSkillIds={[]}
        onSelectionChange={onSelectionChange}
        {...props}
      />
    </I18nProvider>,
  )
  return { onSelectionChange }
}

function skillId(name: string): string {
  const skill = MOCK_SKILLS.find((item) => item.name === name)
  if (!skill) throw new Error(`Falta la habilidad ${name} en el mock`)
  return skill.id
}

describe('SkillPicker de solo lectura', () => {
  it('muestra el estado de carga (T-FE-04.01)', async () => {
    server.use(
      http.get(`${API_URL}/v1/skills`, async () => {
        await delay(40)
        return HttpResponse.json(MOCK_SKILLS)
      }),
    )
    renderPicker()

    expect(screen.getByRole('status')).toHaveTextContent(
      translate('es', 'common.loading'),
    )
    expect(await screen.findByRole('checkbox', { name: 'Python' })).toBeInTheDocument()
  })

  it('muestra el error y permite reintentar (T-FE-04.01)', async () => {
    server.use(
      http.get(`${API_URL}/v1/skills`, () =>
        HttpResponse.json({ code: 'service_unavailable' }, { status: 503 }),
      ),
    )
    renderPicker()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      translate('es', 'errors.serviceUnavailable'),
    )

    server.resetHandlers()
    const user = userEvent.setup()
    await user.click(
      screen.getByRole('button', { name: translate('es', 'common.retry') }),
    )

    expect(await screen.findByRole('checkbox', { name: 'Python' })).toBeInTheDocument()
  })

  it('traduce las categorías y deja los nombres de habilidades sin traducir (T-FE-04.02)', async () => {
    renderPicker('es')

    await screen.findByRole('checkbox', { name: 'Python' })
    expect(
      screen.getByRole('group', { name: translate('es', 'skills.category.language') }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('group', { name: translate('es', 'skills.category.framework') }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('group', { name: translate('es', 'skills.category.database') }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('group', { name: translate('es', 'skills.category.tool') }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('group', { name: translate('es', 'skills.category.cloud') }),
    ).toBeInTheDocument()
    expect(screen.getByText('Python')).toBeInTheDocument()
    expect(screen.getByText('PostgreSQL')).toBeInTheDocument()

    cleanup()
    renderPicker('en')

    await screen.findByRole('checkbox', { name: 'Python' })
    expect(
      screen.getByRole('group', { name: translate('en', 'skills.category.language') }),
    ).toBeInTheDocument()
    expect(screen.queryByText(translate('es', 'skills.category.language'))).not.toBeInTheDocument()
    expect(screen.getByText('Python')).toBeInTheDocument()
    expect(screen.getByText('PostgreSQL')).toBeInTheDocument()
  })

  it('permite seleccionar por rol y etiqueta sin acciones de edición (T-FE-04.03)', async () => {
    const { onSelectionChange } = renderPicker()
    const user = userEvent.setup()

    const python = await screen.findByRole('checkbox', { name: 'Python' })
    await user.click(python)

    expect(onSelectionChange).toHaveBeenCalledWith([skillId('Python')])
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
  })

  it('impide añadir dos veces la misma habilidad (T-FE-04.04)', async () => {
    const { onSelectionChange } = renderPicker()
    const user = userEvent.setup()

    const python = await screen.findByRole('checkbox', { name: 'Python' })
    await user.click(python)
    await user.click(python)

    expect(onSelectionChange).toHaveBeenCalled()
    expect(onSelectionChange.mock.calls[0]?.[0]).toEqual([skillId('Python')])
    for (const [selectedIds] of onSelectionChange.mock.calls) {
      expect(new Set(selectedIds).size).toBe(selectedIds.length)
    }
  })
})

describe('SkillPicker con límite y marcas (T-FE-21.03, T-FE-21.06)', () => {
  it('sin maxSelected no limita ni muestra aviso', async () => {
    renderPicker('es', { selectedSkillIds: MOCK_SKILLS.slice(0, 5).map((skill) => skill.id) })

    expect(await screen.findByRole('checkbox', { name: 'AWS' })).toBeEnabled()
  })

  it('al llegar a maxSelected deshabilita las no elegidas y anuncia el aviso', async () => {
    const selected = MOCK_SKILLS.slice(0, 2).map((skill) => skill.id)
    const { onSelectionChange } = renderPicker('es', {
      selectedSkillIds: selected,
      maxSelected: 2,
      limitReachedMessage: 'Límite alcanzado',
    })

    const other = await screen.findByRole('checkbox', { name: 'AWS' })
    expect(other).toBeDisabled()
    expect(screen.getByRole('checkbox', { name: 'Python' })).toBeEnabled()
    expect(screen.getByText('Límite alcanzado').closest('[aria-live="polite"]')).not.toBeNull()

    await userEvent.setup().click(other)
    expect(onSelectionChange).not.toHaveBeenCalled()
  })

  it('por debajo del límite la región viva existe pero está vacía', async () => {
    renderPicker('es', { maxSelected: 2, limitReachedMessage: 'Límite alcanzado' })

    await screen.findByRole('checkbox', { name: 'AWS' })
    expect(screen.queryByText('Límite alcanzado')).not.toBeInTheDocument()
    expect(document.querySelector('[aria-live="polite"]')).not.toBeNull()
  })

  it('marca como inválidas las habilidades de invalidSkillIds', async () => {
    const python = skillId('Python')
    renderPicker('es', { selectedSkillIds: [python], invalidSkillIds: [python] })

    expect(await screen.findByRole('checkbox', { name: 'Python' })).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('checkbox', { name: 'AWS' })).not.toHaveAttribute('aria-invalid', 'true')
  })
})
