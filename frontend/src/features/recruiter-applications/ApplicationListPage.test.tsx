import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  addMockApplication,
  addMockJobPostingDetail,
  getMockApplicationsOf,
  MOCK_APPLICATIONS,
  MOCK_CLOSED_JOB_OPENING_ID,
  MOCK_JOB_POSTING_DETAILS,
  MOCK_CREDENTIALS,
  MOCK_DRAFT_JOB_OPENING_ID,
  MOCK_PUBLISHED_FEEDBACK_APPLICATION,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
  type MockApplication,
} from '../../test/msw/state'
import { FIT_A, FIT_B, FIT_C, FIT_D, FIT_E } from '../../test/msw/fitFixtures'
import { formatDate } from '../i18n/format'
import { translate, translateWithValues, type TranslationKey } from '../i18n/i18n'
import { STAGE_LABEL_KEYS } from './stageLabels'

const label = (key: TranslationKey) => translate('es', key)
const LIST_URL = `${API_URL}/v1/recruiter/job-openings/:id/applications`

function signIn() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
}

function renderAt(url: string) {
  signIn()
  window.history.replaceState({}, '', url)
  return render(<App />)
}

/** Como `renderAt`, pero devuelve la longitud del historial antes de pintar. */
function renderCountingHistory(url: string) {
  signIn()
  window.history.replaceState({}, '', url)
  const historyLength = window.history.length
  render(<App />)
  return historyLength
}

const pageOf = (page: number, totalPages: number) =>
  translateWithValues('es', 'recruiterApplications.pagination.pageOf', { page, totalPages })

const listPath = (id: string) => `/panel/jobs/${id}/applications`

/** Filas de datos de la tabla (sin la de cabecera). */
function rows() {
  const table = screen.getByRole('table', { name: label('recruiterApplications.title') })
  return within(table).getAllByRole('row').slice(1)
}

/** Guarda los parámetros de cada petición del listado sin cambiar la respuesta. */
function watchListRequests() {
  const requests: Record<string, string>[] = []
  server.use(
    http.get(LIST_URL, ({ request }) => {
      requests.push(Object.fromEntries(new URL(request.url).searchParams))
    }),
  )
  return requests
}

