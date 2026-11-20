import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * Cobertura del rediseño (T-FE-18.04). Cada área que exige la tarea tiene un
 * archivo de tests con un bloque reconocible: si alguien borra o renombra uno,
 * este test lo señala. La accesibilidad automática no usa `axe-core` (sin
 * dependencias nuevas): se mide con Lighthouse y la checklist.
 */
const AREAS: readonly [area: string, file: string, marker: RegExp][] = [
  ['contraste de tokens', 'src/styles/tokens.test.ts', /contraste|contrast/i],
  ['tema claro/oscuro', 'src/features/theme/theme.test.tsx', /tema|theme/i],
  ['idioma de la página (lang)', 'src/app/documentMeta.test.tsx', /idioma de la página/],
  ['título por ruta', 'src/app/documentMeta.test.tsx', /título por ruta/],
  ['foco al navegar', 'src/app/routeFocus.test.tsx', /foco/],
  ['cabecera por sesión y ruta', 'src/app/shell.test.tsx', /cabecera común/],
  ['recuento de la landing', 'src/features/public-jobs/landingPhoto.test.tsx', /recuento siempre visible/],
  ['carga al hacer scroll', 'src/features/public-jobs/landingPhoto.test.tsx', /carga al hacer scroll/],
  ['fondos fotográficos', 'src/components/ui/photoGlass.test.tsx', /fondos fotográficos/],
  ['búsqueda de habilidades', 'src/features/skills/skillSearch.test.tsx', /describe\(/],
  ['filtro por estado del panel', 'src/features/job-postings/panelStatusFilter.test.tsx', /describe\(/],
  ['estilo banner', 'src/components/ui/bannerParts.test.tsx', /estilo banner/],
  ['cabecera que reaparece', 'src/features/public-jobs/headerReveal.test.tsx', /reaparece/],
  ['transiciones de vista', 'src/app/viewTransition.test.tsx', /transición/],
  ['filtro sin parpadeo', 'src/features/public-jobs/filterTransition.test.tsx', /sin parpadeo/],
]

describe('cobertura de tests del rediseño (T-FE-18.04)', () => {
  it.each(AREAS)('%s: %s', (_area, file, marker) => {
    const path = resolve(cwd(), file)
    expect(existsSync(path)).toBe(true)
    const source = readFileSync(path, 'utf8')
    expect(source).toMatch(marker)
    expect(source).toMatch(/\bit(\.each\([^)]*\))?\(/)
  })

  it('no se añade axe-core ni otra herramienta de accesibilidad como dependencia', () => {
    const pkg = JSON.parse(readFileSync(resolve(cwd(), 'package.json'), 'utf8')) as {
      dependencies?: Record<string, string>
      devDependencies?: Record<string, string>
    }
    const names = Object.keys({ ...pkg.dependencies, ...pkg.devDependencies })
    expect(names.filter((name) => /axe|pa11y|lighthouse/.test(name))).toEqual([])
  })
})
