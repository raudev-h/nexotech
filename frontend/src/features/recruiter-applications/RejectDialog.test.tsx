import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { saveSession } from '../auth/authStorage'
import { server } from '../../test/msw/server'
import {
  getMockApplication,
  MOCK_APPLICATIONS,
  MOCK_CREDENTIALS,
  MOCK_TOKEN,
  rejectMockApplication,
} from '../../test/msw/state'
import { translate, type TranslationKey } from '../i18n/i18n'
import { REJECTION_REASONS, REJECTION_REASON_KEYS } from './stageLabels'

const label = (key: TranslationKey) => translate('es', key)
const REJECT_URL = `${API_URL}/v1/recruiter/applications/:id/reject`
const LAURA = MOCK_APPLICATIONS[0]

async function openRejectDialog() {
  const user = userEvent.setup()
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
  window.history.replaceState({}, '', `/panel/applications/${LAURA.id}`)
  render(<App />)
  await screen.findByRole('heading', { level: 1, name: LAURA.candidateName })

  await user.click(screen.getByRole('button', { name: label('recruiterApplications.actions.reject') }))
  const dialog = await screen.findByRole('dialog', { name: label('recruiterApplications.rejectDialog.title') })
  return { user, dialog }
}

function confirmButton(dialog: HTMLElement) {
  return within(dialog).getByRole('button', { name: label('recruiterApplications.rejectDialog.confirm') })
}

function noteField(dialog: HTMLElement) {
  return within(dialog).getByRole('textbox', { name: label('recruiterApplications.rejectDialog.internalNote') })
}

/** Cuerpos de los POST de descarte, sin cambiar la respuesta. */
function watchRejectRequests() {
  const bodies: unknown[] = []
  server.use(
    http.post(REJECT_URL, async ({ request }) => {
      bodies.push(await request.clone().json())
    }),
  )
  return bodies
}

function fieldValue(term: TranslationKey) {
  return screen.getByText(label(term), { selector: 'dt' }).nextElementSibling as HTMLElement
}

describe('RejectDialog', () => {
  it('T-FE-25.06 muestra los cuatro motivos, la nota con contador y el aviso de que no se puede deshacer', async () => {
    const { dialog } = await openRejectDialog()

    const reasons = within(dialog).getByRole('group', { name: label('recruiterApplications.rejectDialog.reasons') })
    expect(within(reasons).getAllByRole('checkbox').map((box) => box.getAttribute('value'))).toEqual([
      ...REJECTION_REASONS,
    ])
    for (const reason of REJECTION_REASONS) {
      expect(within(reasons).getByRole('checkbox', { name: label(REJECTION_REASON_KEYS[reason]) })).not.toBeChecked()
    }
    expect(noteField(dialog)).toHaveAccessibleDescription(expect.stringContaining('0/2000'))
    expect(dialog).toHaveTextContent(label('recruiterApplications.rejectDialog.irreversible'))
    // En una acción destructiva el foco empieza en la opción segura.
    expect(within(dialog).getByRole('button', { name: label('common.cancel') })).toHaveFocus()
  })

  it('T-FE-25.06 CA-F6-01-02 confirmar sin motivos muestra rejection_reason_required sin hacer ninguna petición', async () => {
    const bodies = watchRejectRequests()
    const { user, dialog } = await openRejectDialog()

    await user.click(confirmButton(dialog))

    expect(within(dialog).getByText(label('errors.rejectionReasonRequired'))).toBeInTheDocument()
    expect(within(dialog).getAllByRole('checkbox')[0]).toHaveFocus()
    expect(bodies).toEqual([])
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })

  it('T-FE-25.06 una nota de más de 2000 caracteres se marca como inválida sin petición', async () => {
    const bodies = watchRejectRequests()
    const { user, dialog } = await openRejectDialog()

    await user.click(within(dialog).getByRole('checkbox', { name: label('recruiterApplications.rejectionReasons.other') }))
    await user.click(noteField(dialog))
    await user.paste('a'.repeat(2001))
    expect(noteField(dialog)).toHaveAccessibleDescription(expect.stringContaining('2001/2000'))

    await user.click(confirmButton(dialog))

    expect(noteField(dialog)).toHaveAttribute('aria-invalid', 'true')
    expect(noteField(dialog)).toHaveAccessibleDescription(
      expect.stringContaining(label('recruiterApplications.rejectDialog.noteTooLong')),
    )
    expect(noteField(dialog)).toHaveFocus()
    expect(bodies).toEqual([])
  })

  it('T-FE-25.07 envía los motivos y la nota recortada; el detalle pasa a rejected sin acciones', async () => {
    const bodies = watchRejectRequests()
    const { user, dialog } = await openRejectDialog()

    await user.click(
      within(dialog).getByRole('checkbox', {
        name: label('recruiterApplications.rejectionReasons.missing_required_skills'),
      }),
    )
    await user.click(
      within(dialog).getByRole('checkbox', { name: label('recruiterApplications.rejectionReasons.seniority_mismatch') }),
    )
    await user.type(noteField(dialog), '  Busca un perfil más sénior.  ')
    await user.click(confirmButton(dialog))

    await waitFor(() =>
      expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
        label('recruiterApplications.stages.rejected'),
      ),
    )
    expect(bodies).toEqual([
      { reasons: ['missing_required_skills', 'seniority_mismatch'], internal_note: 'Busca un perfil más sénior.' },
    ])
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    const reasons = fieldValue('recruiterApplications.detail.rejectionReasons')
    expect(reasons).toHaveTextContent(label('recruiterApplications.rejectionReasons.missing_required_skills'))
    expect(reasons).toHaveTextContent(label('recruiterApplications.rejectionReasons.seniority_mismatch'))
    expect(fieldValue('recruiterApplications.detail.internalNote')).toHaveTextContent('Busca un perfil más sénior.')
    expect(screen.getByRole('status')).toHaveTextContent(label('recruiterApplications.transitions.rejected'))

    expect(screen.queryByRole('button', { name: label('recruiterApplications.actions.reject') })).not.toBeInTheDocument()
    expect(screen.queryAllByRole('button').filter((b) => /^Pasar a /.test(b.textContent ?? ''))).toHaveLength(0)
    expect(screen.getByRole('heading', { level: 1 })).toHaveFocus()
  })

  it('T-FE-25.07 un 409 al descartar recarga el detalle y avisa', async () => {
    server.use(
      http.post(
        REJECT_URL,
        () => {
          rejectMockApplication(LAURA.id, ['position_filled'], null)
          return HttpResponse.json(
            { code: 'invalid_stage_transition', message: 'Invalid stage transition' },
            { status: 409 },
          )
        },
        { once: true },
      ),
    )
    const { user, dialog } = await openRejectDialog()

    await user.click(within(dialog).getByRole('checkbox', { name: label('recruiterApplications.rejectionReasons.other') }))
    await user.click(confirmButton(dialog))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(fieldValue('recruiterApplications.detail.stage')).toHaveTextContent(
      label('recruiterApplications.stages.rejected'),
    )
    expect(fieldValue('recruiterApplications.detail.rejectionReasons')).toHaveTextContent(
      label('recruiterApplications.rejectionReasons.position_filled'),
    )
    expect(screen.getByRole('alert')).toHaveTextContent(label('errors.invalidStageTransition'))
    expect(getMockApplication(LAURA.id)?.rejectionReasons).toEqual(['position_filled'])
  })
})
