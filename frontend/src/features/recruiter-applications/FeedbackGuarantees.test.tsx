import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  getMockApplication,
  MOCK_APPLICATIONS,
  MOCK_CREDENTIALS,
  MOCK_FEEDBACK_DRAFT_TEXT,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_RECRUITER_ID,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { translate, type TranslationKey } from '../i18n/i18n'

/**
 * Garantías de F6 (fase 6):
 * - T-FE-135 (CA-F6-05-04, constitución IV): la interfaz nunca publica,
 *   guarda ni genera por sí sola, aunque pase el sondeo del análisis.
 * - T-FE-136 (CA-F6-04-11): un `401` en las rutas de F6 lleva al login con la
 *   vuelta al detalle, y cualquier reclutador ve y usa los mismos botones.
 */

const label = (key: TranslationKey) => translate('es', key)
const IVAN = MOCK_APPLICATIONS[3] // rejected, borrador sin publicar, pendiente
const DETAIL_PATH = `/panel/applications/${IVAN.id}`
const RECRUITER_APPLICATIONS = `${API_URL}/v1/recruiter/applications`

type Logged = { method: string; path: string }
const cleanups: (() => void)[] = []

afterEach(() => {
  while (cleanups.length > 0) cleanups.pop()?.()
  vi.useRealTimers()
  window.history.replaceState({}, '', '/')
})

function recordRequests() {
  const log: Logged[] = []
  const listener = ({ request }: { request: Request }) => {
    log.push({ method: request.method, path: new URL(request.url).pathname })
  }
  server.events.on('request:start', listener)
  cleanups.push(() => server.events.removeListener('request:start', listener))
  return log
}

const f6Requests = (log: Logged[]) => log.filter((entry) => /\/feedback(\/\w+)?$/.test(entry.path))
const detailGets = (log: Logged[]) =>
  log.filter((entry) => entry.method === 'GET' && entry.path.endsWith(`/recruiter/applications/${IVAN.id}`))

function signIn(recruiter = { id: MOCK_RECRUITER_ID, email: MOCK_CREDENTIALS.email }) {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter,
  })
}

function editor() {
  return screen.getByRole('textbox', { name: label('feedback.editorLabel') })
}

function button(key: TranslationKey) {
  return screen.getByRole('button', { name: label(key) })
}

describe('la interfaz nunca publica sola (T-FE-135, CA-F6-05-04)', () => {
  it('CA-F6-05-04 abrir una pendiente, dejar pasar varios sondeos y volver al listado no pide /publish, PUT …/feedback ni /generate', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    // Análisis aún en curso: el detalle sondea cada 5 s (D-FE-37).
    getMockApplication(IVAN.id)!.analysisStatus = 'running'
    signIn()
    const log = recordRequests()
    window.history.replaceState({}, '', `/panel/jobs/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`)
    render(<App />)
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })

    const link = await screen.findByRole('link', { name: IVAN.candidateName })
    expect(link.closest('tr')).toHaveTextContent(label('feedback.overdueBadge'))
    await user.click(link)
    expect(await screen.findByRole('heading', { level: 1, name: IVAN.candidateName })).toBeVisible()
    expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es)

    const initialGets = detailGets(log).length
    for (let cycle = 0; cycle < 3; cycle += 1) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_000)
      })
    }
    await waitFor(() => expect(detailGets(log).length).toBeGreaterThanOrEqual(initialGets + 3))
    // El sondeo no toca el editor ni publica.
    expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es)

    await user.click(screen.getByRole('link', { name: new RegExp(label('recruiterApplications.backToList')) }))
    expect(await screen.findByRole('link', { name: IVAN.candidateName })).toBeVisible()

    expect(f6Requests(log)).toEqual([])
    expect(log.every((entry) => entry.method === 'GET')).toBe(true)
    // Sigue sin publicar y pendiente.
    expect(getMockApplication(IVAN.id)!.feedback!.publishedAt).toBeNull()
    expect(screen.getByRole('link', { name: IVAN.candidateName }).closest('tr')).toHaveTextContent(
      label('feedback.overdueBadge'),
    )
  })
})

describe('autenticación y cualquier reclutador (T-FE-136, CA-F6-04-11)', () => {
  const unauthorized = () =>
    HttpResponse.json({ code: 'authentication_required', message: 'x' }, { status: 401 })

  it.each([
    {
      route: 'PUT …/feedback',
      handler: http.put(`${RECRUITER_APPLICATIONS}/:id/feedback`, unauthorized),
      act: async () => {
        fireEvent.change(editor(), { target: { value: 'Texto editado' } })
        fireEvent.click(button('feedback.actions.save'))
      },
    },
    {
      route: 'POST …/feedback/generate',
      handler: http.post(`${RECRUITER_APPLICATIONS}/:id/feedback/generate`, unauthorized),
      act: async () => {
        fireEvent.click(button('feedback.actions.regenerate'))
      },
    },
    {
      route: 'POST …/feedback/publish',
      handler: http.post(`${RECRUITER_APPLICATIONS}/:id/feedback/publish`, unauthorized),
      act: async () => {
        fireEvent.click(button('feedback.actions.publish'))
        const dialog = await screen.findByRole('dialog', { name: label('feedback.publishDialog.title') })
        fireEvent.click(within(dialog).getByRole('button', { name: label('feedback.publishDialog.confirm') }))
      },
    },
  ])('CA-F6-04-11 un 401 en $route lleva al login con la vuelta al detalle', async ({ handler, act: run }) => {
    server.use(handler)
    signIn()
    window.history.replaceState({}, '', DETAIL_PATH)
    render(<App />)
    await screen.findByRole('heading', { level: 1, name: IVAN.candidateName })

    await run()

    await waitFor(() => expect(window.location.pathname).toBe('/login'))
    expect(new URLSearchParams(window.location.search).get('returnTo')).toBe(DETAIL_PATH)
    expect(sessionStorage.getItem('nexotech.session')).toBeNull()
    expect(await screen.findByText(label('errors.authenticationRequired'))).toBeInTheDocument()
  })

  it('CA-F6-04-11 un reclutador distinto del que descartó ve y usa los mismos botones', async () => {
    const other = { id: '30000000-0000-4000-8000-000000000999', email: 'otra@nexotech.dev' }
    server.use(
      http.get(`${API_URL}/v1/auth/session`, () =>
        HttpResponse.json({ expires_at: new Date(Date.now() + 60 * 60 * 1000).toISOString(), recruiter: other }),
      ),
    )
    signIn(other)
    const log = recordRequests()
    window.history.replaceState({}, '', DETAIL_PATH)
    render(<App />)
    await screen.findByRole('heading', { level: 1, name: IVAN.candidateName })

    for (const key of ['feedback.actions.save', 'feedback.actions.regenerate', 'feedback.actions.publish'] as const) {
      expect(button(key)).toBeEnabled()
    }

    fireEvent.change(editor(), { target: { value: 'Texto de otra reclutadora' } })
    fireEvent.click(button('feedback.actions.save'))
    expect(await screen.findByText(label('feedback.saved'))).toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(button('feedback.actions.publish'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.publishDialog.title') })
    await user.click(within(dialog).getByRole('button', { name: label('feedback.publishDialog.confirm') }))
    expect(await screen.findByText(label('feedback.publishedReadOnly'))).toBeVisible()

    expect(f6Requests(log).map((entry) => entry.method)).toEqual(['PUT', 'POST'])
    expect(getMockApplication(IVAN.id)!.feedback!.text).toBe('Texto de otra reclutadora')
  })
})
