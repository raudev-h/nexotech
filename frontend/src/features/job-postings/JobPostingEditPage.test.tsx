import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import { API_URL } from '../../lib/api'
import {
  getMockJobPostingDetail,
  MOCK_CREDENTIALS,
  MOCK_JOB_POSTING_DETAILS,
  MOCK_TOKEN,
} from '../../test/msw/state'
import { server } from '../../test/msw/server'
import { AuthContext, type AuthContextValue } from '../auth/authContext'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type TranslationKey } from '../i18n/i18n'
import {
  readEditorDraft,
  saveEditorDraft,
  type EditorDraftForm,
} from './editorDraftStorage'
import { JobPostingEditPage } from './JobPostingEditPage'
import { toWireDetail } from '../../test/msw/wire'
import type { JobPostingDetail } from '../../lib/api/wire'

const DRAFT = MOCK_JOB_POSTING_DETAILS.find((posting) => posting.status === 'draft')!
const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find(
  (posting) => posting.status === 'published',
)!
const CLOSED = MOCK_JOB_POSTING_DETAILS.find((posting) => posting.status === 'closed')!

function label(key: TranslationKey): string {
  return translate('es', key)
}

function draftForm(overrides: Partial<EditorDraftForm> = {}): EditorDraftForm {
  return {
    title: DRAFT.title,
    description: DRAFT.description,
    level: DRAFT.level,
    modality: DRAFT.modality,
    location: DRAFT.location ?? '',
    requirements: DRAFT.requirements.map((requirement) => ({
      skillId: requirement.skill.id,
      kind: requirement.kind,
    })),
    ...overrides,
  }
}

function renderPage(jobPostingId: string) {
  const value: AuthContextValue = {
    status: 'authenticated',
    session: {
      token: MOCK_TOKEN,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    },
    login: vi.fn(),
    logout: vi.fn(),
    notice: null,
  }

  return render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath={`/panel/jobs/${jobPostingId}/edit`}>
        <AuthContext.Provider value={value}>
          <JobPostingEditPage />
        </AuthContext.Provider>
      </RouterProvider>
    </I18nProvider>,
  )
}

async function findTitle() {
  return screen.findByLabelText(label('jobPosting.form.title'))
}

beforeEach(() => {
  window.history.replaceState({}, '', `/panel/jobs/${DRAFT.id}/edit`)
})

