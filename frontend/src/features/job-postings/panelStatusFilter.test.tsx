import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { saveSession } from '../auth/authStorage'
import { translate, type TranslationKey } from '../i18n/i18n'
import {
  MOCK_CREDENTIALS,
  MOCK_PANEL_JOB_POSTINGS,
  MOCK_TOKEN,
  transitionMockJobPosting,
} from '../../test/msw/state'
import { panelFiltersFromSearch, searchFromPanelFilters } from './panelFilterParams'

const label = (key: TranslationKey) => translate('es', key)
const byStatus = (status: 'draft' | 'published' | 'closed') =>
  MOCK_PANEL_JOB_POSTINGS.find((item) => item.status === status)!

function renderPanel(url = '/panel') {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function statusGroup() {
  return screen.getByRole('group', { name: label('panel.filter.legend') })
}

function option(key: TranslationKey, count: number) {
  return within(statusGroup()).getByRole('radio', { name: `${label(key)} (${count})` })
}

function cardTitles() {
  return within(document.querySelector<HTMLElement>('[data-route="panel"]')!)
    .queryAllByRole('article')
    .map((card) => within(card).getByRole('heading').textContent)
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('filtro por estado en el panel (T-FE-17.08, CA-04-06)', () => {
  it('muestra cada estado con su recuento y «Todas» marcada por defecto', async () => {
    renderPanel()
    await screen.findByText(byStatus('draft').title)

    expect(option('panel.filter.all', 3)).toBeChecked()
    expect(option('jobPosting.status.draft', 1)).not.toBeChecked()
    expect(option('jobPosting.status.published', 1)).toBeInTheDocument()
    expect(option('jobPosting.status.closed', 1)).toBeInTheDocument()
    expect(cardTitles()).toHaveLength(3)
  })

  it('elegir un estado filtra la lista y lo guarda en la URL sin mover el foco', async () => {
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText(byStatus('draft').title)

    const published = option('jobPosting.status.published', 1)
    await user.click(published)

    expect(window.location.search).toBe('?status=published')
    expect(cardTitles()).toEqual([byStatus('published').title])
    expect(published).toHaveFocus()
  })

  it('al recargar con el estado en la URL lo aplica', async () => {
    renderPanel('/panel?status=closed')

    await waitFor(() => expect(cardTitles()).toEqual([byStatus('closed').title]))
    expect(option('jobPosting.status.closed', 1)).toBeChecked()
  })

  it('«Todas» quita el filtro de la URL', async () => {
    renderPanel('/panel?status=draft')
    const user = userEvent.setup()
    await waitFor(() => expect(cardTitles()).toEqual([byStatus('draft').title]))

    await user.click(option('panel.filter.all', 3))

    expect(window.location.search).toBe('')
    expect(cardTitles()).toHaveLength(3)
  })

  it('se maneja con las flechas del teclado como un grupo de opciones', async () => {
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText(byStatus('draft').title)

    option('panel.filter.all', 3).focus()
    await user.keyboard('{ArrowRight}')

    expect(option('jobPosting.status.draft', 1)).toBeChecked()
    expect(cardTitles()).toEqual([byStatus('draft').title])
  })

  it('un estado sin vacantes muestra un mensaje propio', async () => {
    transitionMockJobPosting(byStatus('published').id, 'closed')
    renderPanel('/panel?status=published')

    expect(await screen.findByText(label('panel.filter.empty'))).toBeInTheDocument()
    expect(cardTitles()).toEqual([])
    expect(option('jobPosting.status.published', 0)).toBeChecked()
    expect(option('jobPosting.status.closed', 2)).toBeInTheDocument()
  })

  it('ignora un estado desconocido en la URL', () => {
    expect(panelFiltersFromSearch('?status=archivada')).toEqual({})
    expect(searchFromPanelFilters({})).toBe('')
    expect(searchFromPanelFilters({ status: 'draft' })).toBe('?status=draft')
  })
})
