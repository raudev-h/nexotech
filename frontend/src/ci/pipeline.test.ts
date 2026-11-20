import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * Configuración de CI del frontend (T-FE-18.01 a T-FE-18.03). Se lee
 * `.gitlab-ci.yml` como texto, sin dependencias nuevas: cada job es el bloque
 * que empieza en `nombre:` a principio de línea y acaba en el siguiente.
 */
const pipeline = readFileSync(resolve(cwd(), '..', '.gitlab-ci.yml'), 'utf8').replace(/\r\n/g, '\n')

function job(name: string): string {
  const start = pipeline.search(new RegExp(`^${name.replace('.', '\\.')}:\\s*$`, 'm'))
  if (start === -1) return ''
  const rest = pipeline.slice(start + name.length + 1)
  const end = rest.search(/^[^\s#]/m)
  return end === -1 ? rest : rest.slice(0, end)
}

describe('job frontend-test (T-FE-18.01)', () => {
  const block = job('frontend-test')

  it('existe, extiende .frontend y corre en la etapa de tests', () => {
    expect(block).not.toBe('')
    expect(block).toMatch(/extends:\s*\.frontend/)
    expect(block).toMatch(/stage:\s*test/)
  })

  it('ejecuta la suite completa (incluida la paridad ES/EN) y es bloqueante', () => {
    expect(block).toMatch(/-\s*npm run test\s*$/m)
    expect(block).not.toMatch(/allow_failure:\s*true/)
  })

  it('la suite incluye la paridad de diccionarios que lo haría fallar si falta una clave', () => {
    const parity = readFileSync(resolve(cwd(), 'src/features/i18n/dictionaryParity.test.ts'), 'utf8')
    expect(parity).toMatch(/en\.json|locales\/en/)
  })
})

describe('deriva del contrato (T-FE-18.02)', () => {
  const exportJob = job('contract-export')
  const checkJob = job('frontend-contract')

  it('un job del backend exporta /openapi.json a frontend/openapi/openapi.json como artefacto', () => {
    expect(exportJob).toMatch(/extends:\s*\.backend/)
    expect(exportJob).toMatch(/app\.openapi\(\)/)
    expect(exportJob).toMatch(/indent=2/)
    expect(exportJob).toMatch(/\.\.\/frontend\/openapi\/openapi\.json/)
    expect(exportJob).toMatch(/artifacts:[\s\S]*frontend\/openapi\/openapi\.json/)
  })

  it('otro job regenera los tipos y falla si cambian el contrato o types.gen.ts', () => {
    expect(checkJob).toMatch(/extends:\s*\.frontend/)
    expect(checkJob).toMatch(/needs:[\s\S]*contract-export/)
    expect(checkJob).toMatch(/npm run generate:api/)
    expect(checkJob).toMatch(
      /git diff --exit-code -- openapi\/openapi\.json src\/lib\/api\/types\.gen\.ts/,
    )
    expect(checkJob).not.toMatch(/allow_failure:\s*true/)
  })
})

describe('smoke del frontend servido (T-FE-18.03)', () => {
  const smoke = job('docker-smoke')

  it.each(['http://127.0.0.1:8080/', 'http://127.0.0.1:8080/api/v1/job-openings', 'http://127.0.0.1:8080/api/v1/skills'])(
    'comprueba %s desde el contenedor web (nginx y su proxy)',
    (url) => {
      expect(smoke).toContain(`docker compose exec -T web wget -qO- ${url}`)
    },
  )

  it('comprueba que la portada es la app y que la API responde JSON', () => {
    expect(smoke).toMatch(/grep -q '<div id="root">'/)
    expect(smoke).toMatch(/grep -q '"items"'/)
  })
})
