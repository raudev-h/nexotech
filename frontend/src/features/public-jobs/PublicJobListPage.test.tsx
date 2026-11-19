import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import {
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_SKILLS,
  transitionMockJobPosting,
} from '../../test/msw/state'
import { formatNumber } from '../i18n/format'
import { translate, type TranslationKey } from '../i18n/i18n'
import type { PublicJobPostingPage, PublicJobPostingSummary } from './publicApi'

function label(key: TranslationKey): string {
  return translate('es', key)
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function posting(status: 'draft' | 'published' | 'closed') {
  const found = MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === status)
  if (!found) throw new Error(`Falta una vacante ${status}`)
  return found
}

function skill(slug: string) {
  const found = MOCK_SKILLS.find((item) => item.slug === slug)
  if (!found) throw new Error(`Falta la habilidad ${slug}`)
  return found
}

function summary(id: string, title: string): PublicJobPostingSummary {
  return {
    id,
    title,
    level: 'junior',
    modality: 'remote',
    status: 'published',
    requiredSkills: [{ id: skill('python').id, slug: 'python', name: 'Python' }],
    publishedAt: '2026-11-01T09:00:00.000Z',
  }
}

function page(items: PublicJobPostingSummary[], pageNumber: number, total: number) {
  const body: PublicJobPostingPage = { items, page: pageNumber, pageSize: 20, total }
  return HttpResponse.json(body)
}

function cardTitles() {
  return screen
    .queryAllByRole('article')
    .map((card) => within(card).getByRole('heading', { level: 2 }).textContent)
}

