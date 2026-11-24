import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse, delay } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import { API_URL } from '../../lib/api'
import {
  getMockJobPostingDetail,
  getMockPanelJobPostings,
  MOCK_CREDENTIALS,
  MOCK_JOB_POSTING_DETAILS,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { server } from '../../test/msw/server'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { formatDate } from '../i18n/format'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import type { JobPostingStatus } from './panelApi'
import { JobPostingDetailPage } from './JobPostingDetailPage'
import { toWireDetail } from '../../test/msw/wire'

function label(key: TranslationKey): string {
  return translate('es', key)
}

function detailWithStatus(status: JobPostingStatus) {
  const detail = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === status)
  if (!detail) throw new Error(`Falta una vacante ${status} en el mock`)
  return detail
}

function renderPage(jobPostingId: string, token = MOCK_TOKEN) {
  const value: AuthContextValue = {
    status: 'authenticated',
    session: {
      token,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    },
    login: vi.fn(),
    logout: vi.fn(),
    notice: null,
  }
  const path = `/panel/jobs/${jobPostingId}`
  window.history.replaceState({}, '', path)

  return render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath={path}>
        <AuthContext.Provider value={value}>
          <JobPostingDetailPage />
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
}

function field(name: TranslationKey) {
  const term = screen.getByText(label(name), { selector: 'dt' })
  const definition = term.nextElementSibling
  if (!definition) throw new Error(`Falta el valor de ${name}`)
  return definition
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('detalle de vacante en el panel (CA-11-01, CA-11-02)', () => {
  it('muestra el estado de carga mientras pide la vacante (T-FE-08.02)', async () => {
    const posting = detailWithStatus('draft')
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, async () => {
        await delay(40)
        return HttpResponse.json(toWireDetail(posting))
      }),
    )

    renderPage(posting.id)

    expect(screen.getByText(label('common.loading'))).toBeInTheDocument()
    expect(await screen.findByRole('heading', { level: 1, name: posting.title })).toBeInTheDocument()
  })

  it('muestra todos los campos de una vacante publicada (T-FE-08.02)', async () => {
    const posting = detailWithStatus('published')
    renderPage(posting.id)

    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
    expect(screen.getByText(posting.description)).toBeInTheDocument()
    expect(field('jobPosting.detail.status')).toHaveTextContent(
      label('jobPosting.status.published'),
    )
    expect(field('jobPosting.form.level')).toHaveTextContent(label('jobPosting.level.junior'))
    expect(field('jobPosting.form.modality')).toHaveTextContent(
      label('jobPosting.modality.onsite'),
    )
    expect(field('jobPosting.form.location')).toHaveTextContent('Madrid')
    expect(field('jobPosting.detail.createdAt')).toHaveTextContent(
      formatDate('es', posting.createdAt),
    )
    expect(field('jobPosting.detail.updatedAt')).toHaveTextContent(
      formatDate('es', posting.updatedAt),
    )
    expect(field('jobPosting.detail.publishedAt')).toHaveTextContent(
      formatDate('es', posting.publishedAt ?? ''),
    )
    expect(screen.queryByText(label('jobPosting.detail.closedAt'), { selector: 'dt' })).toBeNull()
  })

  it('separa los requisitos en obligatorios y deseables (T-FE-08.02)', async () => {
    const posting = detailWithStatus('published')
    renderPage(posting.id)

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

  it('muestra un borrador sin ubicación ni deseables con textos amables (T-FE-08.02)', async () => {
    const posting = detailWithStatus('draft')
    renderPage(posting.id)

    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
    expect(field('jobPosting.detail.status')).toHaveTextContent(label('jobPosting.status.draft'))
    expect(field('jobPosting.form.location')).toHaveTextContent(
      label('jobPosting.detail.noLocation'),
    )
    expect(screen.getByText(label('jobPosting.detail.noPreferred'))).toBeInTheDocument()
    expect(
      screen.queryByText(label('jobPosting.detail.publishedAt'), { selector: 'dt' }),
    ).toBeNull()
  })

  it('muestra la fecha de cierre de una vacante cerrada (T-FE-08.02)', async () => {
    const posting = detailWithStatus('closed')
    renderPage(posting.id)

    await screen.findByRole('heading', { level: 1, name: posting.title })
    expect(field('jobPosting.detail.closedAt')).toHaveTextContent(
      formatDate('es', posting.closedAt ?? ''),
    )
  })

  it('escapa el contenido de usuario y no interpreta HTML (T-FE-08.02)', async () => {
    const posting = {
      ...detailWithStatus('draft'),
      title: '<b>Título</b>',
      description: '<img src=x onerror=alert(1)> descripción',
    }
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, () => HttpResponse.json(toWireDetail(posting))),
    )
    renderPage(posting.id)

    expect(
      await screen.findByRole('heading', { level: 1, name: '<b>Título</b>' }),
    ).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
  })
})

