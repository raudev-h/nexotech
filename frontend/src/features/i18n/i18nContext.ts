import { createContext } from 'react'
import type { DateInput } from './format'
import type { Locale, TranslationKey, TranslationValues } from './i18n'

export interface I18nContextValue {
  locale: Locale
  setLocale: (locale: Locale) => void
  t: (key: TranslationKey) => string
  translateWithValues: (key: TranslationKey, values?: TranslationValues) => string
  formatDate: (value: DateInput) => string
  formatNumber: (value: number) => string
}

export const I18nContext = createContext<I18nContextValue | null>(null)
