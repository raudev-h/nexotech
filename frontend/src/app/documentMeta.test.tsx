import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { saveSession } from '../features/auth/authStorage'
import { LOCALE_STORAGE_KEY, translate, type Locale, type TranslationKey } from '../features/i18n/i18n'
import { MOCK_CREDENTIALS, MOCK_JOB_POSTING_DETAILS, MOCK_TOKEN } from '../test/msw/state'
import App from './App'

const PUBLISHED = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'published')!
const DRAFT = MOCK_JOB_POSTING_DETAILS.find((item) => item.status === 'draft')!

function startSession() {
  saveSession({
    token: MOCK_TOKEN,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
    recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
  })
}

function renderAt(path: string, locale: Locale = 'es') {
  localStorage.setItem(LOCALE_STORAGE_KEY, locale)
  window.history.replaceState({}, '', path)
  return render(<App />)
}

function titled(locale: Locale, page: string) {
  return `${page} | ${translate(locale, 'common.appName')}`
}

afterEach(() => {
  window.history.replaceState({}, '', '/')
  document.title = ''
})

describe('idioma de la página (T-FE-14.02, RNF-FE-01, WCAG 3.1.1)', () => {
  it('<html lang> refleja el idioma activo y cambia con el selector', async () => {
    renderAt('/', 'es')
    expect(document.documentElement.lang).toBe('es')

    const user = userEvent.setup()
    await user.selectOptions(
      screen.getByRole('combobox', { name: translate('es', 'common.language') }),
      'en',
    )

    await waitFor(() => expect(document.documentElement.lang).toBe('en'))
  })

  it('arranca con el idioma guardado', () => {
    renderAt('/', 'en')
    expect(document.documentElement.lang).toBe('en')
  })
})

describe('título por ruta (T-FE-14.03, WCAG 2.4.2)', () => {
  const staticRoutes: [string, TranslationKey, boolean][] = [
    ['/', 'publicJobs.title', false],
    ['/login', 'auth.loginTitle', false],
    ['/panel', 'panel.title', true],
    ['/panel/jobs/new', 'jobPosting.form.createTitle', true],
    [`/panel/jobs/${DRAFT.id}/edit`, 'jobPosting.form.editTitle', true],
    ['/ruta-inexistente', 'common.notFoundTitle', false],
  ]

  for (const locale of ['es', 'en'] as const) {
    it.each(staticRoutes)(`%s tiene su título en ${locale}`, async (path, key, needsSession) => {
      if (needsSession) startSession()
      renderAt(path, locale)

      await waitFor(() => expect(document.title).toBe(titled(locale, translate(locale, key))))
    })

    it(`los detalles usan el título de la vacante en ${locale}`, async () => {
      renderAt(`/jobs/${PUBLISHED.id}`, locale)
      await waitFor(() => expect(document.title).toBe(titled(locale, PUBLISHED.title)))
    })
  }

  it('el detalle del panel usa el título de la vacante', async () => {
    startSession()
    renderAt(`/panel/jobs/${DRAFT.id}`)
    await waitFor(() => expect(document.title).toBe(titled('es', DRAFT.title)))
  })

  it('una vacante pública inexistente se titula «no encontrada»', async () => {
    renderAt('/jobs/10000000-0000-4000-8000-00000000ffff')
    await waitFor(() =>
      expect(document.title).toBe(titled('es', translate('es', 'publicJobs.notFoundTitle'))),
    )
  })

  it('la ruta desconocida muestra un encabezado de página no encontrada', () => {
    renderAt('/ruta-inexistente')
    expect(
      screen.getByRole('heading', { level: 1, name: translate('es', 'common.notFoundTitle') }),
    ).toBeInTheDocument()
  })
})