describe('acciones del detalle por estado (CA-11-01, CA-04-06)', () => {
  it.each(['draft', 'published'] as const)(
    'ofrece editar una vacante %s (T-FE-08.03)',
    async (status) => {
      const posting = detailWithStatus(status)
      renderPage(posting.id)

      expect(
        await screen.findByRole('link', { name: label('jobPosting.actions.edit') }),
      ).toHaveAttribute('href', `/panel/jobs/${posting.id}/edit`)
    },
  )

  it('no ofrece editar ni otras acciones en una vacante cerrada (T-FE-08.03)', async () => {
    const posting = detailWithStatus('closed')
    renderPage(posting.id)

    await screen.findByRole('heading', { level: 1, name: posting.title })
    expect(
      screen.queryByRole('link', { name: label('jobPosting.actions.edit') }),
    ).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('"Editar" abre la edición dentro de la app (T-FE-08.03)', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    renderPage(posting.id)

    await user.click(await screen.findByRole('link', { name: label('jobPosting.actions.edit') }))

    expect(window.location.pathname).toBe(`/panel/jobs/${posting.id}/edit`)
  })

  it('siempre permite volver al panel (T-FE-08.03)', async () => {
    const posting = detailWithStatus('closed')
    renderPage(posting.id)

    expect(
      await screen.findByRole('link', { name: label('jobPosting.actions.backToPanel') }),
    ).toHaveAttribute('href', '/panel')
  })
})

describe('errores del detalle (CA-11-03)', () => {
  it('muestra un aviso amable si la vacante no existe', async () => {
    renderPage('10000000-0000-4000-8000-00000000ffff')

    expect(await screen.findByText(label('errors.jobPostingNotFound'))).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: label('jobPosting.actions.backToPanel') }),
    ).toBeInTheDocument()
  })

  it('sin sesión válida muestra que hay que iniciar sesión y nunca el mensaje del servidor', async () => {
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, () =>
        HttpResponse.json(
          { code: 'authentication_required', message: 'secreto del servidor' },
          { status: 401 },
        ),
      ),
    )
    renderPage(detailWithStatus('draft').id, 'token-invalido')

    expect(
      await screen.findByText(label('errors.authenticationRequired')),
    ).toBeInTheDocument()
    expect(screen.queryByText('secreto del servidor')).not.toBeInTheDocument()
  })

  it('permite reintentar tras un error del servicio', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    let calls = 0
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, () => {
        calls += 1
        return calls === 1
          ? HttpResponse.json({ code: 'service_unavailable' }, { status: 503 })
          : HttpResponse.json(toWireDetail(posting))
      }),
    )
    renderPage(posting.id)

    await user.click(await screen.findByRole('button', { name: label('common.retry') }))

    expect(
      await screen.findByRole('heading', { level: 1, name: posting.title }),
    ).toBeInTheDocument()
  })
})

function actionButton(key: TranslationKey) {
  return screen.queryByRole('button', { name: label(key) })
}

function panelStatus(id: string) {
  return getMockPanelJobPostings().find((item) => item.id === id)?.status
}

describe('acciones válidas por estado (T-FE-09.01, CA-04-01, CA-04-03, CA-04-04)', () => {
  it('un borrador ofrece publicar y eliminar, pero no cerrar', async () => {
    const posting = detailWithStatus('draft')
    renderPage(posting.id)

    expect(
      await screen.findByRole('button', { name: label('jobPosting.actions.publish') }),
    ).toBeEnabled()
    expect(actionButton('jobPosting.actions.delete')).toBeEnabled()
    expect(actionButton('jobPosting.actions.close')).not.toBeInTheDocument()
  })

  it('una publicada solo ofrece cerrar: ni volver a borrador ni eliminar', async () => {
    const posting = detailWithStatus('published')
    renderPage(posting.id)

    expect(
      await screen.findByRole('button', { name: label('jobPosting.actions.close') }),
    ).toBeEnabled()
    expect(actionButton('jobPosting.actions.publish')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.delete')).not.toBeInTheDocument()
  })

  it('una cerrada no ofrece publicar, cerrar ni eliminar', async () => {
    const posting = detailWithStatus('closed')
    renderPage(posting.id)

    await screen.findByRole('heading', { level: 1, name: posting.title })
    expect(actionButton('jobPosting.actions.publish')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.close')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.delete')).not.toBeInTheDocument()
  })
})

