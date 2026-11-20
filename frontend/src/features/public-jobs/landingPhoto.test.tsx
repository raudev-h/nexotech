import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { triggerIntersection } from '../../test/intersectionObserver'
import { setViewportWidth } from '../../test/matchMedia'
import { server } from '../../test/msw/server'
import { MOCK_JOB_POSTING_DETAILS, MOCK_SKILLS } from '../../test/msw/state'
import { toWirePage } from '../../test/msw/wire'
import { formatNumber } from '../i18n/format'
import { LOCALE_STORAGE_KEY, translate, type TranslationKey } from '../i18n/i18n'
import type { PublicJobPostingSummary } from './publicApi'

const label = (key: TranslationKey) => translate('es', key)
const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function landing() {
  return document.querySelector<HTMLElement>('[data-route="home"]')!
}

function filtersPanel() {
  return screen.getByRole('complementary', { name: label('publicJobs.filtersTitle') })
}

function summary(id: string, title: string): PublicJobPostingSummary {
  const python = MOCK_SKILLS.find((skill) => skill.slug === 'python')!
  return {
    id,
    title,
    level: 'junior',
    modality: 'remote',
    location: null,
    status: 'published',
    requiredSkills: [{ id: python.id, slug: python.slug, name: python.name }],
    publishedAt: '2026-11-01T09:00:00.000Z',
  }
}

function pages(total: number, perPage: number) {
  const all = Array.from({ length: total }, (_, index) => summary(`id-${index + 1}`, `Vacante ${index + 1}`))
  const requested: number[] = []
  server.use(
    http.get(`${API_URL}/v1/job-openings`, ({ request }) => {
      const pageNumber = Number(new URL(request.url).searchParams.get('page') ?? '1')
      requested.push(pageNumber)
      const items = all.slice((pageNumber - 1) * perPage, pageNumber * perPage)
      return HttpResponse.json(toWirePage({ items, page: pageNumber, pageSize: perPage, total }))
    }),
  )
  return requested
}

function cardTitles() {
  return within(landing())
    .queryAllByRole('article')
    .map((card) => within(card).getByRole('heading', { level: 2 }).textContent)
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('landing con foto: fondo y maquetación (T-FE-17.01)', () => {
  it('la landing es una pantalla con la foto «vacantes» y tema de foto', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    expect(landing().closest('.photo-theme')).not.toBeNull()
    const photo = landing().closest('.photo-theme')!.querySelector('img')
    expect(photo?.getAttribute('src')).toMatch(/vacantes-1672.*\.webp$/)
  })

  it('en móvil la foto se ancla a la izquierda para que no salga la persona cortada', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const photo = landing().closest('.photo-theme')!.querySelector('img')
    expect(photo).toHaveClass('object-left', 'lg:object-center')
  })

  it('la barra de filtros es de cristal discreto y contiene título, filtros y recuento (T-FE-17b.05)', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const panel = filtersPanel()
    expect(panel.querySelector('[data-glass]')).not.toBeNull()
    expect(within(panel).getByRole('heading', { level: 1, name: label('publicJobs.title') })).toBeInTheDocument()
    expect(within(panel).getByRole('combobox', { name: label('publicJobs.level') })).toBeInTheDocument()
    expect(within(panel).getByRole('combobox', { name: label('publicJobs.skill') })).toBeInTheDocument()
    expect(within(panel).getByRole('status')).toBeInTheDocument()
    // Las vacantes van fuera de la barra.
    expect(within(panel).queryByRole('article')).toBeNull()
    // Desde 768 px es una barra fija bajo la cabecera.
    expect(panel).toHaveClass('md:fixed', 'md:inset-x-0')
  })

  it('la barra fija no bloquea clics fuera de su panel y la página arranca arriba', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const panel = filtersPanel()

    expect(panel).toHaveClass('md:pointer-events-none')
    expect(panel.querySelector('[data-glass]')).toHaveClass('pointer-events-auto')
    // Punto de encaje al principio: al cargar, el scroll-snap no salta a la
    // primera vacante (lo que escondería la cabecera en móvil).
    expect(landing()).toHaveClass('snap-start')
  })

  it('la barra de filtros se oculta al bajar y reaparece al subir, junto con la cabecera', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const panel = filtersPanel()
    const scrollTo = (y: number) =>
      act(() => {
        Object.defineProperty(window, 'scrollY', { value: y, configurable: true, writable: true })
        fireEvent.scroll(window)
      })

    expect(panel).toHaveAttribute('data-hidden', 'false')
    scrollTo(900)
    expect(panel).toHaveAttribute('data-hidden', 'true')
    scrollTo(800)
    expect(panel).toHaveAttribute('data-hidden', 'false')
    scrollTo(0)
  })

  it('tras elegir un filtro con el ratón, la barra se oculta igual al bajar', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const panel = filtersPanel()
    const level = within(panel).getByRole('combobox', { name: label('publicJobs.level') })
    const scrollTo = (y: number) =>
      act(() => {
        Object.defineProperty(window, 'scrollY', { value: y, configurable: true, writable: true })
        fireEvent.scroll(window)
      })

    // El foco se queda en el desplegable: no debe dejar la barra fija.
    fireEvent.pointerDown(level)
    act(() => level.focus())
    scrollTo(900)
    expect(document.activeElement).toBe(level)
    expect(panel).toHaveAttribute('data-hidden', 'true')

    // Con el teclado, al llegar el foco a la barra oculta, reaparece.
    fireEvent.keyDown(document, { key: 'Tab' })
    act(() => within(panel).getByRole('combobox', { name: label('publicJobs.skill') }).focus())
    expect(panel).toHaveAttribute('data-hidden', 'false')
    scrollTo(0)
  })

  it('en escritorio los filtros están desplegados; en móvil van plegados y se abren', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const details = filtersPanel().querySelector('details')!
    expect(details).toHaveAttribute('open')

    setViewportWidth(360)
    window.history.replaceState({}, '', '/')
    const view = render(<App />)
    const mobileDetails = view.container.querySelector<HTMLDetailsElement>('[data-route="home"] details')!
    expect(mobileDetails).not.toHaveAttribute('open')
    expect(within(mobileDetails).getByText(label('publicJobs.filtersTitle'), { selector: 'summary *, summary' })).toBeInTheDocument()
  })

  it('la cabecera y el pie van sobre la foto y no se ofrece el selector de tema', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const header = screen.getAllByRole('banner').find((element) => !element.closest('main'))!
    expect(header).toHaveClass('photo-theme')
    expect(screen.getByRole('contentinfo')).toHaveClass('photo-theme')
    expect(screen.queryByRole('combobox', { name: label('theme.label') })).toBeNull()
  })
})

