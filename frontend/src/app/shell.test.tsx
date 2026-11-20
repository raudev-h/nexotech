import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { saveSession } from '../features/auth/authStorage'
import { LOCALE_STORAGE_KEY, translate, type TranslationKey } from '../features/i18n/i18n'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../test/msw/state'
import App from './App'

const t = (key: TranslationKey) => translate('es', key)

function startSession() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
}

function renderAt(path: string) {
  window.history.replaceState({}, '', path)
  return render(<App />)
}

/** La cabecera del sitio: el `<header>` que no está dentro de `<main>` (las páginas tienen el suyo). */
function header() {
  const site = screen.getAllByRole('banner').filter((element) => !element.closest('main'))
  expect(site).toHaveLength(1)
  return site[0] as HTMLElement
}

function mainNav() {
  return within(header()).getByRole('navigation', { name: t('nav.label') })
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('cabecera común (T-FE-16.01)', () => {
  it('sin sesión: marca enlazada a la landing y acceso para reclutadores', () => {
    renderAt('/')

    const brand = within(header()).getByRole('link', { name: t('common.appName') })
    expect(brand).toHaveAttribute('href', '/')
    expect(brand).toHaveAttribute('aria-current', 'page')
    expect(within(mainNav()).getByRole('link', { name: t('nav.recruiterAccess') })).toHaveAttribute(
      'href',
      '/login',
    )
    expect(within(header()).queryByRole('button', { name: t('auth.logout') })).not.toBeInTheDocument()
    expect(within(header()).getByRole('combobox', { name: t('common.language') })).toBeInTheDocument()
    // La landing es una pantalla con foto: su aspecto no depende del tema.
    expect(within(header()).queryByRole('combobox', { name: t('theme.label') })).toBeNull()
  })

  it('en las pantallas sin foto (panel) sí se ofrece el selector de tema', async () => {
    startSession()
    renderAt('/panel')

    await screen.findByRole('heading', { level: 1, name: t('panel.title') })
    expect(within(header()).getByRole('combobox', { name: t('theme.label') })).toBeInTheDocument()
  })

  it('con sesión: enlace al panel y cerrar sesión', async () => {
    startSession()
    renderAt('/')

    const panel = await within(mainNav()).findByRole('link', { name: t('nav.panel') })
    expect(panel).toHaveAttribute('href', '/panel')
    expect(panel).not.toHaveAttribute('aria-current')
    expect(
      within(mainNav()).queryByRole('link', { name: t('nav.recruiterAccess') }),
    ).not.toBeInTheDocument()
    expect(within(header()).getByRole('button', { name: t('auth.logout') })).toBeInTheDocument()
  })

  it('en el panel el enlace marca la página actual y solo hay un «Cerrar sesión»', async () => {
    startSession()
    renderAt('/panel')

    const panel = await within(mainNav()).findByRole('link', { name: t('nav.panel') })
    expect(panel).toHaveAttribute('aria-current', 'page')
    await screen.findByRole('heading', { level: 1, name: t('panel.title') })
    expect(screen.getAllByRole('button', { name: t('auth.logout') })).toHaveLength(1)
    expect(within(header()).getByRole('link', { name: t('common.appName') })).not.toHaveAttribute(
      'aria-current',
    )
  })

  it('cerrar sesión desde la cabecera vuelve a mostrar el acceso para reclutadores', async () => {
    startSession()
    renderAt('/')
    const user = userEvent.setup()

    await user.click(await within(header()).findByRole('button', { name: t('auth.logout') }))

    expect(
      await within(mainNav()).findByRole('link', { name: t('nav.recruiterAccess') }),
    ).toBeInTheDocument()
    expect(sessionStorage.getItem('nexotech.session')).toBeNull()
  })

  it('en el panel la cabecera es sólida con tokens', async () => {
    startSession()
    renderAt('/panel')

    await screen.findByRole('heading', { level: 1, name: t('panel.title') })
    expect(header()).toHaveClass('bg-surface', 'border-line')
    expect(header().closest('.photo-theme')).toBeNull()
  })

  it('en el login la cabecera es transparente sobre la foto, sin tema ni enlace al propio login', async () => {
    renderAt('/login')

    await screen.findByRole('heading', { level: 1, name: t('auth.loginTitle') })
    expect(header()).toHaveClass('photo-theme', 'absolute')
    expect(header()).not.toHaveClass('bg-surface')
    expect(within(header()).getByRole('link', { name: t('common.appName') })).toBeInTheDocument()
    expect(within(header()).queryByRole('link', { name: t('nav.recruiterAccess') })).toBeNull()
    expect(within(header()).queryByRole('combobox', { name: t('theme.label') })).toBeNull()
  })

  it('el enlace al panel navega y lleva el foco al título del panel', async () => {
    startSession()
    renderAt('/')
    const user = userEvent.setup()

    await user.click(await within(mainNav()).findByRole('link', { name: t('nav.panel') }))

    const heading = await screen.findByRole('heading', { level: 1, name: t('panel.title') })
    await waitFor(() => expect(heading).toHaveFocus())
    expect(window.location.pathname).toBe('/panel')
  })

  it('se recorre con Tab en orden: salto, marca, navegación, idioma y tema', async () => {
    renderAt('/ruta-sin-foto')
    const user = userEvent.setup()

    await user.tab()
    expect(screen.getByRole('link', { name: t('nav.skipToContent') })).toHaveFocus()
    await user.tab()
    expect(within(header()).getByRole('link', { name: t('common.appName') })).toHaveFocus()
    await user.tab()
    expect(within(mainNav()).getByRole('link', { name: t('nav.recruiterAccess') })).toHaveFocus()
    await user.tab()
    expect(within(header()).getByRole('combobox', { name: t('common.language') })).toHaveFocus()
    await user.tab()
    expect(within(header()).getByRole('combobox', { name: t('theme.label') })).toHaveFocus()
  })

  it('está en los dos idiomas', () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, 'en')
    renderAt('/')

    expect(
      within(header()).getByRole('navigation', {
        name: translate('en', 'nav.label'),
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: translate('en', 'nav.recruiterAccess') }),
    ).toBeInTheDocument()
  })
})