/** 25 postulaciones sintéticas de la vacante publicada, paginadas como la API. */
function serveMany(total = 25) {
  const items = Array.from({ length: total }, (_, index) => ({
    id: `21000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
    candidate_name: `Candidata ${index + 1}`,
    created_at: new Date(Date.UTC(2026, 10, 30 - index)).toISOString(),
    stage: index % 5 === 0 ? 'interview' : 'received',
    github_username: null,
    analysis_status: 'pending',
  }))
  server.use(
    http.get(LIST_URL, ({ request }) => {
      const params = new URL(request.url).searchParams
      const page = Number(params.get('page'))
      const pageSize = Number(params.get('page_size'))
      const stage = params.get('stage')
      const matching = stage ? items.filter((item) => item.stage === stage) : items
      return HttpResponse.json({
        items: matching.slice((page - 1) * pageSize, page * pageSize),
        page,
        page_size: pageSize,
        total: matching.length,
      })
    }),
  )
  return items
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('listado de postulaciones (T-FE-24.02, CA-B-09-01)', () => {
  it('muestra el título de la vacante y una fila por postulación en el orden de la API', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    // Sin `sort` en la URL el panel pide `best_fit` (spec 004 §10.1, D-FE-49).
    const expected = getMockApplicationsOf(MOCK_PUBLISHED_JOB_OPENING_ID, { sort: 'best_fit' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Data analyst' })).toBeInTheDocument()
    await waitFor(() => expect(rows()).toHaveLength(expected.length))

    rows().forEach((row, index) => {
      const application = expected[index]!
      const name = within(row).getByRole('rowheader')
      expect(name).toHaveTextContent(application.candidateName)
      expect(within(name).getByRole('link')).toHaveAttribute('href', `/panel/applications/${application.id}`)
      expect(row).toHaveTextContent(formatDate('es', application.createdAt))
      expect(row).toHaveTextContent(label(STAGE_LABEL_KEYS[application.stage]))
      if (application.githubUsername) expect(row).toHaveTextContent(application.githubUsername)
      expect(row.textContent?.toLowerCase()).not.toContain('gitlab')
    })
  })

  it('no muestra el email de ningún candidato', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows().length).toBeGreaterThan(0))
    expect(screen.getByRole('table')).not.toHaveTextContent('@')
  })

  it('la tabla está en una región con nombre que se puede desplazar con el teclado', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows().length).toBeGreaterThan(0))
    const region = screen.getByRole('region', { name: label('recruiterApplications.title') })
    expect(region).toHaveAttribute('tabindex', '0')
    expect(region).toContainElement(screen.getByRole('table'))
  })

  it('una vacante sin postulaciones muestra el estado vacío', async () => {
    renderAt(listPath(MOCK_DRAFT_JOB_OPENING_ID))

    expect(await screen.findByText(label('fit.emptyState'))).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('404 job_opening_not_found muestra no encontrada', async () => {
    renderAt(listPath('99999999-0000-4000-8000-000000000000'))

    expect(
      await screen.findByRole('heading', { level: 1, name: label('publicJobs.notFoundTitle') }),
    ).toBeInTheDocument()
    expect(screen.getByText(label('errors.jobPostingNotFound'))).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: label('common.retry') })).not.toBeInTheDocument()
  })

  it('un error del servicio muestra un error con reintento', async () => {
    server.use(
      http.get(LIST_URL, () => HttpResponse.json({ code: 'service_unavailable', message: 'x' }, { status: 503 })),
    )
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(label('fit.errorState'))
    expect(alert).toHaveTextContent(label('errors.serviceUnavailable'))
    expect(screen.getByRole('button', { name: label('fit.retry') })).toBeInTheDocument()
  })
})

describe('paginación por páginas con page en la URL (T-FE-86, CA-F3-03-04, CA-F3-03-05)', () => {
  const pagination = () =>
    screen.getByRole('navigation', { name: label('recruiterApplications.pagination.label') })

  it('con 25 y page_size 20 muestra «Página 1 de 2»; siguiente pone ?page=2 y pide la página 2', async () => {
    const items = serveMany(25)
    const requests = watchListRequests()
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(20))
    expect(pagination()).toHaveTextContent(pageOf(1, 2))
    expect(
      within(pagination()).getByRole('button', { name: label('recruiterApplications.pagination.previous') }),
    ).toBeDisabled()

    await user.click(
      within(pagination()).getByRole('button', { name: label('recruiterApplications.pagination.next') }),
    )

    expect(window.location.search).toBe('?page=2')
    await waitFor(() => expect(rows()).toHaveLength(5))
    expect(requests.at(-1)).toMatchObject({ page: '2', page_size: '20' })
    const names = rows().map((row) => within(row).getByRole('rowheader').textContent)
    expect(names).toEqual(items.slice(20).map((item) => item.candidate_name))
    expect(pagination()).toHaveTextContent(pageOf(2, 2))
    expect(
      within(pagination()).getByRole('button', { name: label('recruiterApplications.pagination.next') }),
    ).toBeDisabled()
  })

  it('anterior vuelve a la página 1 y quita page de la URL', async () => {
    serveMany(25)
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?page=2`)
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(5))
    await user.click(screen.getByRole('button', { name: label('recruiterApplications.pagination.previous') }))

    expect(window.location.search).toBe('')
    await waitFor(() => expect(rows()).toHaveLength(20))
    expect(requests.at(-1)).toMatchObject({ page: '1' })
  })

  it('page=2 en la URL carga directamente la página 2', async () => {
    serveMany(25)
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?page=2`)

    await waitFor(() => expect(rows()).toHaveLength(5))
    expect(requests).toHaveLength(1)
    expect(requests[0]).toMatchObject({ page: '2' })
  })

  it('ya no existe «Cargar más» y con una sola página no hay paginación', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows()).toHaveLength(4))
    expect(screen.queryByRole('button', { name: /cargar más/i })).not.toBeInTheDocument()
    expect(
      screen.queryByRole('navigation', { name: label('recruiterApplications.pagination.label') }),
    ).not.toBeInTheDocument()
  })
})

describe('filtro por etapa (T-FE-24.04, CA-B-09-02)', () => {
  it('elegir interview pone ?stage=interview, filtra la petición y vuelve a la página 1', async () => {
    serveMany(25)
    const requests = watchListRequests()
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(20))
    await user.click(screen.getByRole('button', { name: label('recruiterApplications.pagination.next') }))
    await waitFor(() => expect(rows()).toHaveLength(5))

    await user.click(screen.getByRole('radio', { name: label('recruiterApplications.stages.interview') }))

    expect(window.location.search).toBe('?stage=interview')
    await waitFor(() => expect(rows()).toHaveLength(5))
    expect(requests.at(-1)).toMatchObject({ stage: 'interview', page: '1' })
    for (const row of rows()) {
      expect(row).toHaveTextContent(label('recruiterApplications.stages.interview'))
    }
  })

  it('al recargar con ?stage=interview el filtro se mantiene', async () => {
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?stage=interview`)

    await waitFor(() => expect(rows()).toHaveLength(1))
    expect(screen.getByRole('radio', { name: label('recruiterApplications.stages.interview') })).toBeChecked()
    expect(requests[0]).toMatchObject({ stage: 'interview', page: '1' })
  })

  it('«Todas» quita el parámetro', async () => {
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?stage=interview`)
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(1))
    await user.click(screen.getByRole('radio', { name: label('recruiterApplications.filter.all') }))

    expect(window.location.search).toBe('')
    await waitFor(() => expect(rows()).toHaveLength(4))
    expect(requests.at(-1)).not.toHaveProperty('stage')
  })

  it('un filtro sin resultados lo dice', async () => {
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?stage=offer`)

    expect(await screen.findByText(label('fit.emptyFilteredState'))).toBeInTheDocument()
  })
})

