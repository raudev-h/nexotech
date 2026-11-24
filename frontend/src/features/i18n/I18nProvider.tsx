import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  getInitialLocale,
  LOCALE_STORAGE_KEY,
  translate,
  translateWithValues,
  type Locale,
  type TranslationKey,
  type TranslationValues,
} from './i18n'
import { formatDate, formatNumber, type DateInput } from './format'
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

  // El idioma de la página sigue al de la interfaz (WCAG 3.1.1, T-FE-14.02).
  useEffect(() => {
    document.documentElement.lang = locale
  }, [locale])

  const setLocale = useCallback((nextLocale: Locale) => {
    setLocaleState(nextLocale)
    persistLocale(nextLocale)
  }, [])

  const t = useCallback(
    (key: TranslationKey) => translate(locale, key),
    [locale],
  )

  const tWithValues = useCallback(
    (key: TranslationKey, values?: TranslationValues) => translateWithValues(locale, key, values),
    [locale],
  )

  const showDate = useCallback((value: DateInput) => formatDate(locale, value), [locale])
  const showNumber = useCallback((value: number) => formatNumber(locale, value), [locale])

  const value = useMemo<I18nContextValue>(
    () => ({
      locale,
      setLocale,
      t,
      translateWithValues: tWithValues,
      formatDate: showDate,
      formatNumber: showNumber,
    }),
    [locale, setLocale, t, tWithValues, showDate, showNumber],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}
