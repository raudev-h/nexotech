import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { translate } from '../features/i18n/i18n'
import { MOCK_JOB_POSTING_DETAILS } from '../test/msw/state'
import App from './App'

const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!

function announcer() {
  const region = document.querySelector<HTMLElement>('[data-testid="route-announcer"]')
  if (!region) throw new Error('Falta la región de anuncios de navegación')
  return region
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('foco y anuncio al navegar (T-FE-14.04, RNF-FE-05)', () => {
  it('hay una única región polite de anuncios de navegación, vacía al cargar', () => {
    window.history.replaceState({}, '', '/')
    render(<App />)

    const region = announcer()
    expect(region).toHaveAttribute('aria-live', 'polite')
    expect(region).toHaveAttribute('aria-atomic', 'true')
    expect(region).toHaveTextContent('')
    expect(document.querySelectorAll('[data-testid="route-announcer"]')).toHaveLength(1)
  })

  it('la carga inicial no roba el foco', async () => {
    window.history.replaceState({}, '', '/')
    render(<App />)

    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    expect(document.activeElement).toBe(document.body)
  })

  it('la carga inicial tampoco roba el foco en StrictMode (efectos dobles en desarrollo)', async () => {
    window.history.replaceState({}, '', '/')
    render(
      <StrictMode>
        <App />
      </StrictMode>,
    )

    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(document.activeElement).toBe(document.body)
    expect(announcer()).toHaveTextContent('')
  })

  it('al navegar a otra página el foco va a su h1 y se anuncia', async () => {
    window.history.replaceState({}, '', '/')
    render(<App />)
    const user = userEvent.setup()

    const card = (await screen.findByRole('heading', { level: 2, name: PUBLISHED.title }))
      .closest('article') as HTMLElement
    await user.click(
      within(card).getByRole('link', {
        name: `${translate('es', 'publicJobs.viewDescription')} ${PUBLISHED.title}`,
      }),
    )

    const heading = await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })
    await waitFor(() => expect(heading).toHaveFocus())
    expect(heading).toHaveAttribute('tabindex', '-1')
    await waitFor(() => expect(announcer()).toHaveTextContent(PUBLISHED.title))
  })

  it('al volver al listado el foco va a su h1', async () => {
    window.history.replaceState({}, '', `/jobs/${PUBLISHED.id}`)
    render(<App />)
    const user = userEvent.setup()

    await user.click(
      await screen.findByRole('link', { name: translate('es', 'publicJobs.backToList') }),
    )

    const heading = await screen.findByRole('heading', {
      level: 1,
      name: translate('es', 'publicJobs.title'),
    })
    await waitFor(() => expect(heading).toHaveFocus())
    await waitFor(() =>
      expect(announcer()).toHaveTextContent(translate('es', 'publicJobs.title')),
    )
  })

  it('cambiar un filtro (solo la query) no mueve el foco', async () => {
    window.history.replaceState({}, '', '/')
    render(<App />)
    const user = userEvent.setup()
    await screen.findByRole('heading', { level: 2, name: PUBLISHED.title })

    const level = screen.getByRole('combobox', { name: translate('es', 'publicJobs.level') })
    await user.selectOptions(level, 'senior')

    await waitFor(() => expect(window.location.search).toBe('?level=senior'))
    expect(level).toHaveFocus()
    expect(announcer()).toHaveTextContent('')
  })
})