describe('recuento siempre visible (T-FE-17.02)', () => {
  it('sin filtros muestra el total de vacantes publicadas', async () => {
    pages(12345, 20)
    renderAt('/')

    await screen.findByRole('heading', { level: 2, name: 'Vacante 1' })
    expect(within(filtersPanel()).getByRole('status')).toHaveTextContent(
      `${formatNumber('es', 12345)} ${label('publicJobs.countTotalMany')}`,
    )
  })

  it('en singular sin filtros', async () => {
    renderAt('/')

    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    expect(within(filtersPanel()).getByRole('status')).toHaveTextContent(
      `1 ${label('publicJobs.countTotalOne')}`,
    )
  })

  it('con filtros muestra el resultado del filtro', async () => {
    renderAt('/?level=junior')

    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    expect(within(filtersPanel()).getByRole('status')).toHaveTextContent(
      `1 ${label('publicJobs.countFilteredOne')}`,
    )
  })

  it('con filtros sin resultados muestra 0 y el estado vacío', async () => {
    renderAt('/?level=senior')

    expect(
      await screen.findByRole('heading', { name: label('publicJobs.emptyTitle') }),
    ).toBeInTheDocument()
    expect(within(filtersPanel()).getByRole('status')).toHaveTextContent(
      `0 ${label('publicJobs.countFilteredMany')}`,
    )
  })

  it('está en inglés con la interfaz en inglés', async () => {
    localStorage.setItem(LOCALE_STORAGE_KEY, 'en')
    renderAt('/?level=junior')

    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    expect(
      screen.getByRole('complementary', { name: translate('en', 'publicJobs.filtersTitle') }),
    ).toHaveTextContent(`1 ${translate('en', 'publicJobs.countFilteredOne')}`)
  })
})

