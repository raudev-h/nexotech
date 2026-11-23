import { describe, expect, it } from 'vitest'
import en from '../../locales/en.json'
import es from '../../locales/es.json'
import { findParityIssues, translate, type LocaleDictionaries, type TranslationKey } from './i18n'

const dictionaries: LocaleDictionaries = { es, en }

function copyDictionaries(): LocaleDictionaries {
  return structuredClone(dictionaries)
}

describe('paridad de diccionarios (CA-10-05)', () => {
  it('todas las claves existen en los dos idiomas y no están vacías', () => {
    expect(findParityIssues(dictionaries)).toEqual([])
  })

  it('falla si falta una clave en un idioma', () => {
    const broken = copyDictionaries()
    delete (broken.en.auth as Record<string, unknown>).submit

    expect(findParityIssues(broken)).toContain('en: falta auth.submit')
  })

  it('falla si una clave está vacía', () => {
    const broken = copyDictionaries()
    ;(broken.es.common as Record<string, unknown>).appName = '   '

    expect(findParityIssues(broken)).toContain('es: vacía common.appName')
  })

  it('falla si un idioma tiene una clave que no existe en el otro', () => {
    const broken = copyDictionaries()
    ;(broken.en.common as Record<string, unknown>).extraKey = 'Extra'

    expect(findParityIssues(broken)).toContain('en: sobra common.extraKey')
  })
})

describe('textos de F1 (T-FE-27)', () => {
  const NAMESPACES = ['verifiedProfile', 'ownershipVerification', 'analysis'] as const
  const REQUIRED_KEYS = [
    'verifiedProfile.noEvidence',
    'verifiedProfile.dependsOnUnverified',
    'ownershipVerification.status.notVerified',
    'ownershipVerification.check.verified',
    'ownershipVerification.check.code_not_found',
    'ownershipVerification.check.user_not_found',
    'ownershipVerification.check.unavailable',
    'analysis.status.pending',
    'analysis.status.running',
    'analysis.status.completed',
    'analysis.status.failed',
    'analysis.status.not_applicable',
    'analysis.error.no_public_repos',
    'analysis.error.rate_limited',
    'analysis.error.network_error',
    'analysis.error.unexpected_error',
    'errors.analysisNotRelaunchable',
    'errors.applicationHasNoAccounts',
    'errors.tooManyOwnershipChecks',
  ] as const

  it('los dos idiomas incluyen los tres espacios nuevos con claves', () => {
    for (const locale of ['es', 'en'] as const) {
      for (const namespace of NAMESPACES) {
        const section = dictionaries[locale][namespace] as Record<string, unknown>
        expect(Object.keys(section).length).toBeGreaterThan(0)
      }
    }
  })

  it.each(REQUIRED_KEYS)('%s existe con texto en los dos idiomas', (key) => {
    for (const locale of ['es', 'en'] as const) {
      const text = translate(locale, key as TranslationKey)
      expect(text).not.toBe(key)
      expect(text.trim()).not.toBe('')
    }
  })
})
