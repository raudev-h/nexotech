import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { translate, type TranslationKey } from '../features/i18n/i18n'
import { MOCK_JOB_POSTING_DETAILS } from '../test/msw/state'
import { setReducedMotion } from '../test/matchMedia'
import App from './App'

const label = (key: TranslationKey) => translate('es', key)
const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!
const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')

// jsdom no implementa la View Transitions API: se simula ejecutando la
// actualización al momento, como haría el navegador antes de animar.
function stubViewTransitions() {
  const start = vi.fn((update: () => void) => {
    update()
    return { finished: Promise.resolve() }
  })
  Object.defineProperty(document, 'startViewTransition', {
    value: start,
    configurable: true,
    writable: true,
  })
  return start
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

beforeEach(() => {
  setReducedMotion(false)
})

afterEach(() => {
  Reflect.deleteProperty(document, 'startViewTransition')
  setReducedMotion(false)
  window.history.replaceState({}, '', '/')
})

describe('transición suave entre la landing y el detalle', () => {
  it('«Ver descripción» abre el detalle con una transición de vista', async () => {
    const start = stubViewTransitions()
    renderAt('/')
    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })).closest('article')!

    await userEvent.setup().click(within(card).getByRole('link'))

    expect(start).toHaveBeenCalledTimes(1)
    expect(await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })).toBeInTheDocument()
    expect(window.location.pathname).toBe(`/jobs/${PUBLISHED.id}`)
  })

  it('«Volver a las vacantes» vuelve con la misma transición', async () => {
    const start = stubViewTransitions()
    renderAt(`/jobs/${PUBLISHED.id}`)
    await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })

    await userEvent.setup().click(screen.getByRole('link', { name: label('publicJobs.backToList') }))

    expect(start).toHaveBeenCalledTimes(1)
    expect(await screen.findByRole('heading', { level: 1, name: label('publicJobs.title') })).toBeInTheDocument()
  })

  it('el botón «atrás» del navegador entre la landing y el detalle también se anima', async () => {
    const start = stubViewTransitions()
    renderAt('/')
    window.history.pushState({}, '', `/jobs/${PUBLISHED.id}`)
    act(() => window.dispatchEvent(new PopStateEvent('popstate')))

    expect(await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })).toBeInTheDocument()
    expect(start).toHaveBeenCalledTimes(1)
  })

  it('con movimiento reducido no hay transición, pero la navegación funciona', async () => {
    const start = stubViewTransitions()
    setReducedMotion(true)
    renderAt('/')
    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })).closest('article')!

    await userEvent.setup().click(within(card).getByRole('link'))

    expect(start).not.toHaveBeenCalled()
    expect(await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })).toBeInTheDocument()
  })

  it('sin soporte del navegador la navegación funciona igual', async () => {
    renderAt('/')
    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })).closest('article')!

    await userEvent.setup().click(within(card).getByRole('link'))

    expect(await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })).toBeInTheDocument()
  })

  it('el resto de la app (panel, login) no se anima', async () => {
    const start = stubViewTransitions()
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    await userEvent.setup().click(screen.getByRole('link', { name: label('nav.recruiterAccess') }))

    expect(await screen.findByRole('heading', { level: 1, name: label('auth.loginTitle') })).toBeInTheDocument()
    expect(start).not.toHaveBeenCalled()
  })

  it('el CSS funde la página suavemente solo sin preferencia de movimiento reducido y deja quieta la cabecera', () => {
    const motion = /@media \(prefers-reduced-motion: no-preference\)\s*\{([\s\S]*?)\n\}/g
    const blocks = [...css.matchAll(motion)].map((match) => match[1]).join('\n')
    expect(blocks).toMatch(/::view-transition-old\(root\)/)
    expect(blocks).toMatch(/::view-transition-new\(root\)/)
    expect(css).toMatch(/view-transition-name:\s*site-header/)
  })
})
