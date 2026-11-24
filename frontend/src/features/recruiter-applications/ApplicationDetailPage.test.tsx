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
const REJECT_URL = `${API_URL}/v1/recruiter/applications/:id/reject`

const LAURA = MOCK_APPLICATIONS[0] // received, vacante publicada
const SOFIA = MOCK_APPLICATIONS[2] // interview
const IVAN = MOCK_APPLICATIONS[3] // rejected
const ELENA = MOCK_APPLICATIONS[4] // offer, vacante cerrada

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
