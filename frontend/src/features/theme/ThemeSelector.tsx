import { controlClassName } from '../../components/ui/control'
import { useTranslation } from '../i18n/useTranslation'
import type { ColorSchemePreference } from './colorScheme'
import { useColorScheme } from './useColorScheme'

const OPTIONS: readonly ColorSchemePreference[] = ['system', 'light', 'dark']

function isPreference(value: string): value is ColorSchemePreference {
  return (OPTIONS as readonly string[]).includes(value)
}

/**
 * Selector de tema de tres estados (T-FE-15.02). «Sistema» muestra el esquema
 * que está usando ahora el sistema operativo, para que se vea qué cambia.
 */
export function ThemeSelector() {
  const { t } = useTranslation()
  const { preference, system, setPreference } = useColorScheme()

  return (
    <div className="flex items-center gap-2">
      <label htmlFor="theme-selector" className="text-sm text-fg-muted">
        {t('theme.label')}
      </label>
      <select
        id="theme-selector"
        value={preference}
        onChange={(event) => {
          if (isPreference(event.target.value)) setPreference(event.target.value)
        }}
        className={`${controlClassName} px-3 py-1 text-sm`}
      >
        <option value="system">
          {`${t('theme.system')} (${t(system === 'dark' ? 'theme.dark' : 'theme.light')})`}
        </option>
        <option value="light">{t('theme.light')}</option>
        <option value="dark">{t('theme.dark')}</option>
      </select>
    </div>
  )
}
