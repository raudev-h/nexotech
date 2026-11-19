import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * Tokens de diseño (T-FE-15.01). Los valores crudos viven en `src/index.css`
 * como `--<token>-light` y `--<token>-dark`; aquí se comprueba que existen y
 * que cada par de uso cumple el contraste WCAG en los dos modos (RNF-FE-06).
 */
const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')

const SEMANTIC_TOKENS = [
  'canvas',
  'surface',
  'sunken',
  'hover',
  'fg',
  'fg-muted',
  'fg-subtle',
  'line',
  'line-strong',
  'brand',
  'brand-hover',
  'on-brand',
  'link',
  'link-hover',
  'focus',
  'danger',
  'danger-hover',
  'on-danger',
  'danger-fg',
  'danger-soft',
  'success',
  'success-fg',
  'success-soft',
  'warning',
  'warning-fg',
  'warning-soft',
] as const

type Token = (typeof SEMANTIC_TOKENS)[number]
type Mode = 'light' | 'dark'

function raw(token: Token, mode: Mode): string {
  const match = new RegExp(`--${token}-${mode}:\\s*(#[0-9a-fA-F]{6})\\s*;`).exec(css)
  if (!match?.[1]) throw new Error(`Falta --${token}-${mode} como #rrggbb en index.css`)
  return match[1]
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((index) => {
    const channel = parseInt(hex.slice(index, index + 2), 16) / 255
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  }) as [number, number, number]
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number]
  return (light + 0.05) / (dark + 0.05)
}

const SURFACES: Token[] = ['canvas', 'surface', 'sunken']
const TEXT_ON_SURFACES: Token[] = [
  'fg',
  'fg-muted',
  'fg-subtle',
  'link',
  'link-hover',
  'danger-fg',
  'success-fg',
  'warning-fg',
]
/** Texto sobre un fondo propio: [texto, fondo]. */
const TEXT_ON_FILLS: [Token, Token][] = [
  ['on-brand', 'brand'],
  ['on-brand', 'brand-hover'],
  ['on-danger', 'danger'],
  ['on-danger', 'danger-hover'],
  ['fg', 'hover'],
  ['danger-fg', 'danger-soft'],
  ['success-fg', 'success-soft'],
  ['warning-fg', 'warning-soft'],
]
/** Componentes de interfaz y foco: 3:1 (WCAG 1.4.11). */
const UI_ON_SURFACES: Token[] = ['line-strong', 'focus', 'danger', 'success', 'warning']

describe('tokens de diseño (T-FE-15.01)', () => {
  it.each(SEMANTIC_TOKENS)('%s tiene valor claro y oscuro', (token) => {
    expect(raw(token, 'light')).toMatch(/^#/)
    expect(raw(token, 'dark')).toMatch(/^#/)
  })

  it('la raíz admite los dos esquemas y usa light-dark() con alternativa por media query', () => {
    expect(css).toMatch(/color-scheme:\s*light dark/)
    expect(css).toContain('light-dark(var(--fg-light), var(--fg-dark))')
    expect(css).toMatch(/@media \(prefers-color-scheme: dark\)/)
    expect(css).toMatch(/@supports \(color: light-dark\(white, black\)\)/)
  })

  it('Tailwind expone los tokens como utilidades (@theme inline)', () => {
    expect(css).toMatch(/@theme inline\s*\{[^}]*--color-fg:\s*var\(--fg\)/s)
    expect(css).toMatch(/@theme inline\s*\{[^}]*--color-surface:\s*var\(--surface\)/s)
  })

  for (const mode of ['light', 'dark'] as const) {
    describe(`modo ${mode}`, () => {
      for (const surface of SURFACES) {
        it.each(TEXT_ON_SURFACES)(`%s sobre ${surface} llega a 4.5:1`, (text) => {
          expect(contrast(raw(text, mode), raw(surface, mode))).toBeGreaterThanOrEqual(4.5)
        })

        it.each(UI_ON_SURFACES)(`%s sobre ${surface} llega a 3:1`, (ui) => {
          expect(contrast(raw(ui, mode), raw(surface, mode))).toBeGreaterThanOrEqual(3)
        })
      }

      it.each(TEXT_ON_FILLS)('%s sobre %s llega a 4.5:1', (text, fill) => {
        expect(contrast(raw(text, mode), raw(fill, mode))).toBeGreaterThanOrEqual(4.5)
      })
    })
  }
})
