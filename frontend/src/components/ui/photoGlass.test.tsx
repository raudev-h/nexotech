import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '../../features/i18n/I18nProvider'
import { translate } from '../../features/i18n/i18n'
import { setReducedMotion } from '../../test/matchMedia'
import App from '../../app/App'
import { ParticleBackground } from '../ParticleBackground'
import { BrandLogo } from './BrandLogo'
import { GlassPanel } from './GlassPanel'
import { PhotoBackground } from './PhotoBackground'
import { PHOTO_BACKGROUNDS } from './photoBackgrounds'
import { PhotoScreen } from './PhotoScreen'

const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('estilo cristal (T-FE-15.04)', () => {
  it('GlassPanel es transparente, con borde fino y desenfoque, sin color de relleno', () => {
    render(<GlassPanel as="section">Contenido</GlassPanel>)

    const panel = screen.getByText('Contenido')
    expect(panel.tagName).toBe('SECTION')
    expect(panel).toHaveClass('bg-glass', 'border-glass-line', 'backdrop-blur-md')
    // Oscurece lo que queda detrás (sin taparlo ni añadir color) para que el
    // texto blanco llegue a 4.5:1 incluso sobre zonas claras de la foto (T-FE-17).
    expect(panel).toHaveClass('backdrop-brightness-50')
    expect(panel).toHaveAttribute('data-glass')
  })

  it('PhotoScreen fija el tema de foto (texto blanco, esquema oscuro) en su subárbol', () => {
    const { container } = render(
      <I18nProvider initialLocale="es">
        <PhotoScreen background="login">
          <p>Texto</p>
        </PhotoScreen>
      </I18nProvider>,
    )

    const root = container.firstElementChild as HTMLElement
    expect(root).toHaveClass('photo-theme', 'scheme-dark', 'text-fg')
  })

  it('en el tema de foto los tokens pasan a blanco translúcido y la marca pierde el color', () => {
    const block = /\.photo-theme\s*\{([^}]*)\}/.exec(css)?.[1] ?? ''
    expect(block).toMatch(/--fg:\s*#ffffff/)
    expect(block).toMatch(/--fg-muted:\s*rgb\(255 255 255 \/ 0\.95\)/)
    expect(block).toMatch(/--fg-subtle:\s*rgb\(255 255 255 \/ 0\.9\)/)
    expect(block).toMatch(/--brand:\s*rgb\(255 255 255 \/ [0-9.]+\)/)
    expect(block).toMatch(/--line:\s*rgb\(255 255 255 \/ [0-9.]+\)/)
    expect(block).toMatch(/--surface:\s*rgb\(255 255 255 \/ [0-9.]+\)/)
  })

  it('en el login, el selector de idioma usa el tema de foto', async () => {
    window.history.replaceState({}, '', '/login')
    render(<App />)

    await screen.findByRole('heading', { level: 1, name: translate('es', 'auth.loginTitle') })
    expect(
      screen.getByRole('combobox', { name: translate('es', 'common.language') }).closest('.photo-theme'),
    ).not.toBeNull()
  })

  it('el login no ofrece el selector de tema: su aspecto no depende del tema', async () => {
    window.history.replaceState({}, '', '/login')
    render(<App />)

    await screen.findByRole('heading', { level: 1, name: translate('es', 'auth.loginTitle') })
    expect(
      screen.queryByRole('combobox', { name: translate('es', 'theme.label') }),
    ).not.toBeInTheDocument()
  })

  it.each(['light', 'dark'] as const)(
    'con el tema %s guardado, el login sigue en el tema de foto y sin selector',
    async (scheme) => {
      localStorage.setItem('nexotech.colorScheme', scheme)
      window.history.replaceState({}, '', '/login')
      render(<App />)

      const heading = await screen.findByRole('heading', {
        level: 1,
        name: translate('es', 'auth.loginTitle'),
      })
      expect(heading.closest('.photo-theme')).toHaveClass('scheme-dark')
      expect(
        screen.queryByRole('combobox', { name: translate('es', 'theme.label') }),
      ).not.toBeInTheDocument()
    },
  )

  it('fuera de las pantallas con foto el selector de tema sigue disponible', () => {
    window.history.replaceState({}, '', '/ruta-sin-foto')
    render(<App />)

    expect(
      screen.getByRole('combobox', { name: translate('es', 'theme.label') }),
    ).toBeInTheDocument()
  })

  it('el login usa el tema de foto y su panel es cristal', async () => {
    window.history.replaceState({}, '', '/login')
    render(<App />)

    const heading = await screen.findByRole('heading', {
      level: 1,
      name: translate('es', 'auth.loginTitle'),
    })
    expect(heading.closest('[data-glass]')).not.toBeNull()
    expect(heading.closest('.photo-theme')).not.toBeNull()
  })
})

