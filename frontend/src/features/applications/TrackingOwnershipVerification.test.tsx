import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import type { components } from '../../lib/api/applications.mock.gen'
import { server } from '../../test/msw/server'
import { addMockApplication, MOCK_APPLICATIONS } from '../../test/msw/state'
import { translate, type TranslationKey } from '../i18n/i18n'
import {
  candidateProfileWire,
  TRACKING_TEST_CODE,
  TRACKING_TEST_TOKEN,
  trackingWire,
  verificationWire,
} from './trackingTestFixtures'

type AppSchemas = components['schemas']

const TRACKING_URL = `${API_URL}/v1/applications/tracking`
const VERIFY_URL = `${API_URL}/v1/applications/tracking/ownership-verification`
const text = (key: TranslationKey) => translate('es', key)

function respondTracking(body: AppSchemas['ApplicationTracking'] = trackingWire()) {
  server.use(http.get(TRACKING_URL, () => HttpResponse.json(body)))
}

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

const verifyButton = () =>
  screen.getByRole('button', { name: text('ownershipVerification.tracking.verify') })

function accountRow(providerLabel: string): HTMLElement {
  const row = screen.getByText(providerLabel).closest('li')
  if (!row) throw new Error(`Sin fila para ${providerLabel}`)
  return row
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('bloque de verificación (T-FE-45, CA-F1-06-01, CA-F1-06-09, CA-F1-06-11)', () => {
  it('muestra el código, los tres avisos y el estado de cada cuenta', async () => {
    respondTracking()
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

    expect(await screen.findByTestId('ownership-code')).toHaveTextContent(TRACKING_TEST_CODE)
    expect(screen.getByText(text('ownershipVerification.tracking.codeOnlyThisApplication'))).toBeInTheDocument()
    expect(screen.getByText(text('ownershipVerification.tracking.bioDelay'))).toBeInTheDocument()
    expect(screen.getByText(text('ownershipVerification.tracking.codeRemovable'))).toBeInTheDocument()
    expect(within(accountRow('GitHub')).getByText(text('ownershipVerification.status.notVerified'))).toBeInTheDocument()
    expect(verifyButton()).toBeEnabled()
  })

  it('verificar envía X-Tracking-Token sin sesión y actualiza las cuentas sin recargar', async () => {
    const gets: (string | null)[] = []
    const posts: { token: string | null; authorization: string | null }[] = []
    server.use(
      http.get(TRACKING_URL, ({ request }) => {
        gets.push(request.headers.get('X-Tracking-Token'))
        return HttpResponse.json(trackingWire())
      }),
      http.post(VERIFY_URL, ({ request }) => {
        posts.push({
          token: request.headers.get('X-Tracking-Token'),
          authorization: request.headers.get('Authorization'),
        })
        return HttpResponse.json(
          verificationWire([{ provider: 'github', result: 'verified' }], {
            verified_profile: candidateProfileWire({
              accounts: [{ provider: 'github', ownership_status: 'verified' }],
            }),
          }),
        )
      }),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)
    const user = userEvent.setup()

    await screen.findByTestId('ownership-code')
    await user.click(verifyButton())

    expect(await screen.findByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()
    expect(posts).toEqual([{ token: TRACKING_TEST_TOKEN, authorization: null }])
    // La respuesta actualiza en el sitio: no hay un segundo GET ni recarga.
    expect(gets).toEqual([TRACKING_TEST_TOKEN])
    expect(screen.getByText(text('ownershipVerification.check.verified'))).toBeInTheDocument()
  })
})

describe('resultados parciales por cuenta (T-FE-46, CA-F1-06-03, CA-F1-06-05)', () => {
  it('verified en GitHub y code_not_found en GitLab: cada mensaje junto a su cuenta', async () => {
    respondTracking(
      trackingWire({
        verified_profile: candidateProfileWire({
          accounts: [
            { provider: 'github', ownership_status: 'not_verified' },
            { provider: 'gitlab', ownership_status: 'not_verified' },
          ],
        }),
      }),
    )
    server.use(
      http.post(VERIFY_URL, () =>
        HttpResponse.json(
          verificationWire(
            [
              { provider: 'github', result: 'verified' },
              { provider: 'gitlab', result: 'code_not_found' },
            ],
            {
              verified_profile: candidateProfileWire({
                accounts: [
                  { provider: 'github', ownership_status: 'verified' },
                  { provider: 'gitlab', ownership_status: 'not_verified' },
                ],
              }),
            },
          ),
        ),
      ),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)
    const user = userEvent.setup()

    await screen.findByTestId('ownership-code')
    await user.click(verifyButton())

    await screen.findByText(text('ownershipVerification.check.verified'))
    const github = within(accountRow('GitHub'))
    expect(github.getByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()
    expect(github.getByText(text('ownershipVerification.check.verified'))).toBeInTheDocument()
    const gitlab = within(accountRow('GitLab'))
    expect(gitlab.getByText(text('ownershipVerification.status.notVerified'))).toBeInTheDocument()
    expect(gitlab.getByText(text('ownershipVerification.check.code_not_found'))).toBeInTheDocument()
  })

  it('con todas verificadas, verificar seis veces no llama al proveedor ni da 429', async () => {
    addMockApplication({
      ...MOCK_APPLICATIONS[0],
      id: '20000000-0000-4000-8000-0000000000f1',
      trackingToken: 'all-verified-token',
      githubUsername: 'verified-dev',
      gitlabUsername: null,
      analysisStatus: 'completed',
      verifiedProfile: {
        accounts: [
          {
            provider: 'github',
            username: 'verified-dev',
            ownershipStatus: 'verified',
            ownershipVerifiedAt: '2026-11-20T10:00:00Z',
          },
        ],
        detectedSkills: [],
        declaredOnlySkills: [],
      },
    })
    let posts = 0
    server.use(
      http.post(VERIFY_URL, () => {
        posts += 1
        // Sin respuesta: sigue al handler del mock, que decide según el estado.
      }),
    )
    renderAt('/tracking#all-verified-token')
    const user = userEvent.setup()

    await screen.findByTestId('ownership-code')
    for (let attempt = 0; attempt < 6; attempt += 1) {
      await user.click(verifyButton())
      await waitFor(() => expect(verifyButton()).toBeEnabled())
    }

    expect(posts).toBe(6)
    expect(screen.queryByText(text('errors.tooManyOwnershipChecks'))).not.toBeInTheDocument()
    expect(screen.queryByText(text('ownershipVerification.check.code_not_found'))).not.toBeInTheDocument()
    expect(screen.getByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()
  })
})

describe('límites y errores de la verificación (T-FE-47, CA-F1-06-06, RF-B-08)', () => {
  it('429 muestra la espera de 10 minutos y deshabilita el botón sin reintentos', async () => {
    let posts = 0
    respondTracking()
    server.use(
      http.post(VERIFY_URL, () => {
        posts += 1
        return HttpResponse.json(
          { code: 'too_many_ownership_checks', message: 'texto interno' },
          { status: 429 },
        )
      }),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)
    const user = userEvent.setup()

    await screen.findByTestId('ownership-code')
    await user.click(verifyButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(text('errors.tooManyOwnershipChecks'))
    expect(screen.queryByText('texto interno')).not.toBeInTheDocument()
    const disabled = screen.getByRole('button', { name: text('ownershipVerification.tracking.verify') })
    expect(disabled).toBeDisabled()

    await user.click(disabled)
    expect(posts).toBe(1)
  })

  it('503 ofrece reintento manual y el segundo intento verifica', async () => {
    let posts = 0
    respondTracking()
    server.use(
      http.post(VERIFY_URL, () => {
        posts += 1
        return posts === 1
          ? HttpResponse.json({ code: 'code_host_unavailable', message: 'caído' }, { status: 503 })
          : HttpResponse.json(
              verificationWire([{ provider: 'github', result: 'verified' }], {
                verified_profile: candidateProfileWire({
                  accounts: [{ provider: 'github', ownership_status: 'verified' }],
                }),
              }),
            )
      }),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)
    const user = userEvent.setup()

    await screen.findByTestId('ownership-code')
    await user.click(verifyButton())

    expect(await screen.findByRole('alert')).toHaveTextContent(text('errors.codeHostUnavailable'))
    expect(verifyButton()).toBeEnabled()

    await user.click(verifyButton())

    expect(await screen.findByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()
    expect(posts).toBe(2)
  })

  it('404 muestra enlace no válido sin botón de reintento', async () => {
    respondTracking()
    server.use(
      http.post(VERIFY_URL, () =>
        HttpResponse.json({ code: 'application_not_found', message: 'no existe' }, { status: 404 }),
      ),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)
    const user = userEvent.setup()

    await screen.findByTestId('ownership-code')
    await user.click(verifyButton())

    expect(
      await screen.findByRole('heading', { level: 1, name: text('tracking.invalidLinkTitle') }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: text('common.retry') })).not.toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: text('ownershipVerification.tracking.verify') }),
    ).not.toBeInTheDocument()
  })
})
