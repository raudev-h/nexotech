import { useEffect, useId, useState } from 'react'
import { getSkillsRequest, type Skill } from '../skills/skillApi'
import { SkillPicker } from '../skills/SkillPicker'
import { useTranslation } from '../i18n/useTranslation'
import {
  MAX_REQUIREMENTS,
  type JobRequirementDraft,
  type JobRequirementKind,
} from './jobPostingValidation'
import { controlClassName } from '../../components/ui/control'

export interface RequirementsEditorProps {
  requirements: JobRequirementDraft[]
  onChange: (requirements: JobRequirementDraft[]) => void
  error?: string | null
  disabled?: boolean
  /** Si la sección ya tiene un encabezado visible, la leyenda queda solo para lectores de pantalla. */
  legendHidden?: boolean
}

const kindOptions: JobRequirementKind[] = ['required', 'preferred']

export function RequirementsEditor({
  requirements,
  onChange,
  error,
  disabled = false,
  legendHidden = false,
}: RequirementsEditorProps) {
  const { t } = useTranslation()
  const [catalog, setCatalog] = useState<Skill[]>([])
  const hintId = useId()
  const errorId = useId()

  useEffect(() => {
    let active = true

    getSkillsRequest()
      .then((skills) => {
        if (active) setCatalog(skills)
      })
      .catch(() => {
        if (active) setCatalog([])
      })

    return () => {
      active = false
    }
  }, [])

  const selectedSkillIds = requirements.map((requirement) => requirement.skillId)

  function skillName(skillId: string): string {
    return catalog.find((skill) => skill.id === skillId)?.name ?? skillId
  }

  function handleSelectionChange(nextSkillIds: string[]) {
    const uniqueSkillIds = [...new Set(nextSkillIds)].slice(0, MAX_REQUIREMENTS)
    const nextRequirements = uniqueSkillIds.map(
      (skillId): JobRequirementDraft =>
        requirements.find((requirement) => requirement.skillId === skillId) ?? {
          skillId,
          kind: 'required',
        },
    )

    onChange(nextRequirements)
  }

  function handleKindChange(skillId: string, kind: JobRequirementKind) {
    onChange(
      requirements.map((requirement) =>
        requirement.skillId === skillId ? { ...requirement, kind } : requirement,
      ),
    )
  }

  return (
    <fieldset
      aria-describedby={error ? `${hintId} ${errorId}` : hintId}
      data-invalid={error ? 'true' : undefined}
      className="flex flex-col gap-4 rounded-lg border border-line p-4"
    >
      <legend className={legendHidden ? 'sr-only' : 'px-2 font-semibold text-fg'}>
        {t('jobPosting.form.requirements')}
      </legend>
      <p id={hintId} className="text-xs text-fg-subtle">
        {t('jobPosting.form.requirementsHint')}
      </p>

      {requirements.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {requirements.map((requirement) => {
            const name = skillName(requirement.skillId)

            return (
              <li
                key={requirement.skillId}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-sunken px-3 py-2"
              >
                <span className="font-medium text-fg">{name}</span>
                <label className="flex items-center gap-2 text-sm text-fg-muted">
                  <span>{t('jobPosting.form.kind')}</span>
                  <select
                    aria-label={`${name} ${t('jobPosting.form.kind')}`}
                    value={requirement.kind}
                    onChange={(event) =>
                      handleKindChange(
                        requirement.skillId,
                        event.target.value as JobRequirementKind,
                      )
                    }
                    disabled={disabled}
                    className={`${controlClassName} px-2 py-1`}
                  >
                    {kindOptions.map((kind) => (
                      <option key={kind} value={kind}>
                        {kind === 'required'
                          ? t('jobPosting.form.kindRequired')
                          : t('jobPosting.form.kindPreferred')}
                      </option>
                    ))}
                  </select>
                </label>
              </li>
            )
          })}
        </ul>
      ) : null}

      <SkillPicker
        selectedSkillIds={selectedSkillIds}
        onSelectionChange={handleSelectionChange}
        disabled={disabled}
      />

      {error ? (
        <p id={errorId} className="text-sm text-danger-fg">
          {error}
        </p>
      ) : null}
    </fieldset>
  )
}
