import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent, { type UserEvent } from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  getMockApplication,
  MOCK_APPLICATIONS,
  MOCK_CREDENTIALS,
  MOCK_FEEDBACK_DRAFT_TEXT,
  MOCK_FEEDBACK_TEMPLATE_TEXT,
  MOCK_TOKEN,
  setMockFeedbackScenario,
} from '../../test/msw/state'
import { errorMessageKey } from '../i18n/errorMessages'
import { formatDate } from '../i18n/format'
import { translate, translateWithValues, type TranslationKey } from '../i18n/i18n'

/**
 * F6 en el detalle del panel (T-FE-127 a T-FE-131): la página orquesta las
 * peticiones con el mismo cerrojo que las de etapa y sustituye el detalle por
 * cada respuesta (D-FE-58). Contra el MSW de la fase 2.
 */

const label = (key: TranslationKey) => translate('es', key)

const LAURA = MOCK_APPLICATIONS[0] // received, análisis completed
const IVAN = MOCK_APPLICATIONS[3] // rejected, borrador del LLM sin publicar, pendiente

type Logged = { method: string; path: string; body: unknown }
const cleanups: (() => void)[] = []

afterEach(() => {
  while (cleanups.length > 0) cleanups.pop()?.()
})

/** Todas las peticiones que llegan a MSW, con su cuerpo. */
function recordRequests() {
  const log: Logged[] = []
  const listener = ({ request }: { request: Request }) => {
    const entry: Logged = { method: request.method, path: new URL(request.url).pathname, body: null }
    log.push(entry)
    if (request.method !== 'GET') {
      void request
        .clone()
        .json()
        .then((body: unknown) => {
          entry.body = body
        })
        .catch(() => undefined)
    }
  }
  server.events.on('request:start', listener)
  cleanups.push(() => server.events.removeListener('request:start', listener))
  return log
}

const isF6 = (entry: Logged) => /\/(feedback|feedback\/\w+)$/.test(entry.path)
const f6Requests = (log: Logged[]) => log.filter(isF6)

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

function fieldValue(term: TranslationKey) {
  const dt = screen.getByText(label(term), { selector: 'dt' })
  return dt.nextElementSibling as HTMLElement
}

function editor() {
  return screen.queryByRole('textbox', { name: label('feedback.editorLabel') })
}

function feedbackHeading() {
  return screen.queryByRole('heading', { level: 2, name: label('feedback.title') })
}

function button(key: TranslationKey) {
  return screen.getByRole('button', { name: label(key) })
}

async function rejectFromDetail(user: UserEvent) {
  await user.click(button('recruiterApplications.actions.reject'))
  const dialog = await screen.findByRole('dialog', {
    name: label('recruiterApplications.rejectDialog.title'),
  })
  await user.click(
    within(dialog).getByRole('checkbox', {
      name: label('recruiterApplications.rejectionReasons.position_filled'),
    }),
  )
  await user.click(
    within(dialog).getByRole('button', { name: label('recruiterApplications.rejectDialog.confirm') }),
  )
}

function setEditorText(value: string) {
  fireEvent.change(editor()!, { target: { value } })
}

describe('sección de F6 en el detalle y borrador tras descartar (T-FE-127)', () => {
  it('RF-F6-02 no hay sección de F6 si la postulación no está descartada', async () => {
    await openDetail(LAURA.id)
    expect(feedbackHeading()).toBeNull()
  })

  it('RF-F6-02 con stage = rejected monta la sección con el borrador', async () => {
    await openDetail(IVAN.id)

    expect(feedbackHeading()).toBeVisible()
    expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es)
  })

  it('RF-F6-05.1 la marca de pendiente va junto a la etapa en la cabecera', async () => {
    const heading = await openDetail(IVAN.id)
    const header = heading.closest('header')!

    expect(within(header).getByText(label('feedback.overdueBadge'))).toBeVisible()
    expect(within(header).getByText(label('recruiterApplications.stages.rejected'))).toBeVisible()
  })

  it('sin pendiente no hay marca', async () => {
    await openDetail(LAURA.id)
    expect(screen.queryByText(label('feedback.overdueBadge'))).toBeNull()
  })

  it('una descartada sin bloque feedback (backend sin F6) no monta la sección', async () => {
    getMockApplication(IVAN.id)!.feedback = null
    await openDetail(IVAN.id)

    expect(feedbackHeading()).toBeNull()
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.rejected'),
    )
  })

  it('CA-F6-02-01 tras confirmar el descarte se ve el borrador de la respuesta, sin GET del detalle', async () => {
    const user = userEvent.setup()
    await openDetail(LAURA.id)
    const log = recordRequests()

    await rejectFromDetail(user)

    await waitFor(() => expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es))
    expect(log.map(({ method, path }) => `${method} ${path}`)).toEqual([
      `POST /api/v1/recruiter/applications/${LAURA.id}/reject`,
    ])
  })

  it('CA-F6-02-09 con totalFailure la etapa es "Descartada" y se ve el modo de fallo', async () => {
    const user = userEvent.setup()
    setMockFeedbackScenario({ totalFailure: true })
    await openDetail(LAURA.id)

    await rejectFromDetail(user)

    expect(await screen.findByText(label('feedback.generationFailed'))).toBeVisible()
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.rejected'),
    )
    expect(editor()).toHaveValue('')
    expect(button('feedback.actions.generate')).toBeVisible()
  })

  it('RF-F6-02.1 el diálogo de descarte muestra el nuevo texto de espera mientras dura la petición', async () => {
    const user = userEvent.setup()
    setMockFeedbackScenario({ delayMs: 300 })
    await openDetail(LAURA.id)

    await rejectFromDetail(user)

    const waiting = await screen.findByRole('button', {
      name: label('recruiterApplications.rejectDialog.rejecting'),
    })
    expect(waiting).toBeDisabled()
    expect(label('recruiterApplications.rejectDialog.rejecting')).toBe(
      'Descartando y preparando el borrador…',
    )
    await waitFor(() => expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es))
  })
})

