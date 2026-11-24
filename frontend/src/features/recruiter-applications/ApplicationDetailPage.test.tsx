import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  addMockApplication,
  advanceMockApplication,
  getMockApplication,
  MOCK_APPLICATIONS,
  relaunchMockAnalysis,
  MOCK_CLOSED_JOB_OPENING_ID,
  MOCK_CREDENTIALS,
  MOCK_PUBLISHED_JOB_OPENING_ID,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { formatDate } from '../i18n/format'
import { translate, type TranslationKey } from '../i18n/i18n'

const label = (key: TranslationKey) => translate('es', key)
const DETAIL_URL = `${API_URL}/v1/recruiter/applications/:id`
const STAGE_URL = `${API_URL}/v1/recruiter/applications/:id/stage`
const ANALYSIS_URL = `${API_URL}/v1/recruiter/applications/:id/analysis`
const REJECT_URL = `${API_URL}/v1/recruiter/applications/:id/reject`

const LAURA = MOCK_APPLICATIONS[0] // received, vacante publicada, análisis completed
const MARCO = MOCK_APPLICATIONS[1] // análisis running
const SOFIA = MOCK_APPLICATIONS[2] // interview
const IVAN = MOCK_APPLICATIONS[3] // rejected
const ELENA = MOCK_APPLICATIONS[4] // offer, vacante cerrada, análisis failed (rate_limited)

function signIn() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
}

async function openDetail(applicationId: string) {
  signIn()
  window.history.replaceState({}, '', `/panel/applications/${applicationId}`)
  render(<App />)
  return screen.findByRole('heading', { level: 1 })
}

/** Valor de un par término/valor del detalle. */
function fieldValue(term: TranslationKey) {
  const dt = screen.getByText(label(term), { selector: 'dt' })
  return dt.nextElementSibling as HTMLElement
}

function advanceButtons() {
  return screen
    .queryAllByRole('button')
    .filter((button) => /^Pasar a /.test(button.textContent ?? ''))
}

/** Cuerpos de los POST de cambio de etapa, sin cambiar la respuesta. */
function watchStageRequests() {
  const bodies: unknown[] = []
  server.use(
    http.post(STAGE_URL, async ({ request }) => {
      bodies.push(await request.clone().json())
    }),
  )
  return bodies
}

