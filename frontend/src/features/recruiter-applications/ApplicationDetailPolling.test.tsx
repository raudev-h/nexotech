import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import type { components } from '../../lib/api/applications.mock.gen'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate } from '../i18n/i18n'
import { ApplicationDetailPage } from './ApplicationDetailPage'

type AppSchemas = components['schemas']

const APPLICATION_ID = '20000000-0000-4000-8000-000000000054'
const DETAIL_PATH = `/v1/recruiter/applications/${APPLICATION_ID}`
const OWNERSHIP_PATH = 'ownership-verification'
const TOKEN = 'polling-session-token'

let analysisStatus: AppSchemas['AnalysisStatus'] = 'running'
const calls: { url: string; method: string }[] = []

function detailCalls() {
  return calls.filter((call) => call.url.endsWith(DETAIL_PATH) && call.method === 'GET')
}

function ownershipCalls() {
  return calls.filter((call) => call.url.includes(OWNERSHIP_PATH))
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

/** Detalle con la forma del contrato simulado; solo cambia el estado del análisis. */
function detailWire(): AppSchemas['ApplicationDetail'] {
  const completed = analysisStatus === 'completed'
  return {
    id: APPLICATION_ID,
    job_opening: { id: '10000000-0000-4000-8000-000000000002', title: 'Data analyst', status: 'published' },
    candidate_name: 'Nora Polling',
    candidate_email: 'nora@example.com',
    github_username: 'nora-dev',
    gitlab_username: null,
    repo_analysis_consent: true,
    preferred_language: 'es',
    stage: 'received',
    declared_skills: [],
    rejection_reasons: [],
    rejection_internal_note: null,
    created_at: '2026-11-20T10:00:00Z',
    updated_at: '2026-11-20T10:00:00Z',
    analysis_status: analysisStatus,
    analysis_error: null,
    analysis_finished_at: completed ? '2026-11-20T10:01:00Z' : null,
    verified_profile: {
      accounts: [
        { provider: 'github', username: 'nora-dev', ownership_status: 'not_verified', ownership_verified_at: null },
      ],
      detected_skills: [],
      declared_only_skills: [],
    },
    fit_score: null,
    covers_all_required_skills: null,
    fit: null,
  } as AppSchemas['ApplicationDetail']
}

async function flush(ms = 0) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms)
  })
}

/** Sesión ya autenticada: sin restaurarla contra la API, que aquí está simulada a mano. */
const AUTH: AuthContextValue = {
  status: 'authenticated',
  session: {
    token: TOKEN,
    expiresAt: '2099-01-01T00:00:00Z',
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: 'recruiter@nexotech.dev' },
  },
  login: () => Promise.reject(new Error('no usado')),
  logout: () => Promise.resolve(),
  notice: null,
}

async function renderDetail() {
  const view = render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath={`/panel/applications/${APPLICATION_ID}`}>
        <AuthContext.Provider value={AUTH}>
          <ApplicationDetailPage />
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
  await flush()
  return view
}

beforeEach(() => {
  vi.useFakeTimers()
  analysisStatus = 'running'
  calls.length = 0
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const method = init?.method ?? 'GET'
      calls.push({ url, method })
      if (url.endsWith(DETAIL_PATH) && method === 'GET') {
        return Promise.resolve(jsonResponse(detailWire()))
      }
      return Promise.resolve(jsonResponse({ code: 'service_unavailable', message: '' }, 503))
    }),
  )
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('sondeo del análisis en el detalle del panel (T-FE-54, CA-F1-04-07, D-FE-38)', () => {
  it('con running pide cada 5 s y para al completarse, sin verificar propiedad', async () => {
    await renderDetail()
    expect(screen.getByText(translate('es', 'analysis.status.running'))).toBeInTheDocument()
    expect(detailCalls()).toHaveLength(1)

    await flush(5_000)
    expect(detailCalls()).toHaveLength(2)
    await flush(5_000)
    expect(detailCalls()).toHaveLength(3)

    analysisStatus = 'completed'
    await flush(5_000)
    expect(screen.getByText(translate('es', 'analysis.status.completed'))).toBeInTheDocument()
    const callsAtCompleted = detailCalls().length

    await flush(20_000)
    expect(detailCalls()).toHaveLength(callsAtCompleted)
    expect(ownershipCalls()).toHaveLength(0)
  })

  it('con pending también sondea', async () => {
    analysisStatus = 'pending'
    await renderDetail()
    await flush(5_000)
    expect(detailCalls()).toHaveLength(2)
  })

  it.each(['completed', 'failed', 'not_applicable'] as const)('con %s no sondea', async (status) => {
    analysisStatus = status
    await renderDetail()
    await flush(30_000)
    expect(detailCalls()).toHaveLength(1)
  })

  it('a los 2 minutos deja de sondear y ofrece recargar; recargar pide una vez y sin pasar por carga', async () => {
    await renderDetail()

    // En tramos de 5 s: un único avance asíncrono de 120 s se cuelga con el intervalo.
    for (let elapsed = 0; elapsed < 120_000; elapsed += 5_000) {
      await flush(5_000)
    }
    expect(screen.getByText(translate('es', 'analysis.polling.timedOut'))).toBeInTheDocument()
    const callsAtTimeout = detailCalls().length
    expect(callsAtTimeout).toBeLessThanOrEqual(25)

    await flush(20_000)
    expect(detailCalls()).toHaveLength(callsAtTimeout)

    const heading = screen.getByRole('heading', { level: 1 })
    // fireEvent en lugar de user-event: sus esperas se cuelgan con relojes falsos.
    fireEvent.click(screen.getByRole('button', { name: translate('es', 'analysis.polling.reload') }))
    await flush()

    expect(detailCalls()).toHaveLength(callsAtTimeout + 1)
    expect(heading).toBeInTheDocument()
    expect(ownershipCalls()).toHaveLength(0)
  })
})
