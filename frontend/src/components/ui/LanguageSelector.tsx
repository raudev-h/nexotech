import { isLocale } from '../../features/i18n/i18n'
import { useTranslation } from '../../features/i18n/useTranslation'

export function LanguageSelector() {
  const { locale, setLocale, t } = useTranslation()

  return (
    <div className="flex items-center gap-2">
      <label htmlFor="language-selector" className="text-sm text-slate-200">
        {t('common.language')}
      </label>
      <select
        id="language-selector"
        value={locale}
        onChange={(event) => {
          if (isLocale(event.target.value)) {
            setLocale(event.target.value)
          }
        }}
        className="rounded-lg border border-slate-600 bg-slate-800 px-3 py-1 text-sm text-slate-100"
      >
        <option value="es">{t('common.languages.es')}</option>
        <option value="en">{t('common.languages.en')}</option>
      </select>
    </div>
  )
}
