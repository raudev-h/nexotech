import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse, delay } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import { API_URL } from '../../lib/api'
import { MOCK_CREDENTIALS, MOCK_PANEL_JOB_POSTINGS, MOCK_TOKEN } from '../../test/msw/state'
import { server } from '../../test/msw/server'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate } from '../i18n/i18n'
import { JobPostingListPage } from './JobPostingListPage'
import { wirePageOf } from '../../test/msw/wire'

function renderList() {
  const value: AuthContextValue = {
    status: 'authenticated',
    session: {
      token: MOCK_TOKEN,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    },
    login: vi.fn(),
    logout: vi.fn(),
    notice: null,
  }

  return render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath="/panel">
        <AuthContext.Provider value={value}>
          <JobPostingListPage />
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
}

describe('página de listado del panel', () => {
  it('muestra el estado de carga (T-FE-05.03)', async () => {
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings`, async () => {
        await delay(40)
        return HttpResponse.json(wirePageOf(MOCK_PANEL_JOB_POSTINGS))
      }),
    )

    renderList()

    expect(screen.getByRole('status')).toHaveTextContent(
      translate('es', 'common.loading'),
    )
    expect(await screen.findByText(MOCK_PANEL_JOB_POSTINGS[0]?.title ?? '')).toBeInTheDocument()
  })

  it('lista las vacantes en los tres estados y ofrece el alta (T-FE-05.03)', async () => {
    renderList()

    expect(
      await screen.findByText(MOCK_PANEL_JOB_POSTINGS[0]?.title ?? ''),
    ).toBeInTheDocument()

    for (const posting of MOCK_PANEL_JOB_POSTINGS) {
      expect(screen.getByText(posting.title)).toBeInTheDocument()
    }
    expect(screen.getByText(translate('es', 'jobPosting.status.draft'))).toBeInTheDocument()
    expect(screen.getByText(translate('es', 'jobPosting.status.published'))).toBeInTheDocument()
    expect(screen.getByText(translate('es', 'jobPosting.status.closed'))).toBeInTheDocument()
    expect(screen.getByRole('link', { name: translate('es', 'panel.newJob') })).toHaveAttribute(
      'href',
      '/panel/jobs/new',
    )
  })

  it('muestra el estado vacío cuando no hay vacantes (T-FE-05.03)', async () => {
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings`, () => HttpResponse.json(wirePageOf([]))),
    )

    renderList()

    expect(await screen.findByText(translate('es', 'panel.emptyTitle'))).toBeInTheDocument()
  })

  it('muestra el error y permite reintentar (T-FE-05.03)', async () => {
    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings`, () =>
        HttpResponse.json({ code: 'service_unavailable' }, { status: 503 }),
      ),
    )

    renderList()

    expect(await screen.findByRole('alert')).toHaveTextContent(
      translate('es', 'errors.serviceUnavailable'),
    )

    server.resetHandlers()
    const user = userEvent.setup()
    await user.click(
      screen.getByRole('button', { name: translate('es', 'common.retry') }),
    )

    expect(await screen.findByText(MOCK_PANEL_JOB_POSTINGS[0]?.title ?? '')).toBeInTheDocument()
  })
})