describe('una vacante por pantalla (T-FE-17.03)', () => {
  it('cada vacante va sin caja, ocupa la altura visible y encaja al hacer scroll (T-FE-17b.04)', async () => {
    renderAt('/')
    const heading = await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const card = heading.closest('article')!
    expect(card).not.toHaveAttribute('data-glass')
    expect(card.closest('[data-glass]')).toBeNull()
    const item = card.closest('li')!
    expect(item).toHaveClass('snap-start', 'min-h-[calc(100svh-6rem)]')
  })

  it('la vacante tiene el estilo banner: píldora de nivel, fila de datos y botón píldora blanco', async () => {
    renderAt('/')
    const heading = await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    const card = heading.closest('article')!

    const pill = card.querySelector('[data-pill]')!
    expect(pill).toHaveTextContent(`${label('publicJobs.level')}: ${label('jobPosting.level.junior')}`)
    expect(within(card).getByRole('list', { name: label('jobPosting.detail.summary') })).toHaveTextContent(
      label('jobPosting.modality.onsite'),
    )
    expect(heading).toHaveClass('tracking-tight')
    const link = within(card).getByRole('link')
    expect(link).toHaveClass('rounded-full', 'bg-fg', 'text-canvas')
  })

  it('resalta en acento la habilidad obligatoria que aparece en el título', async () => {
    server.use(
      http.get(`${API_URL}/v1/job-openings`, () =>
        HttpResponse.json(
          toWirePage({ items: [summary('id-py', 'Backend en Python')], page: 1, pageSize: 20, total: 1 }),
        ),
      ),
    )
    renderAt('/')
    const heading = await screen.findByRole('heading', { level: 2, name: 'Backend en Python' })

    const accent = within(heading).getByText('Python')
    expect(accent).toHaveClass('text-accent')
  })

  it('la tarjeta solo muestra lo principal: título, nivel, modalidad, ubicación y obligatorias', async () => {
    renderAt('/')
    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })).closest(
      'article',
    )!

    expect(within(card).getByText(label('jobPosting.level.junior'))).toBeInTheDocument()
    expect(within(card).getByText(label('jobPosting.modality.onsite'))).toBeInTheDocument()
    expect(within(card).getByText(PUBLISHED.location!)).toBeInTheDocument()
    expect(within(card).getByRole('list', { name: label('publicJobs.requiredSkills') })).toHaveTextContent(
      'PostgreSQL',
    )
    expect(card).not.toHaveTextContent(PUBLISHED.description)
    expect(within(card).queryByText('Docker')).toBeNull()
  })

  it('«Ver descripción» abre el detalle y su nombre incluye la vacante', async () => {
    renderAt('/')
    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })).closest(
      'article',
    )!

    const link = within(card).getByRole('link', {
      name: `${label('publicJobs.viewDescription')} ${PUBLISHED.title}`,
    })
    expect(link).toHaveAttribute('href', `/jobs/${PUBLISHED.id}`)
    // El título no es otro enlace: un solo punto de parada por vacante.
    expect(within(card).getAllByRole('link')).toHaveLength(1)
  })

  it('con filtros, el enlace los lleva al detalle para poder volver con ellos', async () => {
    renderAt('/?level=junior')
    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })).closest(
      'article',
    )!

    expect(within(card).getByRole('link')).toHaveAttribute(
      'href',
      `/jobs/${PUBLISHED.id}?level=junior`,
    )
  })

  it('en escritorio la vacante va en una columna a la izquierda, sobre el velo y con los aros', async () => {
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const list = screen.getByRole('region', { name: label('publicJobs.listLabel') })
    expect(list).toHaveClass('max-w-[46rem]')
    expect(list).not.toHaveClass('mx-auto')
    const root = landing().closest('.photo-theme')!
    expect(root.querySelector('[data-scrim="left"]')).not.toBeNull()
    expect(root.querySelectorAll('[data-ring]')).toHaveLength(2)
  })

  it('las opciones de los desplegables se leen sobre la foto: fondo oscuro y texto blanco', () => {
    const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')
    const block = /\.photo-theme\s+option\s*\{([^}]*)\}/.exec(css)?.[1] ?? ''

    expect(block).toMatch(/background-color:\s*var\(--canvas\)/)
    expect(block).toMatch(/color:\s*var\(--fg\)/)
  })

  it('los nombres de categoría del desplegable de habilidades también se leen', () => {
    const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')
    const block = /\.photo-theme\s+optgroup\s*\{([^}]*)\}/.exec(css)?.[1] ?? ''

    expect(block).toMatch(/background-color:\s*var\(--canvas\)/)
    expect(block).toMatch(/color:\s*var\(--fg-soft\)/)
  })

  it('el CSS encaja una vacante por pantalla: obligatorio en escritorio y por proximidad en móvil', () => {
    const css = readFileSync(resolve(cwd(), 'src/index.css'), 'utf8')
    const block = /html:has\(\[data-route="home"\]\)\s*\{([\s\S]*?)\n\}/.exec(css)?.[1] ?? ''

    expect(block).toMatch(/scroll-snap-type:\s*y proximity/)
    expect(block).toMatch(/@media \(min-width: 48rem\)\s*\{\s*scroll-snap-type:\s*y mandatory/)
    expect(block).toMatch(/scroll-padding-top/)
  })
})