describe('publicar (T-FE-09.02, CA-04-08)', () => {
  it('deshabilita las acciones mientras procesa y no repite la petición', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    let calls = 0
    server.use(
      http.post(`${API_URL}/v1/recruiter/job-openings/:id/publish`, async () => {
        calls += 1
        await delay(60)
        return HttpResponse.json(
          toWireDetail({
          ...posting,
          status: 'published',
          publishedAt: '2026-11-18T09:00:00.000Z',
        }),
      )
      }),
    )
    renderPage(posting.id)

    const publish = await screen.findByRole('button', {
      name: label('jobPosting.actions.publish'),
    })
    await user.click(publish)

    const pending = screen.getByRole('button', { name: label('jobPosting.actions.publishing') })
    expect(pending).toBeDisabled()
    expect(actionButton('jobPosting.actions.delete')).toBeDisabled()
    await user.click(pending)

    expect(await screen.findByText(label('jobPosting.transitions.published'))).toBeInTheDocument()
    expect(calls).toBe(1)
  })

  it('pasa a publicada, muestra la fecha y actualiza el panel', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.publish') }),
    )

    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent(
        label('jobPosting.transitions.published'),
      ),
    )
    expect(field('jobPosting.detail.status')).toHaveTextContent(
      label('jobPosting.status.published'),
    )
    expect(field('jobPosting.detail.publishedAt')).not.toBeEmptyDOMElement()
    expect(actionButton('jobPosting.actions.publish')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.close')).toBeEnabled()
    expect(panelStatus(posting.id)).toBe('published')
  })

  it('si el servicio falla, avisa y no cambia el estado', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    server.use(
      http.post(`${API_URL}/v1/recruiter/job-openings/:id/publish`, () =>
        HttpResponse.json(
          { code: 'service_unavailable', message: 'secreto del servidor' },
          { status: 503 },
        ),
      ),
    )
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.publish') }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      label('errors.serviceUnavailable'),
    )
    expect(screen.queryByText('secreto del servidor')).not.toBeInTheDocument()
    expect(field('jobPosting.detail.status')).toHaveTextContent(label('jobPosting.status.draft'))
    expect(actionButton('jobPosting.actions.publish')).toBeEnabled()
  })
})

describe('cerrar (T-FE-09.03, CA-04-01, CA-04-03)', () => {
  it('deshabilita el botón mientras procesa', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('published')
    server.use(
      http.post(`${API_URL}/v1/recruiter/job-openings/:id/close`, async () => {
        await delay(60)
        return HttpResponse.json(
          toWireDetail({
          ...posting,
          status: 'closed',
          closedAt: '2026-11-18T09:00:00.000Z',
        }),
      )
      }),
    )
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.close') }),
    )

    expect(
      screen.getByRole('button', { name: label('jobPosting.actions.closing') }),
    ).toBeDisabled()
    expect(await screen.findByText(label('jobPosting.transitions.closed'))).toBeInTheDocument()
  })

  it('pasa a cerrada, muestra la fecha de cierre, retira las acciones y actualiza el panel', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('published')
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.close') }),
    )

    await waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent(
        label('jobPosting.transitions.closed'),
      ),
    )
    expect(field('jobPosting.detail.status')).toHaveTextContent(label('jobPosting.status.closed'))
    expect(field('jobPosting.detail.closedAt')).not.toBeEmptyDOMElement()
    expect(actionButton('jobPosting.actions.close')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.publish')).not.toBeInTheDocument()
    expect(
      screen.queryByRole('link', { name: label('jobPosting.actions.edit') }),
    ).not.toBeInTheDocument()
    expect(panelStatus(posting.id)).toBe('closed')
  })
})

describe('eliminar borrador (T-FE-09.04, CA-04-04)', () => {
  it('pide confirmación y, al cancelar, no borra nada', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    let deleteCalls = 0
    server.events.on('request:start', ({ request }) => {
      if (request.method === 'DELETE') deleteCalls += 1
    })
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.delete') }),
    )

    const dialog = await screen.findByRole('dialog', {
      name: label('jobPosting.transitions.deleteTitle'),
    })
    expect(
      within(dialog).getByText(label('jobPosting.transitions.deleteDescription')),
    ).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: label('common.cancel') })).toHaveFocus()

    await user.click(within(dialog).getByRole('button', { name: label('common.cancel') }))
    server.events.removeAllListeners()

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(deleteCalls).toBe(0)
    expect(getMockJobPostingDetail(posting.id)).toBeDefined()
    expect(window.location.pathname).toBe(`/panel/jobs/${posting.id}`)
  })

  it('al confirmar borra el borrador y vuelve al panel', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.delete') }),
    )
    const dialog = await screen.findByRole('dialog')
    await user.click(
      within(dialog).getByRole('button', {
        name: label('jobPosting.transitions.deleteConfirm'),
      }),
    )

    await waitFor(() => expect(window.location.pathname).toBe('/panel'))
    expect(getMockJobPostingDetail(posting.id)).toBeUndefined()
    expect(getMockPanelJobPostings().some((item) => item.id === posting.id)).toBe(false)
  })

  it('deshabilita la confirmación mientras borra', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    server.use(
      http.delete(`${API_URL}/v1/recruiter/job-openings/:id`, async () => {
        await delay(60)
        return new HttpResponse(null, { status: 204 })
      }),
    )
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.delete') }),
    )
    const dialog = await screen.findByRole('dialog')
    await user.click(
      within(dialog).getByRole('button', {
        name: label('jobPosting.transitions.deleteConfirm'),
      }),
    )

    expect(
      within(dialog).getByRole('button', { name: label('jobPosting.actions.deleting') }),
    ).toBeDisabled()
    await waitFor(() => expect(window.location.pathname).toBe('/panel'))
  })
})

