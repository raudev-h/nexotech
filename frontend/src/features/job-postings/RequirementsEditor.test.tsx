import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { MOCK_SKILLS } from '../../test/msw/state'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate } from '../i18n/i18n'
import {
  RequirementsEditor,
  type RequirementsEditorProps,
} from './RequirementsEditor'
import type { JobRequirementDraft } from './jobPostingValidation'

function skillId(name: string): string {
  const skill = MOCK_SKILLS.find((item) => item.name === name)
  if (!skill) throw new Error(`Falta la habilidad ${name} en el mock`)
  return skill.id
}

function renderEditor(
  requirements: JobRequirementDraft[],
  props: Partial<RequirementsEditorProps> = {},
) {
  const onChange = vi.fn()
  render(
    <I18nProvider initialLocale="es">
      <RequirementsEditor
        requirements={requirements}
        onChange={onChange}
        {...props}
      />
    </I18nProvider>,
  )
  return { onChange }
}

describe('editor de requisitos (CA-03-06)', () => {
  it('añade la habilidad seleccionada como obligatoria (T-FE-06.03)', async () => {
    const { onChange } = renderEditor([])
    const user = userEvent.setup()

    await user.click(await screen.findByRole('checkbox', { name: 'Python' }))

    expect(onChange).toHaveBeenCalledWith([
      { skillId: skillId('Python'), kind: 'required' },
    ])
  })

  it('permite marcar una habilidad como deseable (T-FE-06.03)', async () => {
    const { onChange } = renderEditor([
      { skillId: skillId('Python'), kind: 'required' },
    ])
    const user = userEvent.setup()

    const kindSelector = await screen.findByRole('combobox', {
      name: new RegExp('Python'),
    })
    await user.selectOptions(
      kindSelector,
      translate('es', 'jobPosting.form.kindPreferred'),
    )

    expect(onChange).toHaveBeenCalledWith([
      { skillId: skillId('Python'), kind: 'preferred' },
    ])
  })

  it('no repite una habilidad seleccionada (T-FE-06.03)', async () => {
    const python = skillId('Python')
    const { onChange } = renderEditor([{ skillId: python, kind: 'required' }])
    const user = userEvent.setup()

    await user.click(await screen.findByRole('checkbox', { name: 'Python' }))

    expect(onChange).toHaveBeenCalledWith([])
    for (const [requirements] of onChange.mock.calls) {
      const ids = (requirements as JobRequirementDraft[]).map((item) => item.skillId)
      expect(new Set(ids).size).toBe(ids.length)
    }
  })

  it('no permite superar los 20 requisitos (T-FE-06.03)', async () => {
    const requirements = Array.from({ length: 20 }, (_, index) => ({
      skillId: `skill-${index}`,
      kind: 'required' as const,
    }))
    const { onChange } = renderEditor(requirements)
    const user = userEvent.setup()

    await user.click(await screen.findByRole('checkbox', { name: 'Python' }))

    for (const [next] of onChange.mock.calls) {
      expect((next as JobRequirementDraft[]).length).toBeLessThanOrEqual(20)
    }
  })

  it('muestra el error de requisitos junto al editor (T-FE-06.03)', async () => {
    renderEditor([{ skillId: skillId('Python'), kind: 'preferred' }], {
      error: translate('es', 'validation.requirementsRequired'),
    })

    const group = await screen.findByRole('group', {
      name: translate('es', 'jobPosting.form.requirements'),
    })
    expect(group).toHaveAccessibleDescription(
      expect.stringContaining(translate('es', 'validation.requirementsRequired')),
    )
  })
})
