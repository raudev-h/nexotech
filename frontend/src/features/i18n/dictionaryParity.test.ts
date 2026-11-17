import { describe, expect, it } from 'vitest'
import en from '../../locales/en.json'
import es from '../../locales/es.json'
import { findParityIssues, type LocaleDictionaries } from './i18n'

const dictionaries: LocaleDictionaries = { es, en }

function copyDictionaries(): LocaleDictionaries {
  return structuredClone(dictionaries)
}

describe('paridad de diccionarios (CA-07-05)', () => {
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
