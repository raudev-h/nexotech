import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { delay, http, HttpResponse } from 'msw'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { server } from '../../test/msw/server'
import { MOCK_JOB_POSTING_DETAILS } from '../../test/msw/state'
import { formatDate } from '../i18n/format'
import { translate, type TranslationKey } from '../i18n/i18n'
import { toWireDetail } from '../../test/msw/wire'

function label(key: TranslationKey): string {
  return translate('es', key)
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function detail(status: 'draft' | 'published' | 'closed') {
  const found = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === status)
  if (!found) throw new Error(`Falta una vacante ${status}`)
  return found
}

function field(name: TranslationKey) {
  const term = screen.getByText(label(name), { selector: 'dt' })
  const definition = term.nextElementSibling
  if (!definition) throw new Error(`Falta el valor de ${name}`)
  return definition
}

function page() {
  return document.querySelector('[data-route="publicJobDetail"]') as HTMLElement
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('página de detalle público (T-FE-11.02, CA-06-01)', () => {
  it('muestra el estado de carga mientras pide la vacante', async () => {
    const posting = detail('published')
    server.use(
      http.get(`${API_URL}/v1/job-openings/:id`, async () => {
        await delay(40)
        return HttpResponse.json(toWireDetail(posting))
      }),
    )
    renderAt(`/jobs/${posting.id}`)

    expect(screen.getByText(label('common.loading'))).toBeInTheDocument()
    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
  })

  it('muestra todos los campos de una vacante publicada', async () => {
    const posting = detail('published')
    renderAt(`/jobs/${posting.id}`)

    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    expect(screen.getByText(posting.description)).toBeInTheDocument()
    expect(field('jobPosting.form.level')).toHaveTextContent(label('jobPosting.level.junior'))
    expect(field('jobPosting.form.modality')).toHaveTextContent(
      label('jobPosting.modality.onsite'),
    )
    expect(field('jobPosting.form.location')).toHaveTextContent('Madrid')
    expect(field('jobPosting.detail.publishedAt')).toHaveTextContent(
      formatDate('es', posting.publishedAt ?? ''),
    )
    expect(field('jobPosting.detail.updatedAt')).toHaveTextContent(
      formatDate('es', posting.updatedAt),
    )
    expect(
      screen.queryByText(label('jobPosting.detail.closedAt'), { selector: 'dt' }),
    ).not.toBeInTheDocument()
    expect(document.title).toBe(`${posting.title} | ${label('common.appName')}`)
  })

  it('separa los requisitos en obligatorios y deseables', async () => {
    const posting = detail('published')
    renderAt(`/jobs/${posting.id}`)

    const required = await screen.findByRole('list', {
      name: label('jobPosting.detail.requiredRequirements'),
    })
    const preferred = screen.getByRole('list', {
      name: label('jobPosting.detail.preferredRequirements'),
    })

    expect(within(required).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'PostgreSQL',
    ])
    expect(within(preferred).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Docker',
    ])
  })

  it('sin ubicación ni deseables muestra textos amables', async () => {
    const posting = {
      ...detail('published'),
      location: null,
      modality: 'remote' as const,
      requirements: detail('published').requirements.filter((item) => item.kind === 'required'),
    }
    server.use(
      http.get(`${API_URL}/v1/job-openings/:id`, () => HttpResponse.json(toWireDetail(posting))),
    )
    renderAt(`/jobs/${posting.id}`)

    await screen.findByRole('heading', { level: 1, name: posting.title })
    expect(field('jobPosting.form.location')).toHaveTextContent(
      label('jobPosting.detail.noLocation'),
    )
    expect(screen.getByText(label('jobPosting.detail.noPreferred'))).toBeInTheDocument()
  })

  it('no ofrece acciones del panel ni muestra el estado interno', async () => {
    const posting = detail('published')
    renderAt(`/jobs/${posting.id}`)

    await screen.findByRole('heading', { level: 1, name: posting.title })
    // Desde 002 el único botón visible es el de postularse (T-FE-21.08).
    expect(within(page()).getAllByRole('button').map((button) => button.textContent)).toEqual([
      `${label('applications.apply')} ${posting.title}`,
    ])
    for (const action of ['publish', 'close', 'delete'] as const) {
      expect(
        within(page()).queryByRole('button', { name: label(`jobPosting.actions.${action}`) }),
      ).not.toBeInTheDocument()
    }
    expect(
      within(page()).queryByRole('link', { name: label('jobPosting.actions.edit') }),
    ).not.toBeInTheDocument()
    expect(within(page()).queryByText(label('publicJobs.closedNotice'))).not.toBeInTheDocument()
  })

  it('escapa el contenido y no interpreta HTML', async () => {
    const posting = {
      ...detail('published'),
      title: '<b>Título</b>',
      description: '<img src=x onerror=alert(1)> descripción',
    }
    server.use(
      http.get(`${API_URL}/v1/job-openings/:id`, () => HttpResponse.json(toWireDetail(posting))),
    )
    renderAt(`/jobs/${posting.id}`)

    expect(
      await screen.findByRole('heading', { level: 1, name: '<b>Título</b>' }),
    ).toBeInTheDocument()
    expect(page().querySelector('img')).toBeNull()
  })

  it('permite volver al listado de vacantes', async () => {
    const user = userEvent.setup()
    const posting = detail('published')
    renderAt(`/jobs/${posting.id}`)

    await user.click(
      await screen.findByRole('link', { name: label('publicJobs.backToList') }),
    )

    expect(window.location.pathname).toBe('/')
    expect(
      await screen.findByRole('heading', { level: 1, name: label('publicJobs.title') }),
    ).toBeInTheDocument()
  })

  it('desde la landing, «Ver descripción» abre el detalle dentro de la app', async () => {
    const user = userEvent.setup()
    const posting = detail('published')
    renderAt('/')

    await user.click(
      await screen.findByRole('link', {
        name: `${label('publicJobs.viewDescription')} ${posting.title}`,
      }),
    )

    expect(window.location.pathname).toBe(`/jobs/${posting.id}`)
    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
  })
})

