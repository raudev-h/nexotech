import en from '../../locales/en.json'
import es from '../../locales/es.json'

export type Locale = 'es' | 'en'

type Dictionary = typeof es

type Join<Prefix extends string, Key extends string> = Prefix extends ''
  ? Key
  : `${Prefix}.${Key}`

type Leaves<T, Prefix extends string = ''> = {
  [K in keyof T & string]: T[K] extends string
    ? Join<Prefix, K>
    : Leaves<T[K], Join<Prefix, K>>
}[keyof T & string]

export type TranslationKey = Leaves<Dictionary>

export const LOCALE_STORAGE_KEY = 'nexotech.locale'

const dictionaries: Record<Locale, Dictionary> = { es, en }

function getStoredLocale(): Locale | null {
  try {
    const stored = localStorage.getItem(LOCALE_STORAGE_KEY)
    return isLocale(stored) ? stored : null
  } catch {
    return null
  }
}

export function getInitialLocale(): Locale {
  return getStoredLocale() ?? 'es'
}

export function isLocale(value: unknown): value is Locale {
  return value === 'es' || value === 'en'
}

function resolve(dictionary: Dictionary, key: string): string | undefined {
  let current: unknown = dictionary

  for (const part of key.split('.')) {
    if (typeof current !== 'object' || current === null) {
      return undefined
    }
    current = (current as Record<string, unknown>)[part]
  }

  return typeof current === 'string' ? current : undefined
}

export function translate(locale: Locale, key: TranslationKey): string {
  return resolve(dictionaries[locale], key) ?? key
}
