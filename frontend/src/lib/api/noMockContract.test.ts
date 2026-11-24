import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * T-FE-27.05: el contrato simulado de D-FE-33 se retira. El frontend solo
 * conoce el `/openapi.json` del backend (constitución XI, D-FE-30).
 */

const root = cwd()
const SOURCE_FILE = /\.(ts|tsx)$/

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((entry) => {
    const path = join(dir, entry)
    if (statSync(path).isDirectory()) return sourceFiles(path)
    return SOURCE_FILE.test(entry) ? [path] : []
  })
}

// Pausado en la rama de la 003: el `/openapi.json` real aún no publica los
// campos de la 003 y su frontend sigue usando el mock. Lo reactiva la Fase 6
// de `specs/003-perfil-verificado/frontend/tasks.md`, que borra el mock.
describe.skip('sin contrato simulado (T-FE-27.05)', () => {
  it('no existen el mock ni sus tipos generados', () => {
    expect(existsSync(resolve(root, 'openapi/applications.mock.json'))).toBe(false)
    expect(existsSync(resolve(root, 'src/lib/api/applications.mock.gen.ts'))).toBe(false)
  })

  it('package.json ya no tiene el script generate:api:mock', () => {
    const pkg = JSON.parse(readFileSync(resolve(root, 'package.json'), 'utf8')) as {
      scripts: Record<string, string>
    }

    expect(pkg.scripts).not.toHaveProperty('generate:api:mock')
    expect(JSON.stringify(pkg.scripts)).not.toContain('applications.mock')
  })

  it('ningún archivo de src/ importa applications.mock', () => {
    const importer = /from\s+['"][^'"]*applications\.mock[^'"]*['"]|import\(\s*['"][^'"]*applications\.mock/
    const offenders = sourceFiles(resolve(root, 'src'))
      .filter((file) => !file.endsWith('noMockContract.test.ts'))
      .filter((file) => importer.test(readFileSync(file, 'utf8')))

    expect(offenders).toEqual([])
  })
})