describe('vacante cerrada por URL (T-FE-11.03, CA-06-02, CA-06-04)', () => {
  it('la URL directa funciona y avisa de que ya no acepta postulaciones', async () => {
    const posting = detail('closed')
    renderAt(`/jobs/${posting.id}`)

    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
    expect(screen.getByText(label('publicJobs.closedNotice'))).toBeInTheDocument()
    expect(field('jobPosting.detail.closedAt')).toHaveTextContent(
      formatDate('es', posting.closedAt ?? ''),
    )
    expect(
      screen.getByRole('list', { name: label('jobPosting.detail.requiredRequirements') }),
    ).toBeInTheDocument()
  })

  it('la vacante cerrada no aparece en el listado de la landing', async () => {
    const closed = detail('closed')
    renderAt('/')

    await screen.findByRole('heading', { level: 2, name: detail('published').title })
    expect(screen.queryByText(closed.title)).not.toBeInTheDocument()
  })
})

describe('no encontrada y errores (CA-06-03, CA-05-06)', () => {
  it.each([
    ['un borrador', () => detail('draft').id],
    ['un id inexistente', () => '10000000-0000-4000-8000-00000000ffff'],
  ])('%s muestra "no encontrada" sin datos ni reintento', async (_name, id) => {
    renderAt(`/jobs/${id()}`)

    expect(
      await screen.findByRole('heading', { name: label('publicJobs.notFoundTitle') }),
    ).toBeInTheDocument()
    expect(screen.getByText(label('errors.jobPostingNotFound'))).toBeInTheDocument()
    expect(screen.queryByText(detail('draft').title)).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: label('common.retry') }),
    ).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: label('publicJobs.backToList') })).toHaveAttribute(
      'href',
      '/',
    )
  })

  it('un 503 muestra error con reintento y no un "no encontrada"', async () => {
    const user = userEvent.setup()
    const posting = detail('published')
    let calls = 0
    server.use(
      http.get(`${API_URL}/v1/job-openings/:id`, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json(
              { code: 'service_unavailable', message: 'secreto del servidor' },
              { status: 503 },
            )
          : HttpResponse.json(toWireDetail(posting))
      }),
    )
    renderAt(`/jobs/${posting.id}`)

    expect(await screen.findByRole('alert')).toHaveTextContent(label('errors.serviceUnavailable'))
    expect(
      screen.queryByRole('heading', { name: label('publicJobs.notFoundTitle') }),
    ).not.toBeInTheDocument()
    expect(screen.queryByText('secreto del servidor')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: label('common.retry') }))

    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
  })

  it('al cambiar de vacante no muestra la anterior mientras carga', async () => {
    const published = detail('published')
    const closed = detail('closed')
    server.use(
      http.get(`${API_URL}/v1/job-openings/:id`, async ({ params }) => {
        if (params.id === closed.id) {
          await delay(60)
          return HttpResponse.json(toWireDetail(closed))
        }
        return HttpResponse.json(toWireDetail(published))
      }),
    )
    renderAt(`/jobs/${published.id}`)
    await screen.findByRole('heading', { level: 1, name: published.title })

    window.history.pushState({}, '', `/jobs/${closed.id}`)
    window.dispatchEvent(new PopStateEvent('popstate'))

    await waitFor(() =>
      expect(
        screen.queryByRole('heading', { level: 1, name: published.title }),
      ).not.toBeInTheDocument(),
    )
    expect(
      await screen.findByRole('heading', { level: 1, name: closed.title }),
    ).toBeInTheDocument()
  })
})
