import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  getMockApplicationsOf,
  MOCK_CLOSED_JOB_OPENING_ID,
  MOCK_CREDENTIALS,
  MOCK_DRAFT_JOB_OPENING_ID,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { formatDate } from '../i18n/format'
import { translate, type TranslationKey } from '../i18n/i18n'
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
    gitlab_username: null,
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
      for (const username of [application.githubUsername, application.gitlabUsername]) {
        if (username) expect(row).toHaveTextContent(username)
      }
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

    expect(await screen.findByText(label('recruiterApplications.empty'))).toBeInTheDocument()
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

    expect(await screen.findByRole('alert')).toHaveTextContent(label('errors.serviceUnavailable'))
    expect(screen.getByRole('button', { name: label('common.retry') })).toBeInTheDocument()
  })
})

describe('«Cargar más» (T-FE-24.03, CA-B-09-01)', () => {
  it('con 25 y page_size 20 se ven 20, «Cargar más» añade 5 sin repetir y desaparece', async () => {
    const items = serveMany(25)
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(20))
    await user.click(screen.getByRole('button', { name: label('recruiterApplications.loadMore') }))

    await waitFor(() => expect(rows()).toHaveLength(25))
    const names = rows().map((row) => within(row).getByRole('rowheader').textContent)
    expect(names).toEqual(items.map((item) => item.candidate_name))
    expect(new Set(names).size).toBe(25)
    expect(screen.queryByRole('button', { name: label('recruiterApplications.loadMore') })).not.toBeInTheDocument()
  })
})

describe('filtro por etapa (T-FE-24.04, CA-B-09-02)', () => {
  it('elegir interview pone ?stage=interview, filtra la petición y vuelve a la página 1', async () => {
    serveMany(25)
    const requests = watchListRequests()
    renderAt(listPath(MOCK_PUBLISHED_JOB_OPENING_ID))
    const user = userEvent.setup()

    await waitFor(() => expect(rows()).toHaveLength(20))
    await user.click(screen.getByRole('button', { name: label('recruiterApplications.loadMore') }))
    await waitFor(() => expect(rows()).toHaveLength(25))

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

    expect(await screen.findByText(label('recruiterApplications.emptyFiltered'))).toBeInTheDocument()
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
