import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { RouterProvider } from '../../app/RouterProvider'
import { MOCK_PANEL_JOB_POSTINGS } from '../../test/msw/state'
import { translate } from '../i18n/i18n'
import { I18nProvider } from '../i18n/I18nProvider'
import type { JobPostingStatus } from './panelApi'
import { JobPostingCard } from './JobPostingCard'

function postingWithStatus(status: JobPostingStatus) {
  const posting = MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === status)
  if (!posting) throw new Error(`Falta una vacante ${status} en el mock`)
  return posting
}

function renderCard(status: JobPostingStatus) {
  return render(
    <I18nProvider initialLocale="es">
      <RouterProvider initialPath="/panel">
        <JobPostingCard jobPosting={postingWithStatus(status)} />
      </RouterProvider>
    </I18nProvider>,
  )
}

describe('tarjeta del listado del panel', () => {
  it.each(['draft', 'published', 'closed'] as const)(
    'enlaza al detalle de una vacante %s (T-FE-05.04)',
    (status) => {
      renderCard(status)

      expect(
        screen.getByRole('link', {
          name: translate('es', 'jobPosting.actions.view'),
        }),
      ).toHaveAttribute('href', `/panel/jobs/${postingWithStatus(status).id}`)
    },
  )

  it.each(['draft', 'published'] as const)(
    'ofrece editar una vacante %s (T-FE-05.04)',
    (status) => {
      renderCard(status)

      expect(
        screen.getByRole('link', {
          name: translate('es', 'jobPosting.actions.edit'),
        }),
      ).toHaveAttribute('href', `/panel/jobs/${postingWithStatus(status).id}/edit`)
    },
  )

  it('navega a la edición sin recargar la página', async () => {
    window.history.replaceState({}, '', '/panel')
    renderCard('draft')

    await userEvent.click(
      screen.getByRole('link', { name: translate('es', 'jobPosting.actions.edit') }),
    )

    expect(window.location.pathname).toBe(
      `/panel/jobs/${postingWithStatus('draft').id}/edit`,
    )
    window.history.replaceState({}, '', '/')
  })

  it('no ofrece editar ni acciones de transición en una vacante cerrada (T-FE-05.04)', () => {
    renderCard('closed')

    expect(
      screen.queryByRole('link', { name: translate('es', 'jobPosting.actions.edit') }),
    ).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('muestra estado, nivel y modalidad traducidos sin traducir el título (T-FE-05.02)', () => {
    renderCard('published')
    const posting = postingWithStatus('published')

    expect(screen.getByRole('heading', { name: posting.title })).toBeInTheDocument()
    expect(
      screen.getByText(translate('es', 'jobPosting.status.published')),
    ).toBeInTheDocument()
    expect(
      screen.getByText(translate('es', 'jobPosting.level.junior')),
    ).toBeInTheDocument()
    expect(
      screen.getByText(translate('es', 'jobPosting.modality.onsite')),
    ).toBeInTheDocument()
  })
})
