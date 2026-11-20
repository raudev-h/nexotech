import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { setReducedMotion } from '../../test/matchMedia'
import { server } from '../../test/msw/server'
import { MOCK_SKILLS } from '../../test/msw/state'
import { toWirePage } from '../../test/msw/wire'
import { translate, type TranslationKey } from '../i18n/i18n'
import type { PublicJobPostingSummary } from './publicApi'

const label = (key: TranslationKey) => translate('es', key)
const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')

function summary(id: string, title: string, level: PublicJobPostingSummary['level']): PublicJobPostingSummary {
  const python = MOCK_SKILLS.find((skill) => skill.slug === 'python')!
  return {
    id,
    title,
    level,
    modality: 'remote',
    location: null,
    status: 'published',
    requiredSkills: [{ id: python.id, slug: python.slug, name: python.name }],
    publishedAt: '2026-11-01T09:00:00.000Z',
  }
}

const ALL = [summary('a', 'Vacante junior', 'junior'), summary('b', 'Vacante senior', 'senior')]

/** Responde según `level`; las peticiones filtradas tardan para observar la espera. */
function serveJobs(filteredDelay = 150) {
  server.use(
    http.get(`${API_URL}/v1/job-openings`, async ({ request }) => {
      const level = new URL(request.url).searchParams.get('seniority_level')
      if (level) await delay(filteredDelay)
      const items = level ? ALL.filter((item) => item.level === level) : ALL
      return HttpResponse.json(toWirePage({ items, page: 1, pageSize: 20, total: items.length }))
    }),
  )
}

function stubViewTransitions() {
  const start = vi.fn((update: () => void) => {
    update()
    return { finished: Promise.resolve() }
  })
  Object.defineProperty(document, 'startViewTransition', { value: start, configurable: true, writable: true })
  return start
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function list() {
  return screen.getByRole('region', { name: label('publicJobs.listLabel') })
}

beforeEach(() => setReducedMotion(false))

afterEach(() => {
  Reflect.deleteProperty(document, 'startViewTransition')
  setReducedMotion(false)
  window.history.replaceState({}, '', '/')
})

describe('cambio de filtro sin parpadeo', () => {
  it('mientras llegan los nuevos resultados se mantienen los anteriores, sin «Cargando…»', async () => {
    serveJobs()
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: 'Vacante senior' })
    const user = userEvent.setup()

    await user.selectOptions(screen.getByRole('combobox', { name: label('publicJobs.level') }), 'junior')

    // Siguen las vacantes y el recuento anteriores; la lista indica que se actualiza.
    expect(within(list()).getByRole('heading', { level: 2, name: 'Vacante senior' })).toBeInTheDocument()
    expect(within(list()).queryByText(label('common.loading'))).toBeNull()
    expect(list()).toHaveAttribute('aria-busy', 'true')
    expect(screen.getByRole('status')).toHaveTextContent(`2 ${label('publicJobs.countTotalMany')}`)

    // Al llegar, se sustituyen.
    await waitFor(() => expect(within(list()).queryByRole('heading', { name: 'Vacante senior' })).toBeNull())
    expect(within(list()).getByRole('heading', { level: 2, name: 'Vacante junior' })).toBeInTheDocument()
    expect(list()).toHaveAttribute('aria-busy', 'false')
    expect(screen.getByRole('status')).toHaveTextContent(`1 ${label('publicJobs.countFilteredOne')}`)
  })

  it('la primera carga sí muestra «Cargando…»', async () => {
    server.use(
      http.get(`${API_URL}/v1/job-openings`, async () => {
        await delay(100)
        return HttpResponse.json(toWirePage({ items: ALL, page: 1, pageSize: 20, total: 2 }))
      }),
    )
    renderAt('/')

    expect(await within(list()).findByText(label('common.loading'))).toBeInTheDocument()
  })

  it('los resultados nuevos entran con un fundido (transición de vista)', async () => {
    serveJobs(0)
    const start = stubViewTransitions()
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: 'Vacante senior' })
    expect(start).not.toHaveBeenCalled() // la primera carga no se anima

    await userEvent.setup().selectOptions(
      screen.getByRole('combobox', { name: label('publicJobs.level') }),
      'junior',
    )

    await waitFor(() => expect(start).toHaveBeenCalledTimes(1))
    expect(await screen.findByRole('heading', { level: 2, name: 'Vacante junior' })).toBeInTheDocument()
  })

  it('con movimiento reducido los resultados cambian sin animación', async () => {
    serveJobs(0)
    const start = stubViewTransitions()
    setReducedMotion(true)
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: 'Vacante senior' })

    await userEvent.setup().selectOptions(
      screen.getByRole('combobox', { name: label('publicJobs.level') }),
      'junior',
    )

    await waitFor(() => expect(screen.queryByRole('heading', { level: 2, name: 'Vacante senior' })).toBeNull())
    expect(start).not.toHaveBeenCalled()
  })

  it('«Quitar filtros» reserva su sitio en la barra para que no cambie de ancho de golpe', async () => {
    serveJobs(0)
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: 'Vacante senior' })
    const bar = screen.getByRole('complementary', { name: label('publicJobs.filtersTitle') })

    // Sin filtros: ocupa su sitio pero no se ve ni se puede alcanzar.
    expect(screen.queryByRole('button', { name: label('publicJobs.clearFilters') })).toBeNull()
    const reserved = within(bar).getByText(label('publicJobs.clearFilters'), { selector: 'button' })
    expect(reserved).toHaveStyle({ visibility: 'hidden' })
    expect(reserved).toHaveAttribute('tabindex', '-1')

    await userEvent.setup().selectOptions(
      screen.getByRole('combobox', { name: label('publicJobs.level') }),
      'junior',
    )
    expect(await screen.findByRole('button', { name: label('publicJobs.clearFilters') })).toBe(reserved)
  })

  it('el fundido del filtro es un simple cruce, sin el acercamiento del cambio de pantalla', () => {
    expect(css).toMatch(/html\[data-transition="filter"\]::view-transition-new\(root\)/)
    expect(css).toMatch(/html\[data-transition="filter"\]::view-transition-old\(root\)/)
  })
})