describe('ApplicationDetailPage', () => {
  it('T-FE-25.01 muestra todos los campos del detalle con fechas formateadas', async () => {
    const heading = await openDetail(LAURA.id)

    expect(heading).toHaveTextContent(LAURA.candidateName)
    expect(screen.getByText('Data analyst', { exact: false })).toBeInTheDocument()
    expect(fieldValue('recruiterApplications.detail.email')).toHaveTextContent(LAURA.candidateEmail)
    expect(fieldValue('recruiterApplications.detail.githubUsername')).toHaveTextContent('laura-dev')
    expect(fieldValue('recruiterApplications.detail.repoAnalysisConsent')).toHaveTextContent(
      label('recruiterApplications.detail.consentGiven'),
    )
    expect(fieldValue('recruiterApplications.detail.preferredLanguage')).toHaveTextContent(
      label('applications.languages.es'),
    )
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.received'),
    )

    const skills = screen.getByRole('list', { name: label('recruiterApplications.detail.declaredSkills') })
    expect(within(skills).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'PostgreSQL',
      'Python',
    ])

    const created = within(fieldValue('recruiterApplications.detail.createdAt')).getByText(
      formatDate('es', LAURA.createdAt),
    )
    expect(created.tagName).toBe('TIME')
    expect(created).toHaveAttribute('datetime', LAURA.createdAt)
    expect(fieldValue('recruiterApplications.detail.updatedAt')).toHaveTextContent(
      formatDate('es', LAURA.updatedAt),
    )
    expect(document.title).toContain(LAURA.candidateName)
  })

  it('T-FE-27.03 el detalle ya no tiene fila de GitLab', async () => {
    await openDetail(LAURA.id)

    expect(screen.queryByText(/gitlab/i)).not.toBeInTheDocument()
  })

  it('T-FE-25.01 enlaza de vuelta al listado de su vacante', async () => {
    await openDetail(LAURA.id)

    expect(
      screen.getByRole('link', { name: label('recruiterApplications.backToList') }),
    ).toHaveAttribute('href', `/panel/jobs/${MOCK_PUBLISHED_JOB_OPENING_ID}/applications`)
  })

  it('T-FE-25.01 una postulación descartada muestra motivos y nota, sin acciones', async () => {
    await openDetail(IVAN.id)

    expect(fieldValue('recruiterApplications.detail.rejectionReasons')).toHaveTextContent(
      label('recruiterApplications.rejectionReasons.missing_required_skills'),
    )
    expect(fieldValue('recruiterApplications.detail.internalNote')).toHaveTextContent(
      'No declara PostgreSQL.',
    )
    expect(advanceButtons()).toHaveLength(0)
    expect(
      screen.queryByRole('button', { name: label('recruiterApplications.actions.reject') }),
    ).not.toBeInTheDocument()
  })

  it('T-FE-25.01 con 404 application_not_found muestra no encontrada y reintentar vuelve a pedirla', async () => {
    const user = userEvent.setup()
    server.use(
      http.get(
        DETAIL_URL,
        () =>
          HttpResponse.json(
            { code: 'application_not_found', message: 'Application not found' },
            { status: 404 },
          ),
        { once: true },
      ),
    )
    signIn()
    window.history.replaceState({}, '', `/panel/applications/${LAURA.id}`)
    render(<App />)

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(label('recruiterApplications.notFound'))

    await user.click(within(alert).getByRole('button', { name: label('common.retry') }))

    expect(
      await screen.findByRole('heading', { level: 1, name: LAURA.candidateName }),
    ).toBeInTheDocument()
  })

  it('T-FE-25.03 ofrece las etapas posteriores y ninguna con offer o rejected', async () => {
    await openDetail(LAURA.id)
    expect(advanceButtons().map((button) => button.textContent)).toEqual([
      label('recruiterApplications.actions.advanceTo.in_review'),
      label('recruiterApplications.actions.advanceTo.interview'),
      label('recruiterApplications.actions.advanceTo.offer'),
    ])
  })

  it('T-FE-25.03 con offer no hay avances pero sí se puede descartar', async () => {
    await openDetail(ELENA.id)

    expect(advanceButtons()).toHaveLength(0)
    expect(
      screen.getByRole('button', { name: label('recruiterApplications.actions.reject') }),
    ).toBeInTheDocument()
  })

  it('T-FE-25.03 avanzar una etapa no abre diálogo, deshabilita los botones y muestra lo que devuelve la API', async () => {
    const user = userEvent.setup()
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    const bodies = watchStageRequests()
    server.use(
      http.post(STAGE_URL, async () => {
        await gate
      }),
    )
    await openDetail(LAURA.id)

    await user.click(
      screen.getByRole('button', { name: label('recruiterApplications.actions.advanceTo.in_review') }),
    )

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    // Sin estado optimista: mientras se procesa sigue la etapa anterior.
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.received'),
    )
    for (const button of advanceButtons()) expect(button).toBeDisabled()
    expect(screen.getByRole('button', { name: label('recruiterApplications.actions.reject') })).toBeDisabled()
    expect(screen.getByText(label('recruiterApplications.actions.advancing'))).toBeInTheDocument()

    release()

    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.in_review'),
      ),
    )
    expect(bodies).toEqual([{ stage: 'in_review' }])
    expect(fieldValue('recruiterApplications.detail.updatedAt')).toHaveTextContent(
      formatDate('es', getMockApplication(LAURA.id)!.updatedAt),
    )
    expect(screen.getByRole('status')).toHaveTextContent(
      label('recruiterApplications.transitions.stageChanged'),
    )
    expect(advanceButtons().map((button) => button.textContent)).toEqual([
      label('recruiterApplications.actions.advanceTo.interview'),
      label('recruiterApplications.actions.advanceTo.offer'),
    ])
  })

  it('T-FE-25.04 saltar etapas pide confirmación nombrando la etapa destino; cancelar no envía nada', async () => {
    const user = userEvent.setup()
    const bodies = watchStageRequests()
    await openDetail(LAURA.id)

    await user.click(
      screen.getByRole('button', { name: label('recruiterApplications.actions.advanceTo.offer') }),
    )

    const dialog = await screen.findByRole('dialog', { name: label('recruiterApplications.skipConfirm.title') })
    expect(dialog).toHaveTextContent(label('recruiterApplications.stages.offer'))

    await user.click(within(dialog).getByRole('button', { name: label('common.cancel') }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(bodies).toEqual([])
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.received'),
    )
  })

  it('T-FE-25.04 confirmar el salto envía {stage: offer}', async () => {
    const user = userEvent.setup()
    const bodies = watchStageRequests()
    await openDetail(LAURA.id)

    await user.click(
      screen.getByRole('button', { name: label('recruiterApplications.actions.advanceTo.offer') }),
    )
    const dialog = await screen.findByRole('dialog')
    await user.click(
      within(dialog).getByRole('button', { name: label('recruiterApplications.skipConfirm.confirm') }),
    )

    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.offer'),
      ),
    )
    expect(bodies).toEqual([{ stage: 'offer' }])
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('T-FE-25.04 avanzar desde interview a offer no pide confirmación', async () => {
    const user = userEvent.setup()
    await openDetail(SOFIA.id)

    await user.click(
      screen.getByRole('button', { name: label('recruiterApplications.actions.advanceTo.offer') }),
    )

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.offer'),
      ),
    )
  })

  it('T-FE-25.05 CA-B-09-05 con 409 (otro reclutador la movió antes) recarga el detalle en su sitio y avisa', async () => {
    const user = userEvent.setup()
    // Otra persona la mueve a entrevista justo antes.
    server.use(
      http.post(
        STAGE_URL,
        () => {
          advanceMockApplication(LAURA.id, 'interview')
          return HttpResponse.json(
            { code: 'invalid_stage_transition', message: 'Invalid stage transition' },
            { status: 409 },
          )
        },
        { once: true },
      ),
    )
    const heading = await openDetail(LAURA.id)

    await user.click(
      screen.getByRole('button', { name: label('recruiterApplications.actions.advanceTo.in_review') }),
    )

    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.interview'),
      ),
    )
    // Mismo nodo: no se pasó por el estado de carga.
    expect(heading).toBeInTheDocument()
    expect(screen.queryByText(label('common.loading'))).not.toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(label('errors.invalidStageTransition'))
    expect(advanceButtons().map((button) => button.textContent)).toEqual([
      label('recruiterApplications.actions.advanceTo.offer'),
    ])
  })

  it('T-FE-26.01 HTML en la nota interna muestra html_not_allowed en el diálogo y conserva lo escrito', async () => {
    const user = userEvent.setup()
    await openDetail(LAURA.id)

    await user.click(screen.getByRole('button', { name: label('recruiterApplications.actions.reject') }))
    const dialog = await screen.findByRole('dialog', { name: label('recruiterApplications.rejectDialog.title') })
    await user.click(
      within(dialog).getByRole('checkbox', { name: label('recruiterApplications.rejectionReasons.other') }),
    )
    const note = within(dialog).getByRole('textbox', {
      name: label('recruiterApplications.rejectDialog.internalNote'),
    })
    await user.type(note, 'Ver <script>x</script>')
    await user.click(
      within(dialog).getByRole('button', { name: label('recruiterApplications.rejectDialog.confirm') }),
    )

    expect(await within(dialog).findByText(label('errors.htmlNotAllowed'))).toBeInTheDocument()
    expect(within(dialog).queryByText(label('errors.unknown'))).not.toBeInTheDocument()
    expect(note).toHaveValue('Ver <script>x</script>')
    expect(getMockApplication(LAURA.id)?.stage).toBe('received')
  })

  it('T-FE-26.01 duplicate_value en reasons muestra su propio texto en el diálogo', async () => {
    const user = userEvent.setup()
    server.use(
      http.post(REJECT_URL, () =>
        HttpResponse.json(
          { code: 'validation_error', message: 'Invalid input', fields: { reasons: ['duplicate_value'] } },
          { status: 422 },
        ),
      ),
    )
    await openDetail(LAURA.id)

    await user.click(screen.getByRole('button', { name: label('recruiterApplications.actions.reject') }))
    const dialog = await screen.findByRole('dialog', { name: label('recruiterApplications.rejectDialog.title') })
    await user.click(
      within(dialog).getByRole('checkbox', { name: label('recruiterApplications.rejectionReasons.other') }),
    )
    await user.click(
      within(dialog).getByRole('button', { name: label('recruiterApplications.rejectDialog.confirm') }),
    )

    expect(
      await within(dialog).findByText(label('recruiterApplications.rejectDialog.duplicateReason')),
    ).toBeInTheDocument()
  })

  it('T-FE-25.08 en una vacante cerrada se puede avanzar y descartar igual', async () => {
    const user = userEvent.setup()
    const id = '20000000-0000-4000-8000-000000000099'
    addMockApplication({
      ...ELENA,
      id,
      candidateName: 'Pablo Ortega',
      candidateEmail: 'pablo@example.com',
      jobOpeningId: MOCK_CLOSED_JOB_OPENING_ID,
      stage: 'received',
      trackingToken: 'mock-tracking-closed-0000000000000000000000000099',
    })
    await openDetail(id)

    expect(
      screen.getByRole('link', { name: label('recruiterApplications.backToList') }),
    ).toHaveAttribute('href', `/panel/jobs/${MOCK_CLOSED_JOB_OPENING_ID}/applications`)

    await user.click(
      screen.getByRole('button', { name: label('recruiterApplications.actions.advanceTo.in_review') }),
    )
    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.in_review'),
      ),
    )

    await user.click(screen.getByRole('button', { name: label('recruiterApplications.actions.reject') }))
    const dialog = await screen.findByRole('dialog', { name: label('recruiterApplications.rejectDialog.title') })
    await user.click(
      within(dialog).getByRole('checkbox', {
        name: label('recruiterApplications.rejectionReasons.position_filled'),
      }),
    )
    await user.click(
      within(dialog).getByRole('button', { name: label('recruiterApplications.rejectDialog.confirm') }),
    )

    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.rejected'),
      ),
    )
    expect(getMockApplication(id)?.stage).toBe('rejected')
  })
})

