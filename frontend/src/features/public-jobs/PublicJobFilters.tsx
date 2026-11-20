import { useEffect, useId, useState } from 'react'
import type { SyntheticEvent } from 'react'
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

const SELECT_CLASS = `${controlClassName} min-h-11 w-full px-3 py-2 md:min-h-9 md:w-auto md:py-1 md:text-sm`

const WIDE_QUERY = '(min-width: 48rem)'

function isWideViewport(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(WIDE_QUERY).matches
}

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

  // Desplegados en escritorio; en móvil empiezan plegados para que la primera
  // vacante se vea antes (T-FE-17.01). `<details>` mantiene el contenido accesible.
  const [open, setOpen] = useState(isWideViewport)
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const query = window.matchMedia(WIDE_QUERY)
    const handle = () => {
      if (query.matches) setOpen(true)
    }
    query.addEventListener('change', handle)
    return () => query.removeEventListener('change', handle)
  }, [])

  return (
    <details
      open={open}
      onToggle={(event: SyntheticEvent<HTMLDetailsElement>) => setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer rounded-lg py-1 font-semibold text-fg md:hidden">
        {t('publicJobs.filtersTitle')}
      </summary>
      <search className="mt-3 block md:mt-0">
        <form
          aria-label={t('publicJobs.filtersTitle')}
          className="flex flex-col gap-4 md:flex-row md:flex-wrap md:items-center md:gap-4"
          onSubmit={(event) => event.preventDefault()}
        >
          <div className="flex flex-col gap-1 md:flex-row md:items-center md:gap-2">
            <label htmlFor={levelId} className="text-sm font-medium text-fg-soft">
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

          <div className="flex flex-col gap-1 md:flex-row md:items-center md:gap-2">
            <label htmlFor={skillId} className="text-sm font-medium text-fg-soft">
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

          {/* Siempre en el DOM: sin filtros reserva su sitio invisible (y en móvil
              no ocupa), así la barra no cambia de ancho de golpe al filtrar. */}
          <Button
            variant="ghost"
            className={`min-h-11 self-start md:min-h-9 md:self-auto ${hasFilters ? '' : 'max-md:hidden'}`}
            style={hasFilters ? undefined : { visibility: 'hidden' }}
            aria-hidden={hasFilters ? undefined : true}
            tabIndex={hasFilters ? undefined : -1}
            onClick={() => onChange({})}
          >
            {t('publicJobs.clearFilters')}
          </Button>
        </form>
      </search>
    </details>
  )
}
