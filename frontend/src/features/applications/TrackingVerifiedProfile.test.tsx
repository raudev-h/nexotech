import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import type { components } from '../../lib/api/applications.mock.gen'
import { server } from '../../test/msw/server'
import { translate, type TranslationKey } from '../i18n/i18n'
import {
  candidateProfileWire,
  emptyProfileWire,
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

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('seguimiento: estado del análisis y perfil (T-FE-44, CA-F1-04-02, CA-F1-04-05)', () => {
  it.each(['pending', 'running'] as const)(
    'con %s muestra el estado en lugar de un perfil vacío',
    async (status) => {
      respondTracking(
        trackingWire({
          analysis_status: status,
          verified_profile: { ...emptyProfileWire(), accounts: [{ provider: 'github', ownership_status: 'not_verified' }] },
        }),
      )
      renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

      expect(await screen.findByText(text(`analysis.status.${status}`))).toBeInTheDocument()
      expect(
        screen.queryByRole('heading', { name: text('verifiedProfile.detectedSkillsTitle') }),
      ).not.toBeInTheDocument()
      expect(screen.queryByText('Python')).not.toBeInTheDocument()
    },
  )

  it('con failed muestra el estado y su motivo, no el perfil', async () => {
    respondTracking(
      trackingWire({
        analysis_status: 'failed',
        analysis_error: 'no_public_repos',
        verified_profile: emptyProfileWire(),
      }),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

    expect(await screen.findByText(text('analysis.status.failed'))).toBeInTheDocument()
    expect(screen.getByText(text('analysis.error.no_public_repos'))).toBeInTheDocument()
    expect(screen.queryByText('Python')).not.toBeInTheDocument()
  })

  it('con completed muestra el perfil del candidato agrupado y las declaradas aparte', async () => {
    respondTracking()
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

    expect(await screen.findByText('Python')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: text('skills.category.language') })).toBeInTheDocument()
    expect(screen.getByText(text('verifiedProfile.evidenceLevel.strong'))).toBeInTheDocument()
    expect(screen.getByText(text('verifiedProfile.evidenceLevel.weak'))).toBeInTheDocument()
    expect(screen.getByText(text('verifiedProfile.dependsOnUnverified'))).toBeInTheDocument()

    const declared = screen
      .getByRole('heading', { name: text('verifiedProfile.declaredOnlyTitle') })
      .closest('section')
    expect(within(declared as HTMLElement).getByText('Docker')).toBeInTheDocument()
    expect(
      within(declared as HTMLElement).getByText(text('verifiedProfile.declaredOnlyLabel')),
    ).toBeInTheDocument()
  })

  it('aunque MSW devuelva el cuerpo del panel, no se pintan usuarios, repos, enlaces ni fechas (CA-F1-04-04)', async () => {
    const panelProfile: AppSchemas['VerifiedProfileRecruiter'] = {
      accounts: [
        {
          provider: 'github',
          username: 'laura-dev',
          ownership_status: 'verified',
          ownership_verified_at: '2026-11-22T10:00:00Z',
        },
      ],
      detected_skills: [
        {
          skill: { slug: 'python', name: 'Python', category: 'language' },
          evidence_level: 'strong',
          verified_evidence_level: 'strong',
          repository_count: 3,
          last_activity_at: '2026-10-02T12:00:00Z',
          evidence: [
            {
              provider: 'github',
              repository_full_name: 'laura-dev/api',
              repository_url: 'https://github.com/laura-dev/api',
              file_path: 'pyproject.toml',
              evidence_url: 'https://github.com/laura-dev/api/blob/main/pyproject.toml',
            },
          ],
        },
      ],
      declared_only_skills: [],
    }
    respondTracking(
      trackingWire({
        verified_profile: panelProfile as unknown as AppSchemas['VerifiedProfileCandidate'],
      }),
    )
    const { container } = renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

    expect(await screen.findByText('Python')).toBeInTheDocument()
    const body = container.textContent ?? ''
    expect(body).not.toContain('laura-dev')
    expect(body).not.toContain('github.com')
    expect(body).not.toContain('2026-11-22')
    // Solo el seguimiento: la cabecera de la app tiene enlaces propios.
    const tracking = container.querySelector('[data-route="tracking"]') as HTMLElement
    expect(within(tracking).queryAllByRole('link')).toHaveLength(0)
  })

  it('un verified_profile vacío no rompe: se ve el estado y la página sigue', async () => {
    respondTracking(
      trackingWire({
        analysis_status: 'not_applicable',
        ownership_challenge_code: null,
        verified_profile: emptyProfileWire(),
      }),
    )
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

    expect(await screen.findByText(text('analysis.status.not_applicable'))).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: text('tracking.title') })).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: text('ownershipVerification.tracking.title') }),
    ).not.toBeInTheDocument()
  })
})

describe('seguimiento: nivel con cuentas verificadas (T-FE-49, CA-F1-03-04, CA-F1-04-08)', () => {
  it('tras verificar, un nuevo GET pinta el nivel devuelto y quita la marca si ya coincide', async () => {
    const gets: (string | null)[] = []
    server.use(
      http.get(TRACKING_URL, ({ request }) => {
        gets.push(request.headers.get('X-Tracking-Token'))
        return HttpResponse.json(trackingWire())
      }),
    )
    const { unmount } = renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)
    const user = userEvent.setup()

    expect(await screen.findByText('Python')).toBeInTheDocument()
    expect(screen.getByText(text('verifiedProfile.dependsOnUnverified'))).toBeInTheDocument()

    server.use(
      http.post(VERIFY_URL, () =>
        HttpResponse.json(
          verificationWire([{ provider: 'github', result: 'verified' }], {
            verified_profile: candidateProfileWire({
              accounts: [{ provider: 'github', ownership_status: 'verified' }],
            }),
          }),
        ),
      ),
    )
    await user.click(screen.getByRole('button', { name: text('ownershipVerification.tracking.verify') }))
    expect(await screen.findByText(text('ownershipVerification.status.verified'))).toBeInTheDocument()

    // El fixture cambia tras la verificación: el nivel verificado ya coincide.
    server.use(
      http.get(TRACKING_URL, ({ request }) => {
        gets.push(request.headers.get('X-Tracking-Token'))
        return HttpResponse.json(
          trackingWire({
            verified_profile: candidateProfileWire({
              accounts: [{ provider: 'github', ownership_status: 'verified' }],
              detected_skills: [
                {
                  skill: { slug: 'python', name: 'Python', category: 'language' },
                  evidence_level: 'strong',
                  verified_evidence_level: 'strong',
                  repository_count: 3,
                  last_activity_at: '2026-10-02T12:00:00Z',
                },
              ],
            }),
          }),
        )
      }),
    )
    unmount()
    renderAt(`/tracking#${TRACKING_TEST_TOKEN}`)

    expect(await screen.findByText('Python')).toBeInTheDocument()
    expect(screen.queryByText(text('verifiedProfile.dependsOnUnverified'))).not.toBeInTheDocument()
    const pythonCard = screen.getByText('Python').closest('li') as HTMLElement
    expect(within(pythonCard).getAllByText(text('verifiedProfile.evidenceLevel.strong'))).toHaveLength(2)
    expect(gets).toEqual([TRACKING_TEST_TOKEN, TRACKING_TEST_TOKEN])
  })
})
