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

export type LocaleDictionaries = Record<Locale, Record<string, unknown>>

function resolve(source: Record<string, unknown>, key: string): string | undefined {
  let current: unknown = source

  for (const part of key.split('.')) {
    if (typeof current !== 'object' || current === null) {
      return undefined
    }
    current = (current as Record<string, unknown>)[part]
  }

  return typeof current === 'string' ? current : undefined
}

function leafKeys(source: Record<string, unknown>, prefix = ''): string[] {
  return Object.entries(source).flatMap(([key, value]) => {
    const path = prefix ? `${prefix}.${key}` : key

    if (typeof value === 'string') {
      return [path]
    }

    if (typeof value === 'object' && value !== null) {
      return leafKeys(value as Record<string, unknown>, path)
    }

    return [path]
  })
}

export function findParityIssues(checked: LocaleDictionaries): string[] {
  const locales = Object.keys(checked) as Locale[]
  const reference = locales[0]

  if (!reference) {
    return ['no hay idiomas para comparar']
  }

  const referenceKeys = leafKeys(checked[reference])
  const issues: string[] = []

  for (const locale of locales) {
    const keys = leafKeys(checked[locale])

    for (const key of referenceKeys) {
      if (!keys.includes(key)) {
        issues.push(`${locale}: falta ${key}`)
      } else if (!resolve(checked[locale], key)?.trim()) {
        issues.push(`${locale}: vacía ${key}`)
      }
    }

    for (const key of keys) {
      if (!referenceKeys.includes(key)) {
        issues.push(`${locale}: sobra ${key}`)
      }
    }
  }

  return issues
}

export function translate(locale: Locale, key: TranslationKey): string {
  return resolve(dictionaries[locale], key) ?? key
}