describe('guardar desde el detalle (T-FE-128, D-FE-58)', () => {
  it('CA-F6-04-01 guardar envía PUT, pinta la respuesta con edited y anuncia feedback.saved', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    const log = recordRequests()
    setEditorText('Texto revisado por el reclutador')

    await user.click(button('feedback.actions.save'))

    const status = await screen.findByText(label('feedback.saved'))
    expect(status).toHaveAttribute('role', 'status')
    expect(editor()).toHaveValue('Texto revisado por el reclutador')
    expect(getMockApplication(IVAN.id)!.feedback).toMatchObject({
      text: 'Texto revisado por el reclutador',
      edited: true,
    })
    await waitFor(() =>
      expect(f6Requests(log)).toEqual([
        {
          method: 'PUT',
          path: `/api/v1/recruiter/applications/${IVAN.id}/feedback`,
          body: { text: 'Texto revisado por el reclutador' },
        },
      ]),
    )
  })

  it('CA-F6-02-10 en el modo de fallo, guardar un texto propio pasa a draft', async () => {
    const user = userEvent.setup()
    setMockFeedbackScenario({ totalFailure: true })
    await openDetail(LAURA.id)
    await rejectFromDetail(user)
    await screen.findByText(label('feedback.generationFailed'))

    setEditorText('Escrito a mano')
    await user.click(button('feedback.actions.save'))

    await waitFor(() => expect(screen.queryByText(label('feedback.generationFailed'))).toBeNull())
    expect(editor()).toHaveValue('Escrito a mano')
    expect(button('feedback.actions.regenerate')).toBeVisible()
  })

  it('CA-F6-04-02 un 422 html_not_allowed deja el error visible y el texto escrito intacto', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    setEditorText('<b>hola</b>')

    await user.click(button('feedback.actions.save'))

    expect(await screen.findByText(label('errors.htmlNotAllowed'))).toBeVisible()
    expect(editor()).toHaveValue('<b>hola</b>')
    expect(getMockApplication(IVAN.id)!.feedback?.text).toBe(MOCK_FEEDBACK_DRAFT_TEXT.es)
  })

  it('un texto vacío no llega a enviarse', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    const log = recordRequests()
    setEditorText('   ')

    await user.click(button('feedback.actions.save'))

    expect(screen.getByText(label('feedback.issues.empty'))).toBeVisible()
    expect(f6Requests(log)).toEqual([])
  })
})