/** Región del perfil verificado del detalle. */
function profileRegion() {
  return screen.getByRole('region', { name: label('recruiterApplications.detail.verifiedProfileTitle') })
}

/** Cabeceras de los POST de relanzamiento, sin cambiar la respuesta. */
function watchRelaunchRequests() {
  const authorizations: (string | null)[] = []
  server.use(
    http.post(ANALYSIS_URL, ({ request }) => {
      authorizations.push(request.headers.get('Authorization'))
    }),
  )
  return authorizations
}

const SERVER_MESSAGE = 'Internal server text that must never be shown'

describe('perfil verificado en el detalle (T-FE-51, CA-F1-04-01/04/08, CA-F1-06-09)', () => {
  it('con completed muestra cuentas, niveles, pruebas y las declaradas aparte', async () => {
    const id = '20000000-0000-4000-8000-000000000051'
    addMockApplication({
      ...LAURA,
      id,
      candidateEmail: 'laura51@example.com',
      trackingToken: 'mock-tracking-51-000000000000000000000000000000051',
      verifiedProfile: {
        ...LAURA.verifiedProfile,
        accounts: [
          {
            provider: 'github',
            username: 'laura-dev',
            ownershipStatus: 'verified',
            ownershipVerifiedAt: '2026-11-19T08:00:00.000Z',
          },
          { provider: 'gitlab', username: 'laura.gl', ownershipStatus: 'not_verified', ownershipVerifiedAt: null },
        ],
      },
    })
    await openDetail(id)
    const region = profileRegion()

    expect(within(region).getByText(label('analysis.status.completed'))).toBeInTheDocument()

    const accounts = within(region).getByRole('region', { name: label('verifiedProfile.accountsTitle') })
    const accountItems = within(accounts).getAllByRole('listitem')
    expect(accountItems[0]).toHaveTextContent('laura-dev')
    expect(accountItems[0]).toHaveTextContent(label('ownershipVerification.status.verified'))
    expect(accountItems[1]).toHaveTextContent('laura.gl')
    expect(accountItems[1]).toHaveTextContent(label('ownershipVerification.status.notVerified'))

    const detected = within(region).getByRole('region', { name: label('verifiedProfile.detectedSkillsTitle') })
    expect(detected).toHaveTextContent('Python')
    expect(detected).toHaveTextContent(label('verifiedProfile.evidenceLevel.strong'))
    expect(detected).toHaveTextContent(label('verifiedProfile.evidenceLevel.weak'))
    expect(detected).toHaveTextContent(label('verifiedProfile.dependsOnUnverified'))
    const evidence = within(detected).getAllByRole('link')
    expect(evidence.length).toBeGreaterThan(0)
    for (const link of evidence) {
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    }

    const declared = within(region).getByRole('region', { name: label('verifiedProfile.declaredOnlyTitle') })
    expect(declared).toHaveTextContent('Docker')
    expect(detected).not.toHaveTextContent('Docker')
  })

  it.each([
    ['pending', null, '000000000521'],
    ['running', null, '000000000522'],
    ['failed', 'network_error', '000000000523'],
  ] as const)('con %s muestra el estado en lugar de un perfil vacío', async (status, error, suffix) => {
    const id = `20000000-0000-4000-8000-${suffix}`
    addMockApplication({
      ...LAURA,
      id,
      candidateEmail: `${status}@example.com`,
      trackingToken: `mock-tracking-${suffix}-00000000000000000000000000000`,
      analysisStatus: status,
      analysisError: error,
      verifiedProfile: { accounts: LAURA.verifiedProfile.accounts, detectedSkills: [], declaredOnlySkills: [] },
    })
    await openDetail(id)
    const region = profileRegion()

    expect(within(region).getByText(label(`analysis.status.${status}`))).toBeInTheDocument()
    if (error) expect(region).toHaveTextContent(label(`analysis.error.${error}`))
    expect(within(region).queryByRole('region')).not.toBeInTheDocument()
  })
})

