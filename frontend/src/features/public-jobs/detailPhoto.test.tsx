import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { MOCK_JOB_POSTING_DETAILS } from '../../test/msw/state'
import { translate, type TranslationKey } from '../i18n/i18n'

const label = (key: TranslationKey) => translate('es', key)
const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!
const CLOSED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'closed')!

function renderAt(url: string) {
  window.history.replaceState({}, '', url)
  return render(<App />)
}

function detailPage() {
  return document.querySelector<HTMLElement>('[data-route="publicJobDetail"]')!
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
})

describe('detalle público con foto (T-FE-17.06)', () => {
  it('usa la foto «descripcion_vacante» con el tema de foto', async () => {
    renderAt(`/jobs/${PUBLISHED.id}`)
    await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })

    const screenRoot = detailPage().closest('.photo-theme')!
    expect(screenRoot).not.toBeNull()
    expect(screenRoot.querySelector('img')?.getAttribute('src')).toMatch(
      /descripcion-vacante-1672.*\.webp$/,
    )
    expect(screen.queryByRole('combobox', { name: label('theme.label') })).toBeNull()
  })

  it('la foto se encuadra por abajo para que el portátil no se corte', async () => {
    renderAt(`/jobs/${PUBLISHED.id}`)
    await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })

    expect(detailPage().closest('.photo-theme')!.querySelector('img')).toHaveClass('object-bottom')
  })

  it('el detalle va sin caja, con cabecera de banner, velo y medida de lectura (T-FE-17b.06)', async () => {
    renderAt(`/jobs/${PUBLISHED.id}`)
    const heading = await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })

    expect(heading.closest('[data-glass]')).toBeNull()
    expect(heading).toHaveClass('tracking-tight')
    const page = detailPage()
    expect(page.querySelector('[data-pill]')).toHaveTextContent(label('jobPosting.level.junior'))
    expect(within(page).getByRole('list', { name: label('jobPosting.detail.summary') })).toHaveTextContent(
      label('jobPosting.modality.onsite'),
    )
    const description = within(page).getByText(PUBLISHED.description)
    expect(description).toHaveClass('max-w-[65ch]')
    // A la izquierda en escritorio: la derecha de la foto queda a la vista.
    expect(page).toHaveClass('lg:px-10')
    expect(page.closest('.photo-theme')!.querySelector('[data-scrim="left"]')).not.toBeNull()
  })

  it('el aviso de vacante cerrada usa icono y negrita, sin color propio', async () => {
    renderAt(`/jobs/${CLOSED.id}`)
    await screen.findByRole('heading', { level: 1, name: CLOSED.title })

    const notice = screen.getByText(label('publicJobs.closedNotice')).closest('p')!
    expect(notice).toHaveClass('font-semibold')
    expect(notice.querySelector('svg[aria-hidden="true"]')).not.toBeNull()
    expect(notice.className).not.toMatch(/warning/)
  })

  it('«Volver a las vacantes» conserva los filtros con los que se llegó', async () => {
    renderAt(`/jobs/${PUBLISHED.id}?level=junior&skill=postgresql`)
    const user = userEvent.setup()

    const back = await screen.findByRole('link', { name: label('publicJobs.backToList') })
    expect(back).toHaveAttribute('href', '/?level=junior&skill=postgresql')

    await user.click(back)
    expect(window.location.pathname).toBe('/')
    expect(window.location.search).toBe('?level=junior&skill=postgresql')
  })

  it('sin filtros, vuelve a la landing completa', async () => {
    renderAt(`/jobs/${PUBLISHED.id}`)

    expect(
      await screen.findByRole('link', { name: label('publicJobs.backToList') }),
    ).toHaveAttribute('href', '/')
  })

  it('desde la landing filtrada, ida y vuelta mantiene los filtros', async () => {
    renderAt('/?level=junior')
    const user = userEvent.setup()

    await user.click(
      await screen.findByRole('link', {
        name: `${label('publicJobs.viewDescription')} ${PUBLISHED.title}`,
      }),
    )
    await screen.findByRole('heading', { level: 1, name: PUBLISHED.title })
    await user.click(screen.getByRole('link', { name: label('publicJobs.backToList') }))

    expect(window.location.search).toBe('?level=junior')
    expect(screen.getByRole('combobox', { name: label('publicJobs.level') })).toHaveValue('junior')
  })
})

describe('login con fondo optimizado (T-FE-17.07)', () => {
  it('usa la foto del login en WebP dentro del tema de foto y un panel de cristal', async () => {
    renderAt('/login')
    const heading = await screen.findByRole('heading', { level: 1, name: label('auth.loginTitle') })

    const screenRoot = heading.closest('.photo-theme')!
    expect(screenRoot.querySelector('img')?.getAttribute('src')).toMatch(/login-1915.*\.webp$/)
    expect(heading.closest('[data-glass]')).not.toBeNull()
  })
})