describe('conflicto de transición (T-FE-09.05, CA-04-08)', () => {
  it('si ya estaba publicada, recarga la vacante y lo explica sin estado optimista', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    const alreadyPublished = {
      ...posting,
      status: 'published' as const,
      publishedAt: '2026-11-18T08:00:00.000Z',
    }
    let gets = 0
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, () => {
        gets += 1
        return HttpResponse.json(toWireDetail(gets === 1 ? posting : alreadyPublished))
      }),
      http.post(`${API_URL}/v1/recruiter/job-openings/:id/publish`, () =>
        HttpResponse.json(
          { code: 'invalid_status_transition', message: 'secreto' },
          { status: 409 },
        ),
      ),
    )
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.publish') }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      label('errors.transitionConflict'),
    )
    await waitFor(() =>
      expect(field('jobPosting.detail.status')).toHaveTextContent(
        label('jobPosting.status.published'),
      ),
    )
    expect(gets).toBe(2)
    expect(
      screen.queryByText(label('jobPosting.transitions.published')),
    ).not.toBeInTheDocument()
    expect(screen.queryByText('secreto')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.publish')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.close')).toBeEnabled()
  })

  it('si ya estaba cerrada, recarga y retira las acciones', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('published')
    let gets = 0
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, () => {
        gets += 1
        return HttpResponse.json(
          toWireDetail(
            gets === 1
              ? posting
              : { ...posting, status: 'closed', closedAt: '2026-11-18T08:00:00.000Z' },
          ),
        )
      }),
      http.post(`${API_URL}/v1/recruiter/job-openings/:id/close`, () =>
        HttpResponse.json({ code: 'invalid_status_transition' }, { status: 409 }),
      ),
    )
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.close') }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      label('errors.transitionConflict'),
    )
    await waitFor(() =>
      expect(field('jobPosting.detail.status')).toHaveTextContent(
        label('jobPosting.status.closed'),
      ),
    )
    expect(actionButton('jobPosting.actions.close')).not.toBeInTheDocument()
  })

  it('si el borrador ya se publicó, el borrado recarga y deja de ofrecer eliminar', async () => {
    const user = userEvent.setup()
    const posting = detailWithStatus('draft')
    let gets = 0
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/:id`, () => {
        gets += 1
        return HttpResponse.json(
          toWireDetail(
            gets === 1
              ? posting
              : { ...posting, status: 'published', publishedAt: '2026-11-18T08:00:00.000Z' },
          ),
        )
      }),
      http.delete(`${API_URL}/v1/recruiter/job-openings/:id`, () =>
        HttpResponse.json({ code: 'job_opening_not_deletable', message: 'x' }, { status: 409 }),
      ),
    )
    renderPage(posting.id)

    await user.click(
      await screen.findByRole('button', { name: label('jobPosting.actions.delete') }),
    )
    const dialog = await screen.findByRole('dialog')
    await user.click(
      within(dialog).getByRole('button', {
        name: label('jobPosting.transitions.deleteConfirm'),
      }),
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      label('errors.jobPostingNotDeletable'),
    )
    await waitFor(() =>
      expect(field('jobPosting.detail.status')).toHaveTextContent(
        label('jobPosting.status.published'),
      ),
    )
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(actionButton('jobPosting.actions.delete')).not.toBeInTheDocument()
    expect(window.location.pathname).toBe(`/panel/jobs/${posting.id}`)
  })
})

describe('enlace a las postulaciones (T-FE-24.05, CA-B-09-06)', () => {
  it.each(['published', 'closed'] as const)('con %s muestra «Ver postulaciones»', async (status) => {
    const posting = detailWithStatus(status)
    renderPage(posting.id)

    const link = await screen.findByRole('link', { name: label('recruiterApplications.viewApplications') })
    expect(link).toHaveAttribute('href', `/panel/jobs/${posting.id}/applications`)
  })

  it('con draft no muestra «Ver postulaciones»', async () => {
    const posting = detailWithStatus('draft')
    renderPage(posting.id)

    await screen.findByRole('heading', { level: 1, name: posting.title })
    expect(
      screen.queryByRole('link', { name: label('recruiterApplications.viewApplications') }),
    ).not.toBeInTheDocument()
  })
})
