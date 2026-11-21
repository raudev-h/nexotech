import { useCallback, useEffect, useId, useState } from 'react'
import { EmptyState } from '../../components/ui/EmptyState'
import { ErrorState } from '../../components/ui/ErrorState'
import { LoadingState } from '../../components/ui/LoadingState'
import { controlClassName } from '../../components/ui/control'
import { normalizeError } from '../../lib/api/errors'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import { getSkillsRequest, type Skill, type SkillCategory } from './skillApi'
import { skillCategoryKey } from './skillCategoryLabels'
import { addSkillWithoutDuplicates, removeSkill } from './skillSelection'
import { matchesSkillQuery } from './skillSearch'

const CATEGORY_ORDER: SkillCategory[] = [
  'language',
  'framework',
  'database',
  'tool',
  'cloud',
]

export interface SkillPickerProps {
  selectedSkillIds: string[]
  onSelectionChange: (selectedSkillIds: string[]) => void
  disabled?: boolean
  /** Máximo de habilidades elegibles. Al llegar, las no elegidas se deshabilitan. */
  maxSelected?: number
  /** Texto que se anuncia (región viva) al llegar a `maxSelected`. */
  limitReachedMessage?: string
  /** Habilidades que el servidor rechazó: se marcan con `aria-invalid`. */
  invalidSkillIds?: readonly string[]
}

const LOAD_ERROR_CODES = ['service_unavailable', 'network'] as const satisfies readonly ErrorMessageCode[]

function catalogErrorKey(code: string): TranslationKey {
  return errorMessageKey(code, LOAD_ERROR_CODES)
}

export function SkillPicker({
  selectedSkillIds,
  onSelectionChange,
  disabled = false,
  maxSelected,
  limitReachedMessage,
  invalidSkillIds = [],
}: SkillPickerProps) {
  const { t } = useTranslation()
  const [catalog, setCatalog] = useState<{
    requestId: number
    skills: Skill[] | null
    errorCode: string | null
  }>({ requestId: 0, skills: null, errorCode: null })
  const [reloadCount, setReloadCount] = useState(0)
  const [query, setQuery] = useState('')
  const searchId = useId()

  useEffect(() => {
    let active = true

    getSkillsRequest()
      .then((skills) => {
        if (active) setCatalog({ requestId: reloadCount, skills, errorCode: null })
      })
      .catch((reason: unknown) => {
        if (active) {
          setCatalog({
            requestId: reloadCount,
            skills: null,
            errorCode: normalizeError(reason).code,
          })
        }
      })

    return () => {
      active = false
    }
  }, [reloadCount])

  const isCurrentRequest = catalog.requestId === reloadCount
  const skills = isCurrentRequest ? catalog.skills : null
  const errorCode = isCurrentRequest ? catalog.errorCode : null

  const retry = useCallback(() => setReloadCount((count) => count + 1), [])

  const limitReached = maxSelected !== undefined && selectedSkillIds.length >= maxSelected

  const toggleSkill = (skillId: string, isSelected: boolean) => {
    if (!isSelected && limitReached) return
    onSelectionChange(
      isSelected
        ? removeSkill(selectedSkillIds, skillId)
        : addSkillWithoutDuplicates(selectedSkillIds, skillId),
    )
  }

  if (errorCode) {
    return (
      <ErrorState
        title={t('common.errorTitle')}
        description={t(catalogErrorKey(errorCode))}
        retryLabel={t('common.retry')}
        onRetry={retry}
      />
    )
  }

  if (skills === null) {
    return <LoadingState message={t('common.loading')} />
  }

  if (skills.length === 0) {
    return (
      <EmptyState
        title={t('common.emptyTitle')}
        description={t('common.emptyDescription')}
      />
    )
  }

  // Las seleccionadas siguen visibles aunque no coincidan, para poder quitarlas.
  const visible = skills.filter(
    (skill) => selectedSkillIds.includes(skill.id) || matchesSkillQuery(skill, query),
  )

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-1">
        <label htmlFor={searchId} className="text-sm font-medium text-fg-muted">
          {t('skills.searchLabel')}
        </label>
        <input
          id={searchId}
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          disabled={disabled}
          autoComplete="off"
          className={`${controlClassName} px-3 py-2`}
        />
      </div>

      {visible.length === 0 ? <p className="text-fg-muted">{t('skills.searchEmpty')}</p> : null}

      {maxSelected !== undefined ? (
        // La región existe desde el principio para que el lector anuncie el cambio.
        <p aria-live="polite" className="text-sm font-medium text-fg-muted empty:hidden">
          {limitReached ? limitReachedMessage : null}
        </p>
      ) : null}

      {CATEGORY_ORDER.map((category) => {
        const items = visible.filter((skill) => skill.category === category)
        if (items.length === 0) return null

        return (
          <fieldset key={category} className="rounded-lg border border-line p-4">
            <legend className="px-2 font-semibold text-fg">
              {t(skillCategoryKey(category))}
            </legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {items.map((skill) => (
                <label
                  key={skill.id}
                  htmlFor={`skill-${skill.id}`}
                  className="flex items-center gap-2 text-fg-muted"
                >
                  <input
                    id={`skill-${skill.id}`}
                    type="checkbox"
                    checked={selectedSkillIds.includes(skill.id)}
                    onChange={() =>
                      toggleSkill(skill.id, selectedSkillIds.includes(skill.id))
                    }
                    disabled={
                      disabled || (limitReached && !selectedSkillIds.includes(skill.id))
                    }
                    aria-invalid={invalidSkillIds.includes(skill.id) || undefined}
                  />
                  <span>{skill.name}</span>
                </label>
              ))}
            </div>
          </fieldset>
        )
      })}
    </div>
  )
}
