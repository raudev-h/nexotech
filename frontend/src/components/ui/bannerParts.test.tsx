import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import type { ReactNode } from 'react'
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '../../features/i18n/I18nProvider'
import { translate, type TranslationKey } from '../../features/i18n/i18n'
import { CategoryPill } from './CategoryPill'
import { DecorativeRings } from './DecorativeRings'
import { MetaRow } from './MetaRow'
import { PhotoScreen } from './PhotoScreen'

const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')
const label = (key: TranslationKey) => translate('es', key)

function hex(value: string) {
  const n = Number.parseInt(value.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
function luminance([r, g, b]: number[]) {
  const lin = (v: number) => {
    const c = v / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
}
function contrast(a: string, b: string) {
  const [hi, lo] = [luminance(hex(a)), luminance(hex(b))].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}
function renderEs(ui: ReactNode) {
  return render(<I18nProvider initialLocale="es">{ui}</I18nProvider>)
}

describe('tokens, fuente y velo del estilo banner (T-FE-17b.01)', () => {
  const photo = /\.photo-theme\s*\{([^}]*)\}/.exec(css)?.[1] ?? ''

  it('el tema de foto define un único acento azul legible sobre el fondo oscuro', () => {
    const accent = /--accent:\s*(#[0-9a-fA-F]{6})/.exec(photo)?.[1]
    const canvas = /--canvas:\s*(#[0-9a-fA-F]{6})/.exec(photo)?.[1]
    expect(accent).toBeDefined()
    expect(contrast(accent!, canvas!)).toBeGreaterThanOrEqual(4.5)
    expect(photo).toMatch(/--fg-soft:\s*rgb\(255 255 255 \/ 0\.[0-9]+\)/)
    expect(css).toMatch(/--color-accent:\s*var\(--accent\)/)
    expect(css).toMatch(/--color-fg-soft:\s*var\(--fg-soft\)/)
  })

  it('Inter va en el repo con su licencia y solo se aplica en el tema de foto', () => {
    const face = /@font-face\s*\{([^}]*)\}/.exec(css)?.[1] ?? ''
    expect(face).toMatch(/font-family:\s*"Inter"/)
    expect(face).toMatch(/url\("\.\/assets\/fonts\/InterVariable-latin\.woff2"\)\s*format\("woff2"\)/)
    expect(face).toMatch(/font-display:\s*swap/)
    expect(readFileSync(resolve(cwd(), 'src/assets/fonts/OFL.txt'), 'utf8')).toMatch(/SIL Open Font License/)
    expect(
      readFileSync(resolve(cwd(), 'src/assets/fonts/InterVariable-latin.woff2')).subarray(0, 4).toString(),
    ).toBe('wOF2')
    expect(photo).toMatch(/font-family:\s*"Inter",/)
    // Sin servicios externos de fuentes.
    expect(css).not.toMatch(/fonts\.googleapis|@import url\(/)
  })

  it('PhotoScreen pinta, si se pide, un velo degradado desde la izquierda que no tapa la derecha', () => {
    const { container } = renderEs(
      <PhotoScreen background="vacantes" scrim="left">
        <p>Texto</p>
      </PhotoScreen>,
    )
    const scrim = container.querySelector('[data-scrim="left"]')
    expect(scrim).not.toBeNull()
    expect(scrim).toHaveAttribute('aria-hidden', 'true')
    expect(scrim).toHaveClass('photo-scrim-left')
    const rule = /\.photo-scrim-left\s*\{([\s\S]*?)\n\}/.exec(css)?.[1] ?? ''
    expect(rule).toMatch(/linear-gradient\(\s*to right/)
    expect(rule).toMatch(/transparent/)
  })

  it('sin `scrim` no hay velo', () => {
    const { container } = renderEs(
      <PhotoScreen background="login">
        <p>Texto</p>
      </PhotoScreen>,
    )
    expect(container.querySelector('[data-scrim]')).toBeNull()
  })
})

describe('primitivas del banner (T-FE-17b.03)', () => {
  it('CategoryPill muestra el texto con un icono decorativo en acento', () => {
    renderEs(<CategoryPill label="Nivel">Junior</CategoryPill>)
    const pill = screen.getByText('Junior').closest('[data-pill]') as HTMLElement
    expect(pill).toHaveClass('rounded-full')
    expect(pill).toHaveTextContent('Nivel: Junior')
    const icon = pill.querySelector('svg')!
    expect(icon).toHaveAttribute('aria-hidden', 'true')
    expect(icon.getAttribute('class')).toMatch(/text-accent/)
  })

  it('MetaRow muestra modalidad, ubicación y publicación con iconos y nombre accesible', () => {
    renderEs(<MetaRow modality="onsite" location="Madrid" publishedAt="2026-11-01T09:00:00.000Z" />)

    const list = screen.getByRole('list', { name: label('jobPosting.detail.summary') })
    const items = within(list).getAllByRole('listitem')
    expect(items).toHaveLength(3)
    expect(items[0]).toHaveTextContent(
      `${label('jobPosting.form.modality')}: ${label('jobPosting.modality.onsite')}`,
    )
    expect(items[1]).toHaveTextContent(`${label('jobPosting.form.location')}: Madrid`)
    expect(items[2]).toHaveTextContent(`${label('jobPosting.detail.publishedAt')}: 1 de noviembre de 2026`)
    for (const item of items) {
      expect(item.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
    }
  })

  it('MetaRow omite la ubicación y la fecha si no las hay', () => {
    renderEs(<MetaRow modality="remote" location={null} publishedAt={null} />)
    const items = within(screen.getByRole('list')).getAllByRole('listitem')
    expect(items).toHaveLength(1)
    expect(items[0]).toHaveTextContent(label('jobPosting.modality.remote'))
  })

  it('DecorativeRings no se anuncia ni captura el puntero', () => {
    const { container } = render(<DecorativeRings />)
    const rings = container.firstElementChild as HTMLElement
    expect(rings).toHaveAttribute('aria-hidden', 'true')
    expect(rings).toHaveClass('pointer-events-none')
    expect(rings.querySelectorAll('[data-ring]')).toHaveLength(2)
  })
})