function landing() {
  return document.querySelector('[data-route="home"]') as HTMLElement
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('listado de la landing (T-FE-10.02, CA-05-01)', () => {
  it('muestra solo las vacantes publicadas', async () => {
    renderAt('/')

    expect(
      await screen.findByRole('heading', { level: 2, name: posting('published').title }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: label('publicJobs.title') })).toBeInTheDocument()
    expect(screen.queryByText(posting('draft').title)).not.toBeInTheDocument()
    expect(screen.queryByText(posting('closed').title)).not.toBeInTheDocument()
  })

  it('una vacante publicada desde el panel aparece en la landing (CA-04-02)', async () => {
    transitionMockJobPosting(posting('draft').id, 'published')
    renderAt('/')

    await waitFor(() =>
      expect(cardTitles()).toEqual([posting('draft').title, posting('published').title]),
    )
  })

  it('"Cargar más" acumula la página siguiente sin duplicar y desaparece al terminar', async () => {
    const user = userEvent.setup()
    const requestedPages: string[] = []
    server.use(
      http.get(`${API_URL}/public/job-postings`, ({ request }) => {
        const pageNumber = new URL(request.url).searchParams.get('page') ?? '1'
        requestedPages.push(pageNumber)
        return pageNumber === '1'
          ? page([summary('a', 'Alfa'), summary('b', 'Beta')], 1, 3)
          : page([summary('b', 'Beta'), summary('c', 'Gamma')], 2, 3)
      }),
    )
    renderAt('/')

    await screen.findByRole('heading', { level: 2, name: 'Alfa' })
    await user.click(screen.getByRole('button', { name: label('publicJobs.loadMore') }))

    await waitFor(() => expect(cardTitles()).toEqual(['Alfa', 'Beta', 'Gamma']))
    expect(requestedPages).toEqual(['1', '2'])
    expect(
      screen.queryByRole('button', { name: label('publicJobs.loadMore') }),
    ).not.toBeInTheDocument()
  })

  it('deshabilita "Cargar más" mientras carga', async () => {
    const user = userEvent.setup()
    server.use(
      http.get(`${API_URL}/public/job-postings`, async ({ request }) => {
        const pageNumber = new URL(request.url).searchParams.get('page')
        if (pageNumber === '1') return page([summary('a', 'Alfa')], 1, 2)
        await delay(60)
        return page([summary('b', 'Beta')], 2, 2)
      }),
    )
    renderAt('/')

    await user.click(
      await screen.findByRole('button', { name: label('publicJobs.loadMore') }),
    )

    expect(
      screen.getByRole('button', { name: label('publicJobs.loadingMore') }),
    ).toBeDisabled()
    await screen.findByRole('heading', { level: 2, name: 'Beta' })
  })

  it('si falla "Cargar más", conserva lo cargado y permite reintentar', async () => {
    const user = userEvent.setup()
    let secondPageCalls = 0
    server.use(
      http.get(`${API_URL}/public/job-postings`, ({ request }) => {
        const pageNumber = new URL(request.url).searchParams.get('page')
        if (pageNumber === '1') return page([summary('a', 'Alfa')], 1, 2)
        secondPageCalls += 1
        return secondPageCalls === 1
          ? HttpResponse.json({ code: 'service_unavailable' }, { status: 503 })
          : page([summary('b', 'Beta')], 2, 2)
      }),
    )
    renderAt('/')

    await user.click(
      await screen.findByRole('button', { name: label('publicJobs.loadMore') }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(label('errors.serviceUnavailable'))
    expect(cardTitles()).toEqual(['Alfa'])

    await user.click(screen.getByRole('button', { name: label('common.retry') }))

    await waitFor(() => expect(cardTitles()).toEqual(['Alfa', 'Beta']))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('anuncia el número de resultados con formato del idioma', async () => {
    server.use(
      http.get(`${API_URL}/public/job-postings`, () => page([summary('a', 'Alfa')], 1, 12345)),
    )
    renderAt('/')

    await screen.findByRole('heading', { level: 2, name: 'Alfa' })
    expect(within(landing()).getByRole('status')).toHaveTextContent(
      `${formatNumber('es', 12345)} ${label('publicJobs.resultMany')}`,
    )
    expect(formatNumber('es', 12345)).toBe('12.345')
  })
})

describe('tarjeta pública (T-FE-10.03, CA-05-04)', () => {
  it('muestra título, nivel, modalidad y solo las habilidades obligatorias', async () => {
    renderAt('/')
    const published = posting('published')

    const heading = await screen.findByRole('heading', { level: 2, name: published.title })
    const card = heading.closest('article')
    if (!card) throw new Error('No se encuentra la tarjeta')

    expect(within(card).getByText(label('jobPosting.level.junior'))).toBeInTheDocument()
    expect(within(card).getByText(label('jobPosting.modality.onsite'))).toBeInTheDocument()
    const skills = within(card).getByRole('list', { name: label('publicJobs.requiredSkills') })
    expect(within(skills).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'PostgreSQL',
    ])
    // Docker es deseable en esta vacante: no se muestra en la tarjeta.
    expect(within(card).queryByText('Docker')).not.toBeInTheDocument()
    expect(within(card).getByRole('link', { name: published.title })).toHaveAttribute(
      'href',
      `/jobs/${published.id}`,
    )
  })

  it('escapa el título y no interpreta HTML', async () => {
    server.use(
      http.get(`${API_URL}/public/job-postings`, () =>
        page([summary('x', '<img src=x onerror=alert(1)>')], 1, 1),
      ),
    )
    renderAt('/')

    expect(
      await screen.findByRole('heading', { level: 2, name: '<img src=x onerror=alert(1)>' }),
    ).toBeInTheDocument()
    expect(landing().querySelector('img')).toBeNull()
  })
})

describe('vacío frente a error (T-FE-10.04, CA-05-05, CA-05-06)', () => {
  it('sin vacantes publicadas muestra un estado vacío, no un error', async () => {
    server.use(http.get(`${API_URL}/public/job-postings`, () => page([], 1, 0)))
    renderAt('/')

    expect(
      await screen.findByRole('heading', { name: label('publicJobs.emptyTitle') }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: label('publicJobs.loadMore') }),
    ).not.toBeInTheDocument()
  })

  it('un 503 muestra error con reintento y nunca el estado vacío', async () => {
    const user = userEvent.setup()
    let calls = 0
    server.use(
      http.get(`${API_URL}/public/job-postings`, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json(
              { code: 'service_unavailable', message: 'secreto del servidor' },
              { status: 503 },
            )
          : page([summary('a', 'Alfa')], 1, 1)
      }),
    )
    renderAt('/')

    expect(await screen.findByRole('alert')).toHaveTextContent(label('errors.serviceUnavailable'))
    expect(
      screen.queryByRole('heading', { name: label('publicJobs.emptyTitle') }),
    ).not.toBeInTheDocument()
    expect(screen.queryByText('secreto del servidor')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: label('common.retry') }))

    expect(await screen.findByRole('heading', { level: 2, name: 'Alfa' })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('un fallo de red también es un error, no un vacío', async () => {
    server.use(http.get(`${API_URL}/public/job-postings`, () => HttpResponse.error()))
    renderAt('/')

    expect(await screen.findByRole('alert')).toHaveTextContent(label('errors.network'))
    expect(
      screen.queryByRole('heading', { name: label('publicJobs.emptyTitle') }),
    ).not.toBeInTheDocument()
  })
})

describe('filtros en la URL (T-FE-10.05, CA-05-07)', () => {
  function captureQueries() {
    const queries: Record<string, string>[] = []
    server.events.on('request:start', ({ request }) => {
      const url = new URL(request.url)
      if (url.pathname.endsWith('/public/job-postings')) {
        queries.push(Object.fromEntries(url.searchParams))
      }
    })
    return queries
  }

  afterEach(() => {
    server.events.removeAllListeners()
  })

  it('al cargar con filtros en la URL los aplica y los muestra seleccionados', async () => {
    const queries = captureQueries()
    renderAt(`/?level=junior&skill_id=${skill('postgresql').id}`)

    await screen.findByRole('heading', { level: 2, name: posting('published').title })

    expect(screen.getByRole('combobox', { name: label('publicJobs.level') })).toHaveValue('junior')
    await waitFor(() =>
      expect(screen.getByRole('combobox', { name: label('publicJobs.skill') })).toHaveValue(
        skill('postgresql').id,
      ),
    )
    expect(queries[0]).toMatchObject({ level: 'junior', skill_id: skill('postgresql').id })
  })

  it('cambiar un filtro actualiza la URL, vuelve a la primera página y sobrevive a la recarga', async () => {
    const user = userEvent.setup()
    const queries = captureQueries()
    const view = renderAt('/')
    await screen.findByRole('heading', { level: 2, name: posting('published').title })

    await user.selectOptions(
      screen.getByRole('combobox', { name: label('publicJobs.level') }),
      'senior',
    )

    expect(window.location.search).toBe('?level=senior')
    expect(
      await screen.findByRole('heading', { name: label('publicJobs.emptyTitle') }),
    ).toBeInTheDocument()
    expect(queries.at(-1)).toMatchObject({ page: '1', level: 'senior' })

    // Recarga: se monta de nuevo la app con la misma URL.
    view.unmount()
    render(<App />)

    expect(
      await screen.findByRole('heading', { name: label('publicJobs.emptyTitle') }),
    ).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: label('publicJobs.level') })).toHaveValue('senior')
  })

  it('el filtro por habilidad encuentra vacantes donde es solo deseable', async () => {
    const user = userEvent.setup()
    renderAt('/')
    await screen.findByRole('heading', { level: 2, name: posting('published').title })

    const skillSelect = screen.getByRole('combobox', { name: label('publicJobs.skill') })
    await waitFor(() =>
      expect(within(skillSelect).getByRole('option', { name: 'Docker' })).toBeInTheDocument(),
    )
    await user.selectOptions(skillSelect, skill('docker').id)

    expect(window.location.search).toBe(`?skill_id=${skill('docker').id}`)
    await waitFor(() => expect(cardTitles()).toEqual([posting('published').title]))
  })

  it('"Quitar filtros" limpia la URL y muestra todo de nuevo', async () => {
    const user = userEvent.setup()
    renderAt('/?level=senior')
    await screen.findByRole('heading', { name: label('publicJobs.emptyTitle') })

    await user.click(screen.getByRole('button', { name: label('publicJobs.clearFilters') }))

    expect(window.location.search).toBe('')
    expect(
      await screen.findByRole('heading', { level: 2, name: posting('published').title }),
    ).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: label('publicJobs.level') })).toHaveValue('')
  })
})