describe('publicar desde el detalle (T-FE-129, D-FE-59, D-FE-67)', () => {
  it('CA-F6-04-05 Publicar abre el diálogo y Cancelar no envía nada', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    const log = recordRequests()

    await user.click(button('feedback.actions.publish'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.publishDialog.title') })
    expect(within(dialog).getByText(label('feedback.publishDialog.irreversible'))).toBeVisible()
    await user.click(within(dialog).getByRole('button', { name: label('common.cancel') }))

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(f6Requests(log)).toEqual([])
    expect(editor()).toBeVisible()
  })

  it('CA-F6-04-12 Confirmar envía /publish con el texto sin guardar y pinta la vista publicada sin avisos', async () => {
    const user = userEvent.setup()
    Object.assign(getMockApplication(IVAN.id)!.feedback!, {
      source: 'template',
      fallbackReason: 'llm_timeout',
      learningPathShortened: true,
    })
    await openDetail(IVAN.id)
    expect(screen.getByText(label('feedback.notices.fallback.llm_timeout'))).toBeVisible()
    const log = recordRequests()
    setEditorText('Texto final, sin guardar antes')

    await user.click(button('feedback.actions.publish'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.publishDialog.title') })
    await user.click(within(dialog).getByRole('button', { name: label('feedback.publishDialog.confirm') }))

    expect(await screen.findByText(label('feedback.publishedReadOnly'))).toBeVisible()
    expect(screen.getByText('Texto final, sin guardar antes')).toBeVisible()
    expect(screen.getByText(label('feedback.published'))).toHaveAttribute('role', 'status')
    expect(editor()).toBeNull()
    expect(screen.queryByText(label('feedback.notices.fallback.llm_timeout'))).toBeNull()
    expect(screen.queryByText(label('feedback.notices.learningPathShortened'))).toBeNull()
    // Publicada: deja de estar pendiente.
    expect(screen.queryByText(label('feedback.overdueBadge'))).toBeNull()
    await waitFor(() =>
      expect(f6Requests(log)).toEqual([
        {
          method: 'POST',
          path: `/api/v1/recruiter/applications/${IVAN.id}/feedback/publish`,
          body: { text: 'Texto final, sin guardar antes' },
        },
      ]),
    )
  })

  it('D-FE-67 un doble clic en Confirmar envía una única petición', async () => {
    const user = userEvent.setup()
    setMockFeedbackScenario({ delayMs: 0 })
    await openDetail(IVAN.id)
    const log = recordRequests()

    await user.click(button('feedback.actions.publish'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.publishDialog.title') })
    await user.dblClick(within(dialog).getByRole('button', { name: label('feedback.publishDialog.confirm') }))

    await screen.findByText(label('feedback.publishedReadOnly'))
    expect(f6Requests(log)).toHaveLength(1)
  })

  it('RF-F6-04.6 la fecha de publicación sale formateada en la vista publicada', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)

    await user.click(button('feedback.actions.publish'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.publishDialog.title') })
    await user.click(within(dialog).getByRole('button', { name: label('feedback.publishDialog.confirm') }))

    await screen.findByText(label('feedback.publishedReadOnly'))
    const publishedAt = getMockApplication(IVAN.id)!.feedback!.publishedAt!
    expect(
      screen.getByText(
        translateWithValues('es', 'feedback.publishedOn', { date: formatDate('es', publishedAt) }),
      ),
    ).toBeVisible()
  })
})

describe('generar y regenerar desde el detalle (T-FE-130, D-FE-61)', () => {
  it('CA-F6-02-15 regenerar pinta el texto nuevo, la fecha nueva y los avisos nuevos', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    setMockFeedbackScenario({ source: 'template', fallbackReason: 'llm_error' })

    await user.click(button('feedback.actions.regenerate'))

    await waitFor(() => expect(editor()).toHaveValue(MOCK_FEEDBACK_TEMPLATE_TEXT.es))
    expect(screen.getByText(label('feedback.notices.fallback.llm_error'))).toBeVisible()
    const generatedAt = getMockApplication(IVAN.id)!.feedback!.generatedAt!
    expect(
      screen.getByText(
        translateWithValues('es', 'feedback.generatedAt', { date: formatDate('es', generatedAt) }),
      ),
    ).toBeVisible()
    expect(screen.getByText(label('feedback.regenerated'))).toHaveAttribute('role', 'status')
  })

  it('CA-F6-02-16 sin cambios locales y edited: envía false, tras el 409 abre el diálogo y Confirmar repite con true', async () => {
    const user = userEvent.setup()
    Object.assign(getMockApplication(IVAN.id)!.feedback!, { text: 'Mis cambios guardados', edited: true })
    await openDetail(IVAN.id)
    const log = recordRequests()

    await user.click(button('feedback.actions.regenerate'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.discardEditsDialog.title') })
    expect(editor()).toHaveValue('Mis cambios guardados')
    await user.click(
      within(dialog).getByRole('button', { name: label('feedback.discardEditsDialog.confirm') }),
    )

    await waitFor(() => expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es))
    expect(f6Requests(log).map((entry) => entry.body)).toEqual([
      { discard_edits: false },
      { discard_edits: true },
    ])
  })

  it('CA-F6-02-16 Cancelar tras el 409 deja el texto como estaba', async () => {
    const user = userEvent.setup()
    Object.assign(getMockApplication(IVAN.id)!.feedback!, { text: 'Mis cambios guardados', edited: true })
    await openDetail(IVAN.id)
    const log = recordRequests()

    await user.click(button('feedback.actions.regenerate'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.discardEditsDialog.title') })
    await user.click(within(dialog).getByRole('button', { name: label('common.cancel') }))

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(editor()).toHaveValue('Mis cambios guardados')
    expect(f6Requests(log)).toHaveLength(1)
    expect(getMockApplication(IVAN.id)!.feedback?.text).toBe('Mis cambios guardados')
  })

  it('CA-F6-02-16 con cambios locales, el diálogo aparece antes de la primera petición', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    const log = recordRequests()
    setEditorText('Cambios sin guardar')

    await user.click(button('feedback.actions.regenerate'))
    const dialog = await screen.findByRole('dialog', { name: label('feedback.discardEditsDialog.title') })
    expect(f6Requests(log)).toEqual([])

    await user.click(
      within(dialog).getByRole('button', { name: label('feedback.discardEditsDialog.confirm') }),
    )
    await waitFor(() => expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es))
    expect(f6Requests(log).map((entry) => entry.body)).toEqual([{ discard_edits: true }])
  })

  it('plan §9 riesgo 2: si /generate responde 503, se muestra el error y el editor no cambia', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    setMockFeedbackScenario({ totalFailure: true })

    await user.click(button('feedback.actions.regenerate'))

    expect(await screen.findByText(label(errorMessageKey('service_unavailable')))).toBeVisible()
    expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es)
  })

  it('RF-F6-02.10 en el modo de fallo, Generar crea el borrador', async () => {
    const user = userEvent.setup()
    setMockFeedbackScenario({ totalFailure: true })
    await openDetail(LAURA.id)
    await rejectFromDetail(user)
    await screen.findByText(label('feedback.generationFailed'))
    setMockFeedbackScenario({ totalFailure: false })

    await user.click(button('feedback.actions.generate'))

    await waitFor(() => expect(editor()).toHaveValue(MOCK_FEEDBACK_DRAFT_TEXT.es))
    expect(screen.queryByText(label('feedback.generationFailed'))).toBeNull()
  })

  it('D-FE-67 mientras se genera, todos los botones del detalle están deshabilitados', async () => {
    const user = userEvent.setup()
    setMockFeedbackScenario({ delayMs: 300 })
    await openDetail(IVAN.id)

    await user.click(button('feedback.actions.regenerate'))

    const waiting = await screen.findByRole('button', { name: label('feedback.actions.generating') })
    expect(waiting).toBeDisabled()
    expect(button('feedback.actions.save')).toBeDisabled()
    expect(button('feedback.actions.publish')).toBeDisabled()
    await waitFor(() => expect(button('feedback.actions.regenerate')).toBeEnabled())
  })
})

describe('conflictos 409 en el detalle (T-FE-131, D-FE-58)', () => {
  it('CA-F6-02-18 con publishDuringGenerate se ve la vista publicada con el texto de la otra pestaña y el aviso', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    setMockFeedbackScenario({ publishDuringGenerate: true })

    await user.click(button('feedback.actions.regenerate'))

    expect(await screen.findByText(label('feedback.publishedReadOnly'))).toBeVisible()
    expect(
      screen.getByText((_content, element) =>
        element?.tagName === 'P' && element.textContent === MOCK_FEEDBACK_DRAFT_TEXT.es,
      ),
    ).toBeVisible()
    expect(screen.getByText(label('errors.feedbackAlreadyPublished'))).toBeVisible()
    expect(editor()).toBeNull()
  })

  it('CA-F6-04-06 guardar sobre una retroalimentación publicada recarga y muestra la vista publicada', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    Object.assign(getMockApplication(IVAN.id)!.feedback!, {
      text: 'Publicada en otra pestaña',
      publishedAt: '2026-11-24T09:00:00.000Z',
    })
    setEditorText('Lo que yo escribía')

    await user.click(button('feedback.actions.save'))

    expect(await screen.findByText('Publicada en otra pestaña')).toBeVisible()
    expect(screen.getByText(label('feedback.publishedReadOnly'))).toBeVisible()
    expect(screen.getByText(label('errors.feedbackAlreadyPublished'))).toBeVisible()
    expect(editor()).toBeNull()
  })

  it('RF-F6-04.6 una postulación que deja de estar descartada pierde la sección', async () => {
    const user = userEvent.setup()
    await openDetail(IVAN.id)
    getMockApplication(IVAN.id)!.stage = 'in_review'

    await user.click(button('feedback.actions.save'))

    await waitFor(() => expect(feedbackHeading()).toBeNull())
    expect(screen.getByText(label('errors.applicationNotRejected'))).toBeVisible()
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.in_review'),
    )
  })
})