describe('relanzar un análisis fallido (T-FE-52, CA-F1-01-12, CA-F1-04-09)', () => {
  it('sin failed no aparece el botón', async () => {
    await openDetail(MARCO.id)
    expect(screen.queryByRole('button', { name: label('analysis.relaunch') })).not.toBeInTheDocument()
  })

  it('envía POST …/analysis con sesión y pinta el detalle running del 202', async () => {
    const user = userEvent.setup()
    const authorizations = watchRelaunchRequests()
    await openDetail(ELENA.id)

    expect(profileRegion()).toHaveTextContent(label('analysis.error.rate_limited'))
    await user.click(screen.getByRole('button', { name: label('analysis.relaunch') }))

    await waitFor(() =>
      expect(within(profileRegion()).getByText(label('analysis.status.running'))).toBeInTheDocument(),
    )
    expect(authorizations).toEqual([`Bearer ${MOCK_TOKEN}`])
    expect(profileRegion()).not.toHaveTextContent(label('analysis.error.rate_limited'))
    expect(screen.queryByRole('button', { name: label('analysis.relaunch') })).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(label('analysis.relaunched'))
    expect(getMockApplication(ELENA.id)?.analysisStatus).toBe('running')
  })

  it('un doble clic no genera dos peticiones y el botón queda deshabilitado mientras envía', async () => {
    const user = userEvent.setup()
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    const authorizations = watchRelaunchRequests()
    server.use(
      http.post(ANALYSIS_URL, async () => {
        await gate
      }),
    )
    await openDetail(ELENA.id)

    await user.dblClick(screen.getByRole('button', { name: label('analysis.relaunch') }))

    expect(screen.getByRole('button', { name: label('analysis.relaunching') })).toBeDisabled()
    release()

    await waitFor(() =>
      expect(within(profileRegion()).getByText(label('analysis.status.running'))).toBeInTheDocument(),
    )
    expect(authorizations).toHaveLength(1)
  })
})

