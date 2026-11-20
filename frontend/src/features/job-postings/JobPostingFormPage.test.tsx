import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import { API_URL } from '../../lib/api'
import {
  getMockPanelJobPostings,
  MOCK_CREDENTIALS,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { server } from '../../test/msw/server'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import { JobPostingFormPage } from './JobPostingFormPage'

function label(key: TranslationKey): string {
  return translate('es', key)
}

beforeEach(() => {
  window.history.replaceState({}, '', '/panel/jobs/new')
})

function renderPage() {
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

  render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath="/panel/jobs/new">
        <AuthContext.Provider value={value}>
          <JobPostingFormPage />
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
}

async function fillValidForm() {
  const user = userEvent.setup()
  await user.type(
    screen.getByLabelText(label('jobPosting.form.title')),
    'Backend engineer',
  )
  await user.type(
    screen.getByLabelText(label('jobPosting.form.description')),
    'Buscamos una persona para construir servicios con Python.',
  )
  await user.selectOptions(
    screen.getByLabelText(label('jobPosting.form.level')),
    'semi_senior',
  )
  await user.selectOptions(
    screen.getByLabelText(label('jobPosting.form.modality')),
    'remote',
  )
  await user.click(await screen.findByRole('checkbox', { name: 'Python' }))
  return user
}

describe('alta de vacante (CA-03-01 a CA-03-08, CA-03-10)', () => {
  it('crea el borrador y redirige al detalle (T-FE-06.05)', async () => {
    renderPage()
    const before = getMockPanelJobPostings().length
    const user = await fillValidForm()

    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    await waitFor(() => {
      expect(window.location.pathname).toMatch(/^\/panel\/jobs\/[^/]+$/)
    })
    expect(getMockPanelJobPostings().length).toBe(before + 1)
    expect(getMockPanelJobPostings()[0]?.status).toBe('draft')
  })

  it('pinta los fields junto al campo y nunca el mensaje del servidor (T-FE-06.04)', async () => {
    server.use(
      http.post(`${API_URL}/v1/recruiter/job-openings`, () =>
        HttpResponse.json(
          {
            code: 'validation_error',
            message: 'SECRETO INTERNO',
            fields: { title: ['missing'] },
          },
          { status: 422 },
        ),
      ),
    )

    renderPage()
    const user = await fillValidForm()

    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(await screen.findByText(label('validation.required'))).toBeInTheDocument()
    expect(screen.getAllByText(label('errors.validation'))).toHaveLength(1)
    expect(screen.queryByText('SECRETO INTERNO')).not.toBeInTheDocument()
    expect(window.location.pathname).toBe('/panel/jobs/new')
  })

  it('maneja html_not_allowed y escapa el texto del servidor (T-FE-06.04)', async () => {
    server.use(
      http.post(`${API_URL}/v1/recruiter/job-openings`, () =>
        HttpResponse.json(
          {
            code: 'html_not_allowed',
            message: '<img src=x onerror=alert(1)>',
            fields: { description: ['<b>no permitido</b>'] },
          },
          { status: 422 },
        ),
      ),
    )

    const { container } = render(
      <I18nProvider initialLocale="es">
        <RouterProvider initialPath="/panel/jobs/new">
          <AuthContext.Provider
            value={{
              status: 'authenticated',
              session: {
                token: MOCK_TOKEN,
                expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
                recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
              },
              login: vi.fn(),
              logout: vi.fn(),
              notice: null,
            }}
          >
            <JobPostingFormPage />
          </AuthContext.Provider>
        </RouterProvider>
      </I18nProvider>,
    )

    const user = await fillValidForm()

    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(
      await screen.findByText(label('errors.htmlNotAllowed')),
    ).toBeInTheDocument()
    expect(screen.getAllByText(label('errors.validation'))).toHaveLength(1)
    expect(screen.queryByText('<b>no permitido</b>')).not.toBeInTheDocument()
    expect(container.querySelector('img')).toBeNull()
  })

  it('un error del servicio muestra su propio mensaje y no el resumen de campos', async () => {
    server.use(
      http.post(`${API_URL}/v1/recruiter/job-openings`, () =>
        HttpResponse.json({ code: 'service_unavailable' }, { status: 503 }),
      ),
    )

    renderPage()
    const user = await fillValidForm()

    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.create') }),
    )

    expect(
      await screen.findByText(label('errors.serviceUnavailable')),
    ).toBeInTheDocument()
    expect(screen.queryByText(label('errors.validation'))).not.toBeInTheDocument()
  })
})
