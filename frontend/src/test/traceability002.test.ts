import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * T-FE-26.07: cada CA con parte de interfaz de la tabla §11 de
 * `specs/002-postulaciones/frontend/plan.md` tiene al menos un test con su id
 * en el nombre (`it`, `test` o `describe`).
 */

const UI_CRITERIA = [
  // RF-B-07: no enviar (02), 13, 14 y mostrar los errores de 03, 05–09.
  'CA-B-07-02',
  'CA-B-07-03',
  'CA-B-07-05',
  'CA-B-07-06',
  'CA-B-07-07',
  'CA-B-07-08',
  'CA-B-07-09',
  'CA-B-07-13',
  'CA-B-07-14',
  // RF-B-08
  'CA-B-08-01',
  'CA-B-08-06',
  'CA-B-08-07',
  // RF-B-09
  'CA-B-09-01',
  'CA-B-09-02',
  'CA-B-09-03',
  'CA-B-09-04',
  'CA-B-09-05',
  'CA-B-09-06',
  'CA-B-09-07',
  // RF-F1-07
  'CA-F1-07-02',
  // RF-F6-01
  'CA-F6-01-01',
  'CA-F6-01-02',
  'CA-F6-01-03',
] as const

const TEST_FILE = /\.test\.(ts|tsx)$/
/** Línea que abre un test o un bloque: `it(`, `it.each(...)(`, `test(`, `describe(`. */
const TEST_TITLE_LINE = /\b(it|test|describe)(\.\w+)?\(|\]\)\(/

function testFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((entry) => {
    const path = join(dir, entry)
    if (statSync(path).isDirectory()) return testFiles(path)
    return TEST_FILE.test(entry) ? [path] : []
  })
}

const self = 'traceability002.test.ts'
const titleLines = testFiles(resolve(cwd(), 'src'))
  .filter((file) => !file.endsWith(self))
  .flatMap((file) => readFileSync(file, 'utf8').split(/\r?\n/))
  .filter((line) => TEST_TITLE_LINE.test(line))

describe('trazabilidad de 002 en el frontend (T-FE-26.07, plan §11)', () => {
  it.each(UI_CRITERIA)('%s tiene un test con su id en el nombre', (criterion) => {
    expect(titleLines.some((line) => line.includes(criterion))).toBe(true)
  })

  it('la tabla §11 del plan nombra los mismos RF que cubre esta lista', () => {
    const plan = readFileSync(
      resolve(cwd(), '..', 'specs/002-postulaciones/frontend/plan.md'),
      'utf8',
    )
    const section = plan.slice(plan.indexOf('## 11.'), plan.indexOf('## 12.'))
    for (const rf of ['RF-B-07', 'RF-B-08', 'RF-B-09', 'RF-F1-07', 'RF-F6-01']) {
      expect(section, rf).toContain(`| ${rf} |`)
      expect(UI_CRITERIA.some((criterion) => criterion.startsWith(rf.replace('RF', 'CA')))).toBe(true)
    }
  })
})
