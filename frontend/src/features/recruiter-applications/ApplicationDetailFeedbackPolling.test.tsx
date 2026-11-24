import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import type { ApiComponents as components } from '../../lib/api/pendingContract'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate } from '../i18n/i18n'
import { ApplicationDetailPage } from './ApplicationDetailPage'

/**
 * El sondeo del análisis (D-FE-37) no pisa el editor de F6 (T-FE-132, D-FE-62,
 * D-FE-67): un borrador generado sin F1 convive con el análisis `running`.
 */

type AppSchemas = components['schemas']

const APPLICATION_ID = '20000000-0000-4000-8000-000000000132'
const DETAIL_PATH = `/v1/recruiter/applications/${APPLICATION_ID}`
const TOKEN = 'feedback-polling-token'
const DRAFT = 'Borrador sin datos de F1'

type Call = { url: string; method: string }
const calls: Call[] = []
/** Respuestas pendientes: el test decide cuándo y con qué se resuelven. */
let deferred: { call: Call; resolve: (response: Response) => void }[] = []
let deferMode: 'immediate' | 'manual' = 'immediate'
let candidateName = 'Nora Sondeo'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function detailWire(text = DRAFT, name = candidateName): AppSchemas['ApplicationDetail'] {
  return {
    id: APPLICATION_ID,
    job_opening: { id: '10000000-0000-4000-8000-000000000002', title: 'Data analyst', status: 'published' },
    candidate_name: name,
    candidate_email: 'nora@example.com',
    github_username: 'nora-dev',
    repo_analysis_consent: true,
    preferred_language: 'es',
    stage: 'rejected',
    declared_skills: [],
    rejection_reasons: ['other'],
    rejection_internal_note: null,
    created_at: '2026-11-20T10:00:00Z',
    updated_at: '2026-11-24T10:00:00Z',
    analysis_status: 'running',
    analysis_error: null,
    analysis_finished_at: null,
    verified_profile: {
      account: { username: 'nora-dev', ownership_status: 'not_verified', ownership_verified_at: null },
      detected_skills: [],
      declared_only_skills: [],
    },
    fit_score: null,
    covers_all_required_skills: null,
    fit: null,
    feedback_overdue: false,
    feedback: {
      text,
      source: 'llm',
      fallback_reason: null,
      generated_without_analysis: true,
      learning_path_shortened: false,
      generated_at: '2026-11-24T10:00:00Z',
      edited: text !== DRAFT,
      published_at: null,
    },
  }
}

async function flush(ms = 0) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms)
  })
}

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
  render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath={`/panel/applications/${APPLICATION_ID}`}>
        <AuthContext.Provider value={AUTH}>
          <ApplicationDetailPage />
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
  await flush()
}

const detailGets = () => calls.filter((call) => call.url.endsWith(DETAIL_PATH) && call.method === 'GET')
const editor = () => screen.getByRole('textbox', { name: translate('es', 'feedback.editorLabel') })

beforeEach(() => {
  vi.useFakeTimers()
  calls.length = 0
  deferred = []
  deferMode = 'immediate'
  candidateName = 'Nora Sondeo'
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const call = { url: String(input), method: init?.method ?? 'GET' }
      calls.push(call)
      if (deferMode === 'manual') {
        return new Promise<Response>((resolve) => deferred.push({ call, resolve }))
      }
      if (call.url.endsWith(DETAIL_PATH) && call.method === 'GET') {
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

describe('el sondeo no pisa el editor (T-FE-132, D-FE-62)', () => {
  it('RF-F6-04.1 con el análisis running, lo escrito sigue en el <textarea> tras dos sondeos', async () => {
    await renderDetail()
    expect(editor()).toHaveValue(DRAFT)
    expect(screen.getByText(translate('es', 'feedback.notices.withoutAnalysis'))).toBeInTheDocument()

    fireEvent.change(editor(), { target: { value: 'Lo que estoy escribiendo' } })
    await flush(5_000)
    await flush(5_000)

    expect(detailGets()).toHaveLength(3)
    expect(editor()).toHaveValue('Lo que estoy escribiendo')
  })

  it('RF-F6-02.22 un sondeo que llega mientras hay una petición de F6 en vuelo no sustituye el detalle', async () => {
    await renderDetail()
    fireEvent.change(editor(), { target: { value: 'Texto que guardo' } })

    // Empieza un sondeo y, antes de que responda, el reclutador pulsa Guardar.
    deferMode = 'manual'
    await flush(5_000)
    expect(deferred.map(({ call }) => call.method)).toEqual(['GET'])
    fireEvent.click(screen.getByRole('button', { name: translate('es', 'feedback.actions.save') }))
    await flush()
    expect(deferred.map(({ call }) => call.method)).toEqual(['GET', 'PUT'])

    // El sondeo responde primero, con datos que no deben pintarse.
    const [poll, save] = deferred
    poll!.resolve(jsonResponse(detailWire('TEXTO DEL SONDEO', 'Nombre del sondeo')))
    await flush()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Nora Sondeo')
    expect(editor()).toHaveValue('Texto que guardo')

    // Mientras la petición sigue en vuelo, no se lanza otro sondeo.
    await flush(5_000)
    expect(deferred).toHaveLength(2)

    save!.resolve(jsonResponse(detailWire('Texto que guardo')))
    await flush()
    expect(editor()).toHaveValue('Texto que guardo')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Nora Sondeo')
    expect(screen.getByText(translate('es', 'feedback.saved'))).toBeInTheDocument()
  })
})