describe('vacante cerrada (T-FE-24.05, CA-B-09-06)', () => {
  it('el listado de una vacante closed se carga', async () => {
    renderAt(listPath(MOCK_CLOSED_JOB_OPENING_ID))

    expect(await screen.findByRole('heading', { level: 1, name: 'Platform lead' })).toBeInTheDocument()
    await waitFor(() => expect(rows()).toHaveLength(1))
    expect(rows()[0]).toHaveTextContent('Elena Martín')
  })
})

describe('estado del análisis en el listado (T-FE-50, CA-F1-04-02)', () => {
  it('cada fila muestra el estado de análisis traducido', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    // Orden por encaje (best_fit): LAURA 43,75, SOFIA 25, MARCO 0 (más reciente), IVAN 0
    await waitFor(() => expect(rows()).toHaveLength(4))

    expect(rows()[0]).toHaveTextContent(label('analysis.status.completed')) // LAURA
    expect(rows()[1]).toHaveTextContent(label('analysis.status.completed')) // SOFIA
    expect(rows()[2]).toHaveTextContent(label('analysis.status.running')) // MARCO
    expect(rows()[3]).toHaveTextContent(label('analysis.status.not_applicable')) // IVAN
  })

  it('la columna tiene cabecera traducida y el estado va en su celda', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows()).toHaveLength(4))

    expect(
      screen.getByRole('columnheader', { name: label('recruiterApplications.columns.analysis') }),
    ).toBeInTheDocument()
    const cell = rows()[2].querySelector(`[data-label="${label('recruiterApplications.columns.analysis')}"]`) // MARCO
    expect(cell).toHaveTextContent(label('analysis.status.running'))
  })

  it('no pide el detalle ni el perfil completo de ninguna postulación', async () => {
    const detailRequests: string[] = []
    server.use(
      http.get(`${API_URL}/v1/recruiter/applications/:id`, ({ request }) => {
        detailRequests.push(request.url)
      }),
    )
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows()).toHaveLength(4))

    expect(detailRequests).toEqual([])
    expect(screen.queryByText(label('verifiedProfile.detectedSkillsTitle'))).not.toBeInTheDocument()
    expect(screen.queryByText('Python')).not.toBeInTheDocument()
  })
})

// ---------------------------------------------------------------------------
// Spec 004 · F3: encaje en el listado (Fase 4 de frontend/tasks.md)
// ---------------------------------------------------------------------------

const F3_JOB = '10000000-0000-4000-8000-0000000000f3'