describe('carga al hacer scroll (T-FE-17.04)', () => {
  it('al acercarse a la última vacante pide la página siguiente sin mover el foco', async () => {
    const requested = pages(5, 2)
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: 'Vacante 2' })

    const sentinel = landing().querySelector('[data-load-more-sentinel]')!
    expect(sentinel).not.toBeNull()
    triggerIntersection(sentinel)

    await waitFor(() => expect(cardTitles()).toEqual(['Vacante 1', 'Vacante 2', 'Vacante 3', 'Vacante 4']))
    expect(requested).toEqual([1, 2])
    expect(document.activeElement).toBe(document.body)
  })

  it('no pide dos veces la misma página mientras carga y para al terminar', async () => {
    const requested: number[] = []
    const all = Array.from({ length: 3 }, (_, index) => summary(`id-${index + 1}`, `Vacante ${index + 1}`))
    server.use(
      http.get(`${API_URL}/v1/job-openings`, async ({ request }) => {
        const pageNumber = Number(new URL(request.url).searchParams.get('page') ?? '1')
        requested.push(pageNumber)
        if (pageNumber > 1) await delay(50)
        const items = all.slice((pageNumber - 1) * 2, pageNumber * 2)
        return HttpResponse.json(toWirePage({ items, page: pageNumber, pageSize: 2, total: 3 }))
      }),
    )
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: 'Vacante 2' })

    const sentinel = landing().querySelector('[data-load-more-sentinel]')!
    triggerIntersection(sentinel)
    triggerIntersection(sentinel)

    await screen.findByRole('heading', { level: 2, name: 'Vacante 3' })
    expect(requested).toEqual([1, 2])
    expect(landing().querySelector('[data-load-more-sentinel]')).toBeNull()
  })

  it('«Cargar más» sigue disponible como alternativa y lleva el foco a la primera nueva', async () => {
    pages(3, 2)
    renderAt('/')
    const user = userEvent.setup()
    await screen.findByRole('heading', { level: 2, name: 'Vacante 2' })

    await user.click(screen.getByRole('button', { name: label('publicJobs.loadMore') }))

    const third = await screen.findByRole('heading', { level: 2, name: 'Vacante 3' })
    await waitFor(() =>
      expect(third.closest('article')).toContainElement(document.activeElement as HTMLElement),
    )
  })
})

describe('estados de carga, vacío y error (T-FE-17.05)', () => {
  it('la carga se muestra en un panel de cristal', async () => {
    server.use(
      http.get(`${API_URL}/v1/job-openings`, async () => {
        await delay(100)
        return HttpResponse.json(toWirePage({ items: [], page: 1, pageSize: 20, total: 0 }))
      }),
    )
    renderAt('/')

    const loading = await within(landing()).findByText(label('common.loading'))
    expect(loading.closest('[data-glass]')).not.toBeNull()
  })

  it('el vacío se muestra sin panel, con el mismo formato que las vacantes', async () => {
    pages(0, 20)
    renderAt('/')

    const empty = await screen.findByRole('heading', { level: 2, name: label('publicJobs.emptyTitle') })
    expect(empty.closest('[data-glass]')).toBeNull()
    // Titular de banner a la izquierda, como el título de una vacante.
    expect(empty).toHaveClass('tracking-tight', 'font-semibold')
    expect(empty.closest('[data-empty]')).not.toHaveClass('text-center')
    expect(screen.getByText(label('publicJobs.emptyDescription'))).toHaveClass('text-fg-soft')
  })

  it('el error se muestra en un panel de cristal', async () => {
    server.use(http.get(`${API_URL}/v1/job-openings`, () => HttpResponse.error()))
    renderAt('/')

    const alert = await screen.findByRole('alert')
    expect(alert.closest('[data-glass]')).not.toBeNull()
  })
})