describe('fondos fotográficos optimizados (T-FE-15.05)', () => {
  it.each(Object.keys(PHOTO_BACKGROUNDS) as (keyof typeof PHOTO_BACKGROUNDS)[])(
    '%s es una imagen decorativa WebP a pantalla completa con srcset',
    (name) => {
      const { container } = render(<PhotoBackground background={name} />)
      const image = container.querySelector('img') as HTMLImageElement

      expect(image).toHaveAttribute('alt', '')
      expect(image.getAttribute('src')).toMatch(/\.webp$/)
      const candidates = (image.getAttribute('srcset') ?? '').split(',').map((part) => part.trim())
      expect(candidates).toHaveLength(2)
      for (const candidate of candidates) expect(candidate).toMatch(/\.webp \d+w$/)
      expect(image).toHaveAttribute('sizes', '100vw')
      expect(image).toHaveAttribute('fetchpriority', 'high')
      expect(image).toHaveClass('fixed', 'inset-0', 'object-cover')
    },
  )

  it('las fotos originales PNG/JPG no entran en el bundle', () => {
    const sources = readFileSync(resolve(cwd(), 'src/components/ui/photoBackgrounds.ts'), 'utf8')
    expect(sources).not.toMatch(/\.(png|jpe?g)['"]/)
  })
})

describe('movimiento reducido (T-FE-15.05, RNF-FE-05)', () => {
  function stubCanvas() {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      clearRect: vi.fn(),
      beginPath: vi.fn(),
      arc: vi.fn(),
      fill: vi.fn(),
      setTransform: vi.fn(),
    } as unknown as CanvasRenderingContext2D)
    vi.spyOn(HTMLCanvasElement.prototype, 'getBoundingClientRect').mockReturnValue({
      width: 400,
      height: 300,
    } as DOMRect)
  }

  it('con movimiento reducido las partículas no se animan', () => {
    stubCanvas()
    setReducedMotion(true)
    const frame = vi.spyOn(window, 'requestAnimationFrame')

    render(<ParticleBackground />)

    expect(frame).not.toHaveBeenCalled()
  })

  it('sin preferencia, las partículas se animan', () => {
    stubCanvas()
    setReducedMotion(false)
    const frame = vi.spyOn(window, 'requestAnimationFrame').mockReturnValue(1)

    render(<ParticleBackground />)

    expect(frame).toHaveBeenCalled()
  })

  it('las transiciones de movimiento solo se activan sin preferencia de movimiento reducido', () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: no-preference\)/)
  })
})

describe('identidad NEXOTECH (T-FE-15.06)', () => {
  const html = readFileSync(resolve(cwd(), 'index.html'), 'utf8')
  const favicon = readFileSync(resolve(cwd(), 'public/favicon.svg'), 'utf8')

  it('el logotipo es una imagen accesible con el nombre del producto', () => {
    render(
      <I18nProvider initialLocale="es">
        <BrandLogo />
      </I18nProvider>,
    )

    expect(screen.getByRole('img', { name: translate('es', 'common.appName') })).toBeInTheDocument()
  })

  it('el login muestra el logotipo', async () => {
    window.history.replaceState({}, '', '/login')
    render(<App />)

    expect(
      await screen.findByRole('img', { name: translate('es', 'common.appName') }),
    ).toBeInTheDocument()
  })

  it('index.html declara theme-color para los dos esquemas', () => {
    expect(html).toMatch(/<meta name="theme-color" media="\(prefers-color-scheme: light\)" content="#[0-9a-f]{6}"/)
    expect(html).toMatch(/<meta name="theme-color" media="\(prefers-color-scheme: dark\)" content="#[0-9a-f]{6}"/)
  })

  it('index.html incluye Open Graph básico', () => {
    for (const property of ['og:title', 'og:description', 'og:type', 'og:site_name', 'og:locale']) {
      expect(html).toContain(`<meta property="${property}"`)
    }
  })

  it('el favicon es el de NEXOTECH y se adapta al esquema', () => {
    expect(favicon).not.toContain('#863bff')
    expect(favicon).toContain('prefers-color-scheme: dark')
  })

  // T-FE-17b.01: Inter se sirve desde el repo (no desde un servicio externo)
  // y solo en el tema de foto; el resto sigue con la pila del sistema.
  it('no se cargan fuentes externas; la única fuente propia está en el repo', () => {
    expect(html).not.toMatch(/fonts\.googleapis|fonts\.gstatic|@font-face/)
    expect(css).not.toMatch(/@import url\(/)
    expect(css.match(/@font-face/g)).toHaveLength(1)
    expect(css).toMatch(/src:\s*url\("\.\/assets\/fonts\//)
  })
})