/** Candidatos A a E de la spec §7.1 y uno sin calcular, en una vacante propia. */
const F3_CANDIDATES: [string, MockApplication['fit'], MockApplication['analysisStatus']][] = [
  ['A', FIT_A, 'completed'],
  ['B', FIT_B, 'pending'],
  ['C', FIT_C, 'failed'],
  ['D', FIT_D, 'completed'],
  ['E', FIT_E, 'not_applicable'],
  ['F', null, 'running'],
]

function seedF3Job() {
  const published = MOCK_JOB_POSTING_DETAILS.find((detail) => detail.status === 'published')
  if (!published) throw new Error('Falta una vacante publicada en el mock')
  addMockJobPostingDetail({ ...structuredClone(published), id: F3_JOB, title: 'Backend Python semi-senior' })
  F3_CANDIDATES.forEach(([name, fit, analysisStatus], index) => {
    const base = structuredClone(MOCK_APPLICATIONS[0] as MockApplication)
    const createdAt = new Date(Date.UTC(2026, 10, 10 + index)).toISOString()
    addMockApplication({
      ...base,
      id: `31000000-0000-4000-8000-00000000000${index + 1}`,
      jobOpeningId: F3_JOB,
      candidateName: `Candidata ${name}`,
      candidateEmail: `f3-${name}@example.com`,
      trackingToken: `mock-tracking-f3-list-${name}`,
      stage: 'received',
      createdAt,
      updatedAt: createdAt,
      analysisStatus,
      fit,
    })
  })
}

function rowOf(name: string) {
  const row = rows().find((item) => within(item).getByRole('rowheader').textContent === `Candidata ${name}`)
  if (!row) throw new Error(`Sin fila para ${name}`)
  return row
}

function fitCell(name: string) {
  const cell = rowOf(name).querySelector(`[data-label="${label('fit.scoreColumn')}"]`)
  if (!(cell instanceof HTMLElement)) throw new Error(`Sin celda de encaje para ${name}`)
  return cell
}

describe('columna de encaje en el listado (T-FE-85, RF-F3-01, spec 004 §10.1)', () => {
  it('muestra la puntuación de A a E en el orden que devuelve la API (best_fit)', async () => {
    seedF3Job()
    renderAt(listPath(F3_JOB))

    await waitFor(() => expect(rows()).toHaveLength(6))
    expect(screen.getByRole('columnheader', { name: label('fit.scoreColumn') })).toBeInTheDocument()
    expect(rows().map((row) => within(row).getByRole('rowheader').textContent)).toEqual([
      'Candidata A',
      'Candidata C',
      'Candidata B',
      'Candidata E',
      'Candidata D',
      'Candidata F',
    ])
    expect(fitCell('A')).toHaveTextContent(/^67/)
    expect(fitCell('C')).toHaveTextContent(/^57/)
    expect(fitCell('B')).toHaveTextContent(/^25/)
    expect(fitCell('E')).toHaveTextContent(/^3(?!\d)/)
    expect(fitCell('D')).toHaveTextContent(/^0/)
  })

  it('«Cubre los obligatorios» solo aparece en A', async () => {
    seedF3Job()
    renderAt(listPath(F3_JOB))

    await waitFor(() => expect(rows()).toHaveLength(6))
    for (const [name] of F3_CANDIDATES) {
      if (name === 'A') expect(fitCell(name)).toHaveTextContent(label('fit.coversRequired'))
      else expect(fitCell(name)).not.toHaveTextContent(label('fit.coversRequired'))
    }
  })

  it('la postulación sin calcular muestra «—» oculto y fit.notComputed como texto accesible', async () => {
    seedF3Job()
    renderAt(listPath(F3_JOB))

    await waitFor(() => expect(rows()).toHaveLength(6))
    const cell = fitCell('F')
    expect(within(cell).getByText('—')).toHaveAttribute('aria-hidden', 'true')
    expect(within(cell).getByText(label('fit.notComputed'))).toHaveClass('sr-only')
    expect(cell).not.toHaveTextContent(/\d/)
  })

  it('CA-F3-02-06 (listado): marca provisional con pending y running, de fallo con failed y ninguna en el resto', async () => {
    seedF3Job()
    renderAt(listPath(F3_JOB))

    await waitFor(() => expect(rows()).toHaveLength(6))
    const provisional = label('fit.provisionalScoreNotice')
    const failed = label('fit.analysisFailedScoreNotice')
    expect(fitCell('B')).toHaveTextContent(provisional)
    expect(fitCell('F')).toHaveTextContent(provisional)
    expect(fitCell('C')).toHaveTextContent(failed)
    for (const name of ['A', 'D', 'E']) {
      expect(fitCell(name)).not.toHaveTextContent(provisional)
      expect(fitCell(name)).not.toHaveTextContent(failed)
    }
  })
})

