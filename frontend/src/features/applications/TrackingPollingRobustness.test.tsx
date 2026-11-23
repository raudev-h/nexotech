import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { components } from '../../lib/api/applications.mock.gen'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import { TrackingPage } from './TrackingPage'
import {
  emptyProfileWire,
  TRACKING_TEST_TOKEN,
  trackingWire,
  verificationWire,
} from './trackingTestFixtures'

type AppSchemas = components['schemas']

const TRACKING_PATH = '/applications/tracking'
const VERIFY_PATH = '/applications/tracking/ownership-verification'
const text = (key: TranslationKey) => translate('es', key)

type Responder = () => Promise<Response>

/** Respuestas del GET en orden; cuando se agotan, se repite `defaultTracking`. */
let trackingQueue: Responder[] = []
let verifyResponder: Responder
const calls: { url: string; method: string }[] = []

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function pendingTracking(ownership: AppSchemas['OwnershipStatus'] = 'not_verified') {
  return trackingWire({
    analysis_status: 'pending',
    verified_profile: {
      ...emptyProfileWire(),
      accounts: [{ provider: 'github', ownership_status: ownership }],
    },
  })
}

const defaultTracking: Responder = () => Promise.resolve(jsonResponse(pendingTracking()))

function trackingCalls() {
  return calls.filter((call) => call.url.includes(TRACKING_PATH) && call.method === 'GET')
}

async function flush(ms = 0) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms)
  })
}

async function renderTracking() {
  render(
    <I18nProvider initialLocale="es">
      <TrackingPage />
    </I18nProvider>,
  )
  await flush()
}

function githubRow() {
  const row = screen.getByText(text('verifiedProfile.provider.github')).closest('li')
  if (!row) throw new Error('Sin fila de GitHub')
  return within(row)
}

const verifyButton = () =>
  screen.getByRole('button', { name: text('ownershipVerification.tracking.verify') })

beforeEach(() => {
  vi.useFakeTimers()
  trackingQueue = []
  calls.length = 0
  verifyResponder = () => Promise.resolve(jsonResponse({ code: 'service_unavailable', message: '' }, 503))
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const method = init?.method ?? 'GET'
      calls.push({ url, method })
      if (url.includes(VERIFY_PATH) && method === 'POST') return verifyResponder()
      if (url.includes(TRACKING_PATH) && method === 'GET') return (trackingQueue.shift() ?? defaultTracking)()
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

describe('el sondeo no tumba el seguimiento (revisión fase 3, punto 2)', () => {
  it('un 503 en un tick se ignora: se sigue viendo el seguimiento y el siguiente tick lo actualiza', async () => {
    trackingQueue = [
      defaultTracking,
      () => Promise.resolve(jsonResponse({ code: 'service_unavailable', message: '' }, 503)),
      () => Promise.resolve(jsonResponse(trackingWire())),
    ]
    await renderTracking()
    expect(screen.getByText(text('analysis.status.pending'))).toBeInTheDocument()

    await flush(5_000)
    expect(trackingCalls()).toHaveLength(2)
    expect(screen.getByRole('heading', { level: 1, name: text('tracking.title') })).toBeInTheDocument()
    expect(screen.getByText(text('analysis.status.pending'))).toBeInTheDocument()
    expect(screen.queryByText(text('common.errorTitle'))).not.toBeInTheDocument()

    await flush(5_000)
    expect(trackingCalls()).toHaveLength(3)
    expect(screen.getByText(text('analysis.status.completed'))).toBeInTheDocument()
  })

  it('un fallo de red en un tick también se ignora', async () => {
    trackingQueue = [defaultTracking, () => Promise.reject(new TypeError('Failed to fetch'))]
    await renderTracking()

    await flush(5_000)
    expect(screen.getByText(text('analysis.status.pending'))).toBeInTheDocument()
    expect(screen.queryByText(text('common.errorTitle'))).not.toBeInTheDocument()

    await flush(5_000)
    expect(trackingCalls()).toHaveLength(3)
  })

  it('un 404 durante el sondeo sí muestra enlace no válido', async () => {
    trackingQueue = [
      defaultTracking,
      () => Promise.resolve(jsonResponse({ code: 'application_not_found', message: '' }, 404)),
    ]
    await renderTracking()

    await flush(5_000)
    expect(screen.getByRole('heading', { level: 1, name: text('tracking.invalidLinkTitle') })).toBeInTheDocument()
  })
})

describe('una respuesta de sondeo antigua no pisa la verificación (revisión fase 3, punto 3)', () => {
  it('el GET que salió antes de verificar y llega después se descarta', async () => {
    let releaseStale: () => void = () => {}
    trackingQueue = [
      defaultTracking,
      () =>
        new Promise<Response>((resolve) => {
          releaseStale = () => resolve(jsonResponse(pendingTracking('not_verified')))
        }),
    ]
    verifyResponder = () =>
      Promise.resolve(
        jsonResponse(
          verificationWire([{ provider: 'github', result: 'verified' }], {
            analysis_status: 'pending',
            verified_profile: {
              ...emptyProfileWire(),
              accounts: [{ provider: 'github', ownership_status: 'verified' }],
            },
          }),
        ),
      )
    await renderTracking()

    // Sale el sondeo y se queda en vuelo.
    await flush(5_000)
    expect(trackingCalls()).toHaveLength(2)

    fireEvent.click(verifyButton())
    await flush()
    expect(githubRow().getByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()

    releaseStale()
    await flush()
    expect(githubRow().getByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()
    expect(githubRow().queryByText(text('ownershipVerification.status.notVerified'))).not.toBeInTheDocument()
  })
})

describe('«Volver a cargar» no levanta el bloqueo del 429 (revisión fase 3, punto 4)', () => {
  it('tras el 429 y el fin del sondeo, recargar mantiene el botón deshabilitado y el aviso', async () => {
    verifyResponder = () =>
      Promise.resolve(jsonResponse({ code: 'too_many_ownership_checks', message: '' }, 429))
    await renderTracking()

    fireEvent.click(verifyButton())
    await flush()
    expect(verifyButton()).toBeDisabled()

    // En tramos de 5 s: un único avance asíncrono de 120 s se cuelga con el intervalo.
    for (let elapsed = 0; elapsed < 120_000; elapsed += 5_000) {
      await flush(5_000)
    }
    const callsAtTimeout = trackingCalls().length
    fireEvent.click(screen.getByRole('button', { name: text('analysis.polling.reload') }))
    await flush()

    expect(trackingCalls()).toHaveLength(callsAtTimeout + 1)
    expect(verifyButton()).toBeDisabled()
    expect(screen.getByRole('alert')).toHaveTextContent(text('errors.tooManyOwnershipChecks'))
    expect(calls.filter((call) => call.url.includes(VERIFY_PATH))).toHaveLength(1)
  })
})