describe('pie de página (T-FE-16.02)', () => {
  it('muestra el producto, el año y el lema traducido', () => {
    renderAt('/ruta-sin-foto')

    const footer = screen.getByRole('contentinfo')
    expect(footer).toHaveTextContent(t('common.appName'))
    expect(footer).toHaveTextContent(String(new Date().getFullYear()))
    expect(footer).toHaveTextContent(t('footer.tagline'))
    // Casi imperceptible: sin fondo y con un borde muy tenue.
    expect(footer).toHaveClass('border-line/30')
    expect(footer.className).not.toMatch(/(^|\s)bg-/)
    expect(footer.className).not.toMatch(/backdrop-blur/)
  })

  it('cambia de idioma con la interfaz', () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, 'en')
    renderAt('/')

    expect(screen.getByRole('contentinfo')).toHaveTextContent(translate('en', 'footer.tagline'))
  })

  it('en el login es casi transparente sobre la foto: sin fondo, sin desenfoque y borde muy tenue', async () => {
    renderAt('/login')

    await screen.findByRole('heading', { level: 1, name: t('auth.loginTitle') })
    const footer = screen.getByRole('contentinfo')
    expect(footer).toHaveClass('photo-theme', 'border-glass-line/30')
    expect(footer.className).not.toMatch(/(^|\s)bg-/)
    expect(footer.className).not.toMatch(/backdrop-blur/)
  })
})

describe('saltar al contenido (T-FE-16.03, WCAG 2.4.1)', () => {
  it('el primer Tab muestra el enlace y Enter lleva el foco al contenido principal', async () => {
    renderAt('/')
    const user = userEvent.setup()
    const heading = await screen.findByRole('heading', { level: 1, name: t('publicJobs.title') })

    await user.tab()
    const skip = screen.getByRole('link', { name: t('nav.skipToContent') })
    expect(skip).toHaveFocus()
    expect(skip).toHaveClass('sr-only', 'focus:not-sr-only')
    expect(skip).toHaveAttribute('href', '#contenido')

    await user.keyboard('{Enter}')

    const main = screen.getByRole('main')
    expect(main).toHaveAttribute('id', 'contenido')
    await waitFor(() => expect(heading).toHaveFocus())
    expect(main).toContainElement(document.activeElement as HTMLElement)
    expect(window.location.pathname).toBe('/')
  })

  it('si la página aún no tiene título, el foco va al propio <main>', async () => {
    renderAt('/ruta-sin-titulo-todavia')
    const user = userEvent.setup()
    const main = screen.getByRole('main')
    main.querySelector('h1')?.remove()

    await user.tab()
    await user.keyboard('{Enter}')

    expect(main).toHaveFocus()
  })
})
