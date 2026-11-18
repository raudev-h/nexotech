import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { saveSession } from '../features/auth/authStorage'
import { translate, type TranslationKey } from '../features/i18n/i18n'
import { MOCK_CREDENTIALS, MOCK_PANEL_JOB_POSTINGS, MOCK_TOKEN } from '../test/msw/state'
import App from './App'

function label(key: TranslationKey): string {
  return translate('es', key)
}

function renderAt(pathname: string) {
  window.history.replaceState({}, '', pathname)
  return render(<App />)
}

async function findListing() {
  await waitFor(() =>
    expect(document.querySelector('[data-route="panel"]')).not.toBeNull(),
  )
  await screen.findByText(MOCK_PANEL_JOB_POSTINGS[0]?.title ?? '')
}

function backLink() {
  return screen.findByRole('link', { name: label('jobPosting.actions.backToPanel') })
}

function draftPosting() {
  const posting = MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === 'draft')
  if (!posting) throw new Error('Falta una vacante draft en el mock')
  return posting
}

beforeEach(() => {
  localStorage.clear()
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: 1, email: MOCK_CREDENTIALS.email },
  })
})

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('navegación SPA del panel', () => {
  it('"Nueva vacante" abre el alta dentro de la app y "Volver al panel" regresa al listado', async () => {
    const user = userEvent.setup()
    renderAt('/panel')
    await findListing()

    await user.click(screen.getByRole('link', { name: label('panel.newJob') }))

    expect(window.location.pathname).toBe('/panel/jobs/new')
    expect(document.querySelector('[data-route="panelJobNew"]')).not.toBeNull()

    await user.click(await backLink())

    expect(window.location.pathname).toBe('/panel')
    await findListing()
  })

  it('"Editar" abre la edición sin recargar y, al volver, el borrador local se ofrece de nuevo', async () => {
    const user = userEvent.setup()
    const posting = draftPosting()
    renderAt('/panel')
    await findListing()

    const card = screen.getByRole('heading', { name: posting.title }).closest('article')
    if (!card) throw new Error('No se encuentra la tarjeta')
    await user.click(within(card).getByRole('link', { name: label('jobPosting.actions.edit') }))

    expect(window.location.pathname).toBe(`/panel/jobs/${posting.id}/edit`)
    const title = await screen.findByLabelText(label('jobPosting.form.title'))
    await user.type(title, ' cambiado')

    await user.click(await backLink())
    expect(window.location.pathname).toBe('/panel')
    await findListing()

    const cardAgain = screen.getByRole('heading', { name: posting.title }).closest('article')
    if (!cardAgain) throw new Error('No se encuentra la tarjeta')
    await user.click(
      within(cardAgain).getByRole('link', { name: label('jobPosting.actions.edit') }),
    )

    expect(
      await screen.findByRole('button', { name: label('jobPosting.form.restoreDraft') }),
    ).toBeInTheDocument()
  })

  it('"Ver detalle" navega dentro de la app', async () => {
    const user = userEvent.setup()
    const posting = draftPosting()
    renderAt('/panel')
    await findListing()

    const card = screen.getByRole('heading', { name: posting.title }).closest('article')
    if (!card) throw new Error('No se encuentra la tarjeta')
    await user.click(within(card).getByRole('link', { name: label('jobPosting.actions.view') }))

    expect(window.location.pathname).toBe(`/panel/jobs/${posting.id}`)
    expect(document.querySelector('[data-route="panelJobDetail"]')).not.toBeNull()
  })

  it('la vacante creada aparece como borrador al volver atrás al listado', async () => {
    const user = userEvent.setup()
    renderAt('/panel')
    await findListing()

    await user.click(screen.getByRole('link', { name: label('panel.newJob') }))
    await user.type(screen.getByLabelText(label('jobPosting.form.title')), 'Frontend engineer')
    await user.type(
      screen.getByLabelText(label('jobPosting.form.description')),
      'Buscamos una persona para construir interfaces accesibles.',
    )
    await user.selectOptions(screen.getByLabelText(label('jobPosting.form.level')), 'junior')
    await user.selectOptions(screen.getByLabelText(label('jobPosting.form.modality')), 'remote')
    await user.click(await screen.findByRole('checkbox', { name: 'Python' }))
    await user.click(screen.getByRole('button', { name: label('jobPosting.form.create') }))

    await waitFor(() =>
      expect(window.location.pathname).toMatch(/^\/panel\/jobs\/[^/]+$/),
    )

    act(() => {
      window.history.back()
    })
    await waitFor(() => expect(window.location.pathname).toBe('/panel/jobs/new'))
    act(() => {
      window.history.back()
    })
    await waitFor(() => expect(window.location.pathname).toBe('/panel'))

    const heading = await screen.findByRole('heading', { name: 'Frontend engineer' })
    const card = heading.closest('article')
    if (!card) throw new Error('No se encuentra la tarjeta')
    expect(within(card).getByText(label('jobPosting.status.draft'))).toBeInTheDocument()
  })
})
