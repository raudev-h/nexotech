import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { MOCK_JOB_POSTING_DETAILS } from '../../test/msw/state'

const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function siteHeader() {
  return screen.getAllByRole('banner').find((element) => !element.closest('main'))!
}

function scrollTo(y: number) {
  act(() => {
    Object.defineProperty(window, 'scrollY', { value: y, configurable: true, writable: true })
    fireEvent.scroll(window)
  })
}

afterEach(() => {
  scrollTo(0)
  window.history.replaceState({}, '', '/')
})

describe('cabecera que reaparece al subir (pantallas con foto)', () => {
  it('va fija arriba y, al principio de la página, transparente y visible', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const header = siteHeader()
    expect(header).toHaveClass('fixed', 'top-0')
    expect(header).toHaveAttribute('data-hidden', 'false')
    expect(header).toHaveAttribute('data-scrolled', 'false')
  })

  it('se oculta al bajar y reaparece en cuanto se sube, sin volver arriba del todo', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const header = siteHeader()

    scrollTo(900)
    expect(header).toHaveAttribute('data-hidden', 'true')

    scrollTo(1800)
    expect(header).toHaveAttribute('data-hidden', 'true')

    // Subir un poco basta: reaparece, con cristal para leerse sobre la vacante.
    scrollTo(1700)
    expect(header).toHaveAttribute('data-hidden', 'false')
    expect(header).toHaveAttribute('data-scrolled', 'true')

    scrollTo(0)
    expect(header).toHaveAttribute('data-hidden', 'false')
    expect(header).toHaveAttribute('data-scrolled', 'false')
  })

  it('si está oculta, vuelve a verse cuando el foco llega con el teclado', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const header = siteHeader()
    scrollTo(900)
    expect(header).toHaveAttribute('data-hidden', 'true')

    fireEvent.keyDown(document, { key: 'Tab' })
    act(() => within(header).getByRole('combobox').focus())
    expect(header).toHaveAttribute('data-hidden', 'false')
  })

  it('con el foco en el idioma tras usarlo con el ratón, se oculta igual al bajar', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const header = siteHeader()
    const language = within(header).getByRole('combobox')

    fireEvent.pointerDown(language)
    act(() => language.focus())
    // Teclas dentro del desplegable (flechas, Escape) no lo cuentan como llegada con teclado.
    fireEvent.keyDown(language, { key: 'Escape' })
    scrollTo(900)
    expect(document.activeElement).toBe(language)
    expect(header).toHaveAttribute('data-hidden', 'true')
  })

  it('en el login, también pantalla con foto, va fija del mismo modo', () => {
    renderAt('/login')
    expect(siteHeader()).toHaveClass('fixed')
  })
})