describe('conflicto y no encontrado al relanzar (T-FE-53, CA-F1-01-13, CA-API-36)', () => {
  it('con 409 analysis_not_relaunchable recarga el detalle en su sitio y avisa traducido', async () => {
    const user = userEvent.setup()
    // Otra persona lo relanza justo antes.
    server.use(
      http.post(
        ANALYSIS_URL,
        () => {
          relaunchMockAnalysis(ELENA.id)
          return HttpResponse.json({ code: 'analysis_not_relaunchable', message: SERVER_MESSAGE }, { status: 409 })
        },
        { once: true },
      ),
    )
    const heading = await openDetail(ELENA.id)

    await user.click(screen.getByRole('button', { name: label('analysis.relaunch') }))

    await waitFor(() =>
      expect(within(profileRegion()).getByText(label('analysis.status.running'))).toBeInTheDocument(),
    )
    // Mismo nodo: no se pasó por el estado de carga.
    expect(heading).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(label('errors.analysisNotRelaunchable'))
    expect(screen.queryByText(SERVER_MESSAGE, { exact: false })).not.toBeInTheDocument()
    expect(screen.queryByText('analysis_not_relaunchable', { exact: false })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: label('analysis.relaunch') })).not.toBeInTheDocument()
  })

  it('con 404 application_not_found muestra no encontrada sin el mensaje del servidor', async () => {
    const user = userEvent.setup()
    server.use(
      http.post(
        ANALYSIS_URL,
        () => HttpResponse.json({ code: 'application_not_found', message: SERVER_MESSAGE }, { status: 404 }),
        { once: true },
      ),
    )
    await openDetail(ELENA.id)

    await user.click(screen.getByRole('button', { name: label('analysis.relaunch') }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(label('recruiterApplications.notFound'))
    expect(screen.queryByText(SERVER_MESSAGE, { exact: false })).not.toBeInTheDocument()
    expect(screen.queryByText('application_not_found', { exact: false })).not.toBeInTheDocument()
  })
})
