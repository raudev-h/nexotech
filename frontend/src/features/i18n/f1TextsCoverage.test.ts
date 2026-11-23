import { readFileSync, readdirSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'
import en from '../../locales/en.json'
import es from '../../locales/es.json'

/**
 * Puerta final de textos de F1 (T-FE-55, RF-B-10, RNF-FE-01/02): cada clave
 * añadida por la feature 003 existe con texto en los dos idiomas, cada una se
 * usa en el código y toda clave literal que se pasa a `t()` existe.
 */

const SRC = resolve(cwd(), 'src')
const F1_NAMESPACES = ['verifiedProfile', 'ownershipVerification', 'analysis'] as const

/** Claves de F1 que viven fuera de sus tres espacios propios. */
const F1_KEYS_OUTSIDE_NAMESPACES = [
  'errors.analysisNotRelaunchable',
  'errors.applicationHasNoAccounts',
  'errors.tooManyOwnershipChecks',
  'errors.codeHostUnavailable',
  'tracking.analysisTitle',
  'recruiterApplications.columns.analysis',
  'recruiterApplications.detail.verifiedProfileTitle',
] as const

type Dictionary = { [key: string]: string | Dictionary }

function leafKeys(dictionary: Dictionary, prefix = ''): string[] {
  return Object.entries(dictionary).flatMap(([key, value]) =>
    typeof value === 'string' ? [`${prefix}${key}`] : leafKeys(value, `${prefix}${key}.`),
  )
}

function lookup(dictionary: Dictionary, key: string): unknown {
  return key.split('.').reduce<unknown>(
    (node, part) => (node && typeof node === 'object' ? (node as Dictionary)[part] : undefined),
    dictionary,
  )
}

function sourceFiles(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name)
    if (entry.isDirectory()) return entry.name === 'locales' ? [] : sourceFiles(path)
    const isSource = /\.(ts|tsx)$/.test(entry.name)
    const excluded = entry.name.includes('.test.') || entry.name.endsWith('.gen.ts')
    return isSource && !excluded ? [path] : []
  })
}

const dictionaries = { es: es as Dictionary, en: en as Dictionary }
const files = sourceFiles(SRC)
const sources = files.map((file) => ({ file: relative(SRC, file), text: readFileSync(file, 'utf8') }))
const allSource = sources.map((source) => source.text).join('\n')

const f1Keys = [
  ...F1_NAMESPACES.flatMap((namespace) =>
    leafKeys(dictionaries.es[namespace] as Dictionary, `${namespace}.`),
  ),
  ...F1_KEYS_OUTSIDE_NAMESPACES,
]

describe('textos de F1: paridad y cobertura final (T-FE-55)', () => {
  it('hay claves de F1 que comprobar en sus tres espacios', () => {
    for (const namespace of F1_NAMESPACES) {
      expect(leafKeys(dictionaries.es[namespace] as Dictionary).length).toBeGreaterThan(0)
    }
    expect(f1Keys.length).toBeGreaterThanOrEqual(50)
  })

  it.each(f1Keys)('%s tiene texto en es y en', (key) => {
    for (const locale of ['es', 'en'] as const) {
      const value = lookup(dictionaries[locale], key)
      expect(typeof value, `${locale}: ${key}`).toBe('string')
      expect((value as string).trim(), `${locale}: ${key}`).not.toBe('')
    }
  })

  it('ninguna clave de F1 está huérfana: todas se usan en el código', () => {
    const orphans = f1Keys.filter((key) => !allSource.includes(`'${key}'`) && !allSource.includes(`"${key}"`))
    expect(orphans).toEqual([])
  })

  it('toda clave literal que se pasa a t() existe en los dos idiomas', () => {
    const missing: string[] = []
    for (const { file, text } of sources) {
      for (const match of text.matchAll(/\bt\(\s*'([a-zA-Z][\w]*(?:\.[\w]+)+)'/g)) {
        const key = match[1]
        for (const locale of ['es', 'en'] as const) {
          if (typeof lookup(dictionaries[locale], key) !== 'string') missing.push(`${locale}: ${key} (${file})`)
        }
      }
    }
    expect(missing).toEqual([])
  })
})
