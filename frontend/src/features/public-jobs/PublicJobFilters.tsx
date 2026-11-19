import { useEffect, useId, useState } from 'react'
import { Button } from '../../components/ui/Button'
import { levelKeys } from '../../components/ui/jobPostingLabelKeys'
import { useTranslation } from '../i18n/useTranslation'
import { getSkillsRequest, type Skill, type SkillCategory } from '../skills/skillApi'
import { skillCategoryKey } from '../skills/skillCategoryLabels'
import { LEVELS, type PublicJobFilters as Filters } from './filterParams'
import { controlClassName } from '../../components/ui/control'

interface PublicJobFiltersProps {
  filters: Filters
  onChange: (filters: Filters) => void
}

const SELECT_CLASS = `${controlClassName} min-h-11 px-3 py-2`

function groupByCategory(skills: Skill[]) {
  const groups = new Map<SkillCategory, Skill[]>()
  for (const skill of skills) {
    groups.set(skill.category, [...(groups.get(skill.category) ?? []), skill])
  }
  return [...groups.entries()]
}

/** Filtros por nivel y habilidad; el estado vive en la URL (CA-05-07, D-FE-12). */
export function PublicJobFilters({ filters, onChange }: PublicJobFiltersProps) {
  const { t } = useTranslation()
  const levelId = useId()
  const skillId = useId()
  const [skills, setSkills] = useState<Skill[]>([])

  useEffect(() => {
    let active = true
    // Sin catálogo la landing sigue funcionando: solo falta el filtro por habilidad.
    getSkillsRequest()
      .then((catalog) => {
        if (active) setSkills(catalog)
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [])

  const hasFilters = Boolean(filters.level || filters.skill)

  return (
    <search>
      <form
        aria-label={t('publicJobs.filtersTitle')}
        className="flex flex-wrap items-end gap-4"
        onSubmit={(event) => event.preventDefault()}
      >
        <div className="flex flex-col gap-1">
          <label htmlFor={levelId} className="text-sm font-medium text-fg-muted">
            {t('publicJobs.level')}
          </label>
          <select
            id={levelId}
            className={SELECT_CLASS}
            value={filters.level ?? ''}
            onChange={(event) =>
              onChange({
                ...filters,
                level: (event.target.value || undefined) as Filters['level'],
              })
            }
          >
            <option value="">{t('publicJobs.anyLevel')}</option>
            {LEVELS.map((level) => (
              <option key={level} value={level}>
                {t(levelKeys[level])}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label htmlFor={skillId} className="text-sm font-medium text-fg-muted">
            {t('publicJobs.skill')}
          </label>
          <select
            id={skillId}
            className={SELECT_CLASS}
            value={filters.skill ?? ''}
            onChange={(event) =>
              onChange({ ...filters, skill: event.target.value || undefined })
            }
          >
            <option value="">{t('publicJobs.anySkill')}</option>
            {groupByCategory(skills).map(([category, items]) => (
              <optgroup key={category} label={t(skillCategoryKey(category))}>
                {items.map((skill) => (
                  <option key={skill.id} value={skill.slug}>
                    {skill.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>

        {hasFilters ? (
          <Button variant="ghost" className="min-h-11" onClick={() => onChange({})}>
            {t('publicJobs.clearFilters')}
          </Button>
        ) : null}
      </form>
    </search>
  )
}
