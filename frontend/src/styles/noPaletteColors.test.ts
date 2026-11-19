import { readdirSync, readFileSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * Todo color de la interfaz sale de los tokens de `src/index.css`
 * (T-FE-15.03). Este test falla si un componente usa directamente un color de
 * la paleta de Tailwind (`slate-*`, `blue-*`, `white`…): así el tema claro y
 * oscuro y el estilo cristal cambian en un único sitio.
 */
const SRC = resolve(cwd(), 'src')

const PALETTE =
  'slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|white|black'
const UTILITIES =
  'bg|text|border|border-[trbl]|border-[xy]|ring|ring-offset|outline|divide|from|via|to|fill|stroke|decoration|placeholder|accent|caret|shadow'
const PALETTE_CLASS = new RegExp(
  `(?<![\\w-])(?:[a-z-]+:)*(?:${UTILITIES})-(?:${PALETTE})(?:-\\d{2,3})?(?:\\/\\d+)?(?![\\w-])`,
  'g',
)

function sourceFiles(directory: string): string[] {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name)
    if (entry.isDirectory()) return entry.name === 'test' ? [] : sourceFiles(path)
    return /\.tsx?$/.test(entry.name) && !entry.name.includes('.test.') ? [path] : []
  })
}

describe('colores solo desde tokens (T-FE-15.03)', () => {
  it('ningún componente usa colores de la paleta de Tailwind', () => {
    const offenders = sourceFiles(SRC).flatMap((file) =>
      [...readFileSync(file, 'utf8').matchAll(PALETTE_CLASS)].map(
        (match) => `${relative(SRC, file)}: ${match[0]}`,
      ),
    )

    expect(offenders).toEqual([])
  })

  it('el detector reconoce las clases prohibidas', () => {
    const sample = 'rounded bg-slate-900/60 hover:text-blue-200 border-white/20 focus:ring-red-500'
    expect(sample.match(PALETTE_CLASS)).toEqual([
      'bg-slate-900/60',
      'hover:text-blue-200',
      'border-white/20',
      'focus:ring-red-500',
    ])
    expect('bg-surface text-fg border-line-strong text-link'.match(PALETTE_CLASS)).toBeNull()
  })

  it('los controles de formulario comparten una sola primitiva', () => {
    const duplicated = sourceFiles(SRC).filter((file) =>
      /const inputClasses\s*=/.test(readFileSync(file, 'utf8')),
    )
    expect(duplicated.map((file) => relative(SRC, file))).toEqual([])

    for (const file of [
      'features/auth/LoginForm.tsx',
      'features/job-postings/JobPostingForm.tsx',
      'features/public-jobs/PublicJobFilters.tsx',
      'components/ui/LanguageSelector.tsx',
      'features/theme/ThemeSelector.tsx',
    ]) {
      expect(readFileSync(join(SRC, file), 'utf8'), file).toContain('controlClassName')
    }
  })
})