describe('edición de vacante (CA-03-11, CA-03-12, CA-01-11)', () => {
  it('carga y precarga los datos actuales de la vacante (T-FE-07.01)', async () => {
    renderPage(DRAFT.id)

    expect(await findTitle()).toHaveValue(DRAFT.title)
    expect(
      screen.getByLabelText(label('jobPosting.form.description')),
    ).toHaveValue(DRAFT.description)
    expect(screen.getByLabelText(label('jobPosting.form.level'))).toHaveValue(
      DRAFT.level,
    )
    expect(screen.getByLabelText(label('jobPosting.form.modality'))).toHaveValue(
      DRAFT.modality,
    )
    expect(
      await screen.findByRole('checkbox', {
        name: DRAFT.requirements[0]?.skill.name ?? '',
      }),
    ).toBeChecked()
  })

  it('en draft permite editar todos los campos (T-FE-07.02)', async () => {
    renderPage(DRAFT.id)
    await findTitle()

    expect(screen.getByLabelText(label('jobPosting.form.title'))).toBeEnabled()
    expect(
      screen.getByLabelText(label('jobPosting.form.description')),
    ).toBeEnabled()
    expect(screen.getByLabelText(label('jobPosting.form.level'))).toBeEnabled()
    expect(screen.getByLabelText(label('jobPosting.form.modality'))).toBeEnabled()
    expect(screen.getByLabelText(label('jobPosting.form.location'))).toBeEnabled()
    expect(
      await screen.findByRole('checkbox', {
        name: DRAFT.requirements[0]?.skill.name ?? '',
      }),
    ).toBeEnabled()
    expect(
      screen.getByRole('combobox', {
        name: new RegExp(DRAFT.requirements[0]?.skill.name ?? ''),
      }),
    ).toBeEnabled()
    expect(
      screen.getByRole('button', { name: label('jobPosting.form.save') }),
    ).toBeEnabled()
  })

  it('en published solo permite título y descripción (T-FE-07.02)', async () => {
    renderPage(PUBLISHED.id)
    await findTitle()

    expect(screen.getByLabelText(label('jobPosting.form.title'))).toBeEnabled()
    expect(
      screen.getByLabelText(label('jobPosting.form.description')),
    ).toBeEnabled()
    expect(screen.getByLabelText(label('jobPosting.form.level'))).toBeDisabled()
    expect(screen.getByLabelText(label('jobPosting.form.modality'))).toBeDisabled()
    expect(screen.getByLabelText(label('jobPosting.form.location'))).toBeDisabled()
    expect(
      await screen.findByRole('checkbox', {
        name: PUBLISHED.requirements[0]?.skill.name ?? '',
      }),
    ).toBeDisabled()
    expect(
      screen.getByRole('combobox', {
        name: new RegExp(PUBLISHED.requirements[0]?.skill.name ?? ''),
      }),
    ).toBeDisabled()
  })

  it('en closed no permite editar nada (T-FE-07.02)', async () => {
    renderPage(CLOSED.id)
    await findTitle()

    expect(screen.getByLabelText(label('jobPosting.form.title'))).toBeDisabled()
    expect(
      screen.getByLabelText(label('jobPosting.form.description')),
    ).toBeDisabled()
    expect(screen.getByLabelText(label('jobPosting.form.level'))).toBeDisabled()
    expect(screen.getByLabelText(label('jobPosting.form.modality'))).toBeDisabled()
    expect(screen.getByLabelText(label('jobPosting.form.location'))).toBeDisabled()
    expect(
      await screen.findByRole('checkbox', {
        name: CLOSED.requirements[0]?.skill.name ?? '',
      }),
    ).toBeDisabled()
    expect(
      screen.queryByRole('button', { name: label('jobPosting.form.save') }),
    ).not.toBeInTheDocument()
    expect(screen.getByText(label('jobPosting.form.closedNotice'))).toBeInTheDocument()
  })

  it('envía un PATCH solo con los campos permitidos en published (T-FE-07.03)', async () => {
    let received: Record<string, unknown> | null = null

    server.use(
      http.patch(
        `${API_URL}/v1/recruiter/job-openings/${PUBLISHED.id}`,
        async ({ request }) => {
          received = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({
            ...toWireDetail(getMockJobPostingDetail(PUBLISHED.id) as JobPostingDetail),
            ...received,
          })
        },
      ),
    )

    renderPage(PUBLISHED.id)
    const title = await findTitle()
    const user = userEvent.setup()

    await user.clear(title)
    await user.type(title, 'Data analyst II')
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.save') }),
    )

    await waitFor(() => expect(received).not.toBeNull())
    expect(received).toMatchObject({ title: 'Data analyst II' })
    expect(received).not.toHaveProperty('seniority_level')
    expect(received).not.toHaveProperty('work_mode')
    expect(received).not.toHaveProperty('location')
    expect(received).not.toHaveProperty('requirements')
    expect(received).not.toHaveProperty('status')
  })

  it('en draft envía todos los campos editables sin estado (T-FE-07.03)', async () => {
    let received: Record<string, unknown> | null = null

    server.use(
      http.patch(
        `${API_URL}/v1/recruiter/job-openings/${DRAFT.id}`,
        async ({ request }) => {
          received = (await request.json()) as Record<string, unknown>
          return HttpResponse.json({
            ...toWireDetail(getMockJobPostingDetail(DRAFT.id) as JobPostingDetail),
            ...received,
          })
        },
      ),
    )

    renderPage(DRAFT.id)
    await findTitle()
    const user = userEvent.setup()

    await user.selectOptions(
      screen.getByLabelText(label('jobPosting.form.level')),
      'senior',
    )
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.save') }),
    )

    await waitFor(() => expect(received).not.toBeNull())
    expect(received).toMatchObject({ seniority_level: 'senior', title: DRAFT.title })
    expect(received).toHaveProperty('requirements')
    expect(received).not.toHaveProperty('status')
  })

  it('recarga el estado, bloquea campos y evita un optimista falso al recibir 409 (T-FE-07.04)', async () => {
    let getCount = 0
    const reloaded = {
      ...DRAFT,
      title: 'Backend engineer publicada',
      status: 'published' as const,
      updatedAt: '2026-11-18T10:00:00.000Z',
    }

    server.use(
      http.get(`${API_URL}/v1/recruiter/job-openings/${DRAFT.id}`, () => {
        getCount += 1
        return HttpResponse.json(toWireDetail(getCount === 1 ? DRAFT : reloaded))
      }),
      http.patch(`${API_URL}/v1/recruiter/job-openings/${DRAFT.id}`, () =>
        HttpResponse.json({ code: 'job_opening_not_editable' }, { status: 409 }),
      ),
    )

    renderPage(DRAFT.id)
    const title = await findTitle()
    const user = userEvent.setup()

    await user.clear(title)
    await user.type(title, 'Cambio optimista')
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.save') }),
    )

    expect(
      await screen.findByText(label('errors.jobPostingNotEditable')),
    ).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getByLabelText(label('jobPosting.form.title'))).toHaveValue(
        'Backend engineer publicada',
      ),
    )
    expect(screen.queryByDisplayValue('Cambio optimista')).not.toBeInTheDocument()
    expect(screen.getByLabelText(label('jobPosting.form.level'))).toBeDisabled()
    expect(
      await screen.findByRole('checkbox', {
        name: DRAFT.requirements[0]?.skill.name ?? '',
      }),
    ).toBeDisabled()
    expect(getCount).toBe(2)
  })

  it('conserva el último guardado sin diálogo de conflicto (T-FE-07.05)', async () => {
    renderPage(DRAFT.id)
    const title = await findTitle()
    const user = userEvent.setup()

    await user.clear(title)
    await user.type(title, 'Primer guardado')
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.save') }),
    )
    await waitFor(() =>
      expect(getMockJobPostingDetail(DRAFT.id)?.title).toBe('Primer guardado'),
    )

    const currentTitle = screen.getByLabelText(label('jobPosting.form.title'))
    await user.clear(currentTitle)
    await user.type(currentTitle, 'Segundo guardado')
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.save') }),
    )

    await waitFor(() =>
      expect(getMockJobPostingDetail(DRAFT.id)?.title).toBe('Segundo guardado'),
    )
    expect(
      screen.getByLabelText(label('jobPosting.form.title')),
    ).toHaveValue('Segundo guardado')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('guarda, descarta y restaura el borrador local por vacante (T-FE-07.06)', async () => {
    const { unmount } = renderPage(DRAFT.id)
    const title = await findTitle()
    const user = userEvent.setup()

    await user.clear(title)
    await user.type(title, 'Borrador local')
    await waitFor(() =>
      expect(readEditorDraft(DRAFT.id)?.form.title).toBe('Borrador local'),
    )
    unmount()

    renderPage(DRAFT.id)
    expect(
      await screen.findByText(label('jobPosting.form.draftFound')),
    ).toBeInTheDocument()
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.discardDraft') }),
    )
    expect(readEditorDraft(DRAFT.id)).toBeNull()
  })

  it('restaura el borrador local y no lo mezcla con otra vacante (T-FE-07.06)', async () => {
    saveEditorDraft({
      jobPostingId: DRAFT.id,
      returnTo: `/panel/jobs/${DRAFT.id}/edit`,
      form: draftForm({ title: 'Borrador restaurado' }),
    })
    saveEditorDraft({
      jobPostingId: PUBLISHED.id,
      returnTo: `/panel/jobs/${PUBLISHED.id}/edit`,
      form: draftForm({ title: 'No debe aparecer' }),
    })

    renderPage(DRAFT.id)
    expect(
      await screen.findByText(label('jobPosting.form.draftFound')),
    ).toBeInTheDocument()

    const user = userEvent.setup()
    await user.click(
      screen.getByRole('button', { name: label('jobPosting.form.restoreDraft') }),
    )

    await waitFor(() =>
      expect(screen.getByLabelText(label('jobPosting.form.title'))).toHaveValue(
        'Borrador restaurado',
      ),
    )
    expect(
      screen.queryByText(label('jobPosting.form.draftFound')),
    ).not.toBeInTheDocument()
    expect(readEditorDraft(PUBLISHED.id)?.form.title).toBe('No debe aparecer')
  })
})