type User = ReturnType<typeof userEvent.setup>

describe('selector de orden y casilla de cobertura (T-FE-87)', () => {
  const sortSelect = () => screen.getByRole('combobox', { name: label('recruiterApplications.sort.label') })
  const coveringCheckbox = () => screen.getByRole('checkbox', { name: label('fit.onlyCovering') })

  it('CA-F3-03-04: sin sort en la URL la primera petición lleva best_fit', async () => {
    const requests = watchListRequests()
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows()).toHaveLength(4))
    expect(requests[0]).toMatchObject({ sort: 'best_fit', page: '1' })
    expect(requests[0]).not.toHaveProperty('only_covering_required_skills')
    expect(sortSelect()).toHaveValue('best_fit')
    expect(coveringCheckbox()).not.toBeChecked()
  })

  it('el selector tiene etiqueta accesible y sus opciones son fit.sortBestFit y fit.sortNewest', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    await waitFor(() => expect(rows()).toHaveLength(4))
    const options = within(sortSelect()).getAllByRole('option')
    expect(options.map((option) => option.textContent)).toEqual([
      label('fit.sortBestFit'),
      label('fit.sortNewest'),
    ])
  })

  it('CA-F3-03-05: un sort válido en la URL se respeta por encima del valor por defecto', async () => {
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?sort=newest&only_covering_required_skills=true`)

    await waitFor(() => expect(requests).toHaveLength(1))
    expect(requests[0]).toMatchObject({ sort: 'newest', only_covering_required_skills: 'true' })
    await waitFor(() => expect(sortSelect()).toHaveValue('newest'))
    expect(coveringCheckbox()).toBeChecked()
  })

  it('elegir «Más recientes» pone ?sort=newest y lo pide a la API', async () => {
    const requests = watchListRequests()
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(4))
    await user.selectOptions(sortSelect(), 'newest')

    expect(window.location.search).toBe('?sort=newest')
    await waitFor(() => expect(requests.at(-1)).toMatchObject({ sort: 'newest', page: '1' }))
    const expected = getMockApplicationsOf(MOCK_PUBLISHED_JOB_OPENING_ID, { sort: 'newest' })
    await waitFor(() =>
      expect(rows().map((row) => within(row).getByRole('rowheader').textContent)).toEqual(
        expected.map((item) => item.candidateName),
      ),
    )
  })

  it('la casilla se combina con la etapa y solo envía only_covering_required_skills=true', async () => {
    seedF3Job()
    const requests = watchListRequests()
    renderAt(`${listPath(F3_JOB)}?stage=received`)
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(6))
    await user.click(coveringCheckbox())

    expect(window.location.search).toBe('?only_covering_required_skills=true&stage=received')
    await waitFor(() => expect(rows()).toHaveLength(1))
    expect(rows()[0]).toHaveTextContent('Candidata A')
    expect(requests.at(-1)).toMatchObject({
      sort: 'best_fit',
      stage: 'received',
      only_covering_required_skills: 'true',
      page: '1',
    })

    await user.click(coveringCheckbox())

    expect(window.location.search).toBe('?stage=received')
    await waitFor(() => expect(rows()).toHaveLength(6))
    expect(requests.at(-1)).not.toHaveProperty('only_covering_required_skills')
  })

  it.each([
    ['el orden', (user: User) => user.selectOptions(sortSelect(), 'newest'), '?sort=newest'],
    ['la casilla', (user: User) => user.click(coveringCheckbox()), '?only_covering_required_skills=true'],
    [
      'la etapa',
      (user: User) =>
        user.click(screen.getByRole('radio', { name: label('recruiterApplications.stages.interview') })),
      '?stage=interview',
    ],
  ])('CA-F3-03-05: cambiar %s desde la página 3 vuelve a page=1', async (_name, change, expectedSearch) => {
    serveMany(65)
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?page=3`)
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(20))
    expect(requests[0]).toMatchObject({ page: '3' })
    await change(user)

    expect(window.location.search).toBe(expectedSearch)
    await waitFor(() => expect(requests.at(-1)).toMatchObject({ page: '1' }))
  })
})

