import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { components } from '../../lib/api/applications.mock.gen'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate } from '../i18n/i18n'
import { TrackingPage } from './TrackingPage'
import { emptyProfileWire, TRACKING_TEST_TOKEN, trackingWire } from './trackingTestFixtures'

type AppSchemas = components['schemas']

const TRACKING_PATH = '/applications/tracking'
const VERIFY_PATH = '/applications/tracking/ownership-verification'

let analysisStatus: AppSchemas['AnalysisStatus'] = 'pending'
const calls: { url: string; method: string }[] = []

function trackingCalls() {
  return calls.filter((call) => call.url.includes(TRACKING_PATH) && call.method === 'GET')
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function bodyForStatus(): AppSchemas['ApplicationTracking'] {
  return analysisStatus === 'completed'
    ? trackingWire()
    : trackingWire({
        analysis_status: analysisStatus,
        verified_profile: {
          ...emptyProfileWire(),
          accounts: [{ provider: 'github', ownership_status: 'not_verified' }],
        },
      })
}

async function renderTracking() {
  const view = render(
    <I18nProvider initialLocale="es">
      <TrackingPage />
    </I18nProvider>,
  )
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0)
  })
  return view
}

beforeEach(() => {
  vi.useFakeTimers()
  analysisStatus = 'pending'
  calls.length = 0
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const method = init?.method ?? 'GET'
      calls.push({ url, method })
      if (url.includes(TRACKING_PATH) && method === 'GET') {
        return Promise.resolve(jsonResponse(bodyForStatus()))
      }
      return Promise.resolve(jsonResponse({ code: 'authentication_required', message: '' }, 401))
    }),
  )
  window.history.replaceState({}, '', `/tracking#${TRACKING_TEST_TOKEN}`)
})

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  window.history.replaceState({}, '', '/')
})

describe('sondeo del análisis en el seguimiento (T-FE-48, CA-F1-04-07)', () => {
  it('pide cada 5 s en pending, ninguna tras completed, y nunca sondea la verificación', async () => {
    await renderTracking()
    expect(screen.getByText(translate('es', 'analysis.status.pending'))).toBeInTheDocument()
    expect(trackingCalls()).toHaveLength(1)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000)
    })
    expect(trackingCalls()).toHaveLength(2)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000)
    })
    expect(trackingCalls()).toHaveLength(3)

    analysisStatus = 'completed'
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5_000)
    })
    expect(screen.getByText(translate('es', 'analysis.status.completed'))).toBeInTheDocument()
    const callsAtCompleted = trackingCalls().length

    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000)
    })
    expect(trackingCalls()).toHaveLength(callsAtCompleted)
    expect(calls.filter((call) => call.url.includes(VERIFY_PATH))).toHaveLength(0)
  })

  it('a los 2 minutos deja de sondear y ofrece recargar; recargar pide una vez', async () => {
    await renderTracking()

    // En tramos de 5 s: un único avance asíncrono de 120 s se cuelga con el intervalo.
    for (let elapsed = 0; elapsed < 120_000; elapsed += 5_000) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_000)
      })
    }
    expect(screen.getByText(translate('es', 'analysis.polling.timedOut'))).toBeInTheDocument()
    const callsAtTimeout = trackingCalls().length

    await act(async () => {
      await vi.advanceTimersByTimeAsync(15_000)
    })
    expect(trackingCalls()).toHaveLength(callsAtTimeout)

    // fireEvent en lugar de user-event: sus esperas se cuelgan con relojes falsos.
    fireEvent.click(screen.getByRole('button', { name: translate('es', 'analysis.polling.reload') }))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })

    expect(trackingCalls()).toHaveLength(callsAtTimeout + 1)
    expect(calls.filter((call) => call.url.includes(VERIFY_PATH))).toHaveLength(0)
  })

  it('con completed no hay sondeo', async () => {
    analysisStatus = 'completed'
    await renderTracking()
    expect(screen.getByText(translate('es', 'analysis.status.completed'))).toBeInTheDocument()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(30_000)
    })
    expect(trackingCalls()).toHaveLength(1)
  })
})
