import { useCallback, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  getInitialLocale,
  LOCALE_STORAGE_KEY,
  translate,
  type Locale,
  type TranslationKey,
} from './i18n'
import { I18nContext, type I18nContextValue } from './i18nContext'

interface I18nProviderProps {
  children: ReactNode
  initialLocale?: Locale
}

function persistLocale(locale: Locale) {
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, locale)
  } catch {
    return
  }
}

export function I18nProvider({ children, initialLocale }: I18nProviderProps) {
  const [locale, setLocaleState] = useState<Locale>(() => initialLocale ?? getInitialLocale())

  const setLocale = useCallback((nextLocale: Locale) => {
    setLocaleState(nextLocale)
    persistLocale(nextLocale)
  }, [])

  const t = useCallback(
    (key: TranslationKey) => translate(locale, key),
    [locale],
  )

  const value = useMemo<I18nContextValue>(
    () => ({ locale, setLocale, t }),
    [locale, setLocale, t],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}