describe('URL no válida reescrita sin llamar a la API (T-FE-88, CA-F3-03-05, D-FE-46)', () => {
  it.each([
    ['?sort=foo', '', 'sort', 'foo'],
    ['?only_covering_required_skills=1', '', 'only_covering_required_skills', '1'],
    ['?stage=bar', '', 'stage', 'bar'],
    ['?page=x', '', 'page', 'x'],
    ['?page=0', '', 'page', '0'],
    ['?sort=newest&stage=bar&page=2', '?sort=newest&page=2', 'stage', 'bar'],
  ])('%s se reescribe como «%s» con replace y sin pedir ese valor', async (search, rewritten, param, value) => {
    const requests = watchListRequests()
    const historyBefore = renderCountingHistory(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}${search}`)

    await waitFor(() => expect(window.location.search).toBe(rewritten))
    await waitFor(() => expect(requests.length).toBeGreaterThan(0))
    expect(window.history.length).toBe(historyBefore)
    expect(requests.some((request) => request[param] === value)).toBe(false)
    const expected = Object.fromEntries(new URLSearchParams(rewritten))
    for (const request of requests) {
      expect(request).toMatchObject({ sort: expected.sort ?? 'best_fit', page: expected.page ?? '1' })
    }
  })
})

describe('estados de carga, vacío y error del listado (T-FE-89, CA-F3-03-06)', () => {
  it('muestra el estado de carga mientras la API no responde, con la cabecera y los controles visibles', async () => {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    server.use(
      http.get(LIST_URL, async () => {
        await gate
      }),
    )
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))

    expect(await screen.findByRole('heading', { level: 1, name: 'Data analyst' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(label('common.loading'))
    expect(screen.getByRole('checkbox', { name: label('fit.onlyCovering') })).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()

    release()
    await waitFor(() => expect(rows()).toHaveLength(4))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('sin filtros y sin postulaciones muestra fit.emptyState', async () => {
    renderAt(listPath(MOCK_DRAFT_JOB_OPENING_ID))

    expect(await screen.findByText(label('fit.emptyState'))).toBeInTheDocument()
    expect(screen.queryByText(label('fit.emptyFilteredState'))).not.toBeInTheDocument()
  })

  it('con la casilla marcada y sin resultados muestra fit.emptyFilteredState', async () => {
    renderAt(`${listPath(MOCK_DRAFT_JOB_OPENING_ID)}?only_covering_required_skills=true`)

    expect(await screen.findByText(label('fit.emptyFilteredState'))).toBeInTheDocument()
    expect(screen.queryByText(label('fit.emptyState'))).not.toBeInTheDocument()
  })

  it('con una etapa y sin resultados muestra fit.emptyFilteredState', async () => {
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?stage=offer`)

    expect(await screen.findByText(label('fit.emptyFilteredState'))).toBeInTheDocument()
  })

  it('un 500 muestra fit.errorState con fit.retry, que vuelve a pedir con los mismos parámetros', async () => {
    server.use(
      http.get(
        LIST_URL,
        () => HttpResponse.json({ code: 'internal_error', message: 'x' }, { status: 500 }),
        { once: true },
      ),
    )
    // Se registra después para que vea también la petición que responde el 500.
    const requests = watchListRequests()
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?sort=newest&stage=received`)
    const user = userEvent.setup()

    expect(await screen.findByRole('alert')).toHaveTextContent(label('fit.errorState'))
    expect(screen.queryByText(label('fit.emptyFilteredState'))).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: label('fit.retry') }))

    await waitFor(() => expect(requests).toHaveLength(2))
    expect(requests[1]).toEqual(requests[0])
    expect(requests[1]).toMatchObject({ sort: 'newest', stage: 'received', page: '1' })
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
  })
})

describe('el listado guarda su búsqueda al abrir un detalle (T-FE-90, CA-F3-03-04, D-FE-47)', () => {
  it('pulsar una postulación navega a su detalle con history.state.listSearch', async () => {
    renderAt(`${listPath(MOCK_PUBLISHED_JOB_OPENING_ID)}?sort=newest&stage=received`)
    const user = userEvent.setup()

    await waitFor(() => expect(rows().length).toBeGreaterThan(0))
    const link = within(rows()[0]!).getByRole('link')
    const href = link.getAttribute('href')
    expect(href).toMatch(/^\/panel\/applications\/[^?]+$/)

    await user.click(link)

    expect(window.location.pathname).toBe(href)
    expect(window.location.search).toBe('')
    expect(window.history.state).toEqual({ listSearch: '?sort=newest&stage=received' })
  })

  it('sin parámetros guarda una búsqueda vacía y el href no cambia', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(4))
    const expected = getMockApplicationsOf(MOCK_PUBLISHED_JOB_OPENING_ID, { sort: 'best_fit' })[0]!
    const link = within(rows()[0]!).getByRole('link')
    expect(link).toHaveAttribute('href', `/panel/applications/${expected.id}`)

    await user.click(link)

    expect(window.history.state).toEqual({ listSearch: '' })
  })
})

describe('marca de pendiente en el listado (T-FE-126, D-FE-64)', () => {
  const IVAN = MOCK_APPLICATIONS[3] // rejected hace más de N días, sin publicar
  const stageCell = (row: HTMLElement) =>
    within(row).getByText(label('recruiterApplications.stages.rejected')).closest('td')!

  function rowOf(name: string) {
    const row = rows().find((item) => item.textContent?.includes(name))
    if (!row) throw new Error(`Falta la fila de ${name}`)
    return row
  }

  it('CA-F6-05-01 la fila con feedbackOverdue muestra la marca en la celda de etapa', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    await waitFor(() => expect(rows().length).toBeGreaterThan(1))

    const cell = stageCell(rowOf(IVAN.candidateName))
    expect(cell).toHaveAttribute('data-label', label('recruiterApplications.columns.stage'))
    expect(within(cell).getByText(label('feedback.overdueBadge'))).toBeVisible()
  })

  it('CA-F6-05-03 las filas con feedbackOverdue = false no la muestran', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    await waitFor(() => expect(rows().length).toBeGreaterThan(1))

    const withBadge = rows().filter((row) => within(row).queryByText(label('feedback.overdueBadge')))
    expect(withBadge).toEqual([rowOf(IVAN.candidateName)])
  })

  it('CA-F6-05-03 una descartada con la retroalimentación publicada no la muestra', async () => {
    addMockApplication(structuredClone(MOCK_PUBLISHED_FEEDBACK_APPLICATION))
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    await waitFor(() => expect(rows().length).toBeGreaterThan(1))

    const row = rowOf(MOCK_PUBLISHED_FEEDBACK_APPLICATION.candidateName)
    expect(within(row).queryByText(label('feedback.overdueBadge'))).toBeNull()
  })

  it('CA-F6-05-01 también en una vacante cerrada', async () => {
    addMockApplication({
      ...structuredClone(IVAN),
      id: '20000000-0000-4000-8000-000000000126',
      jobOpeningId: MOCK_CLOSED_JOB_OPENING_ID,
      candidateName: 'Rita Cerrada',
      candidateEmail: 'rita@example.com',
      trackingToken: 'mock-tracking-closed-overdue-000000000000000000126',
    })
    renderAt(listPath(MOCK_CLOSED_JOB_OPENING_ID))
    await waitFor(() => expect(rows()).toHaveLength(2))

    expect(within(stageCell(rowOf('Rita Cerrada'))).getByText(label('feedback.overdueBadge'))).toBeVisible()
    expect(within(rowOf('Elena Martín')).queryByText(label('feedback.overdueBadge'))).toBeNull()
  })

  it('RNF-FE-03 la marca se apila bajo la etapa dentro de la celda (sin columna nueva)', async () => {
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    await waitFor(() => expect(rows().length).toBeGreaterThan(1))

    const table = screen.getByRole('table', { name: label('recruiterApplications.title') })
    expect(within(table).getAllByRole('columnheader')).toHaveLength(6)
    const wrapper = within(stageCell(rowOf(IVAN.candidateName))).getByText(label('feedback.overdueBadge')).parentElement!
    expect(wrapper).toHaveClass('flex-col')
  })
})
