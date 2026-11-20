import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import App from '../../app/App'
import { saveSession } from '../auth/authStorage'
import { MOCK_CREDENTIALS, MOCK_TOKEN } from '../../test/msw/state'
import en from '../../locales/en.json'
import es from '../../locales/es.json'
import { findParityIssues } from './i18n'

const ROUTES = [
  '/',
  '/login',
  '/panel',
  '/panel/jobs/new',
  '/panel/jobs/1',
  '/panel/jobs/1/edit',
  '/ruta-inexistente',
]

function renderAt(route: string) {
  if (route.startsWith('/panel')) {
    saveSession({
      token: MOCK_TOKEN,
      expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
      recruiter: { id: '30000000-0000-4000-8000-000000000001', email: MOCK_CREDENTIALS.email },
    })
  }
  window.history.replaceState({}, '', route)
  return render(<App />)
}

describe('cierre de la interfaz bilingüe (T-FE-03)', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it.each(ROUTES)('el selector es accesible en %s', (route) => {
    renderAt(route)

    expect(screen.getByRole('combobox', { name: 'Idioma' })).toBeInTheDocument()
  })

  it('la elección persiste entre visitas', async () => {
    const user = userEvent.setup()
    const first = renderAt('/')

    await user.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')
    first.unmount()

    renderAt('/login')

    expect(screen.getByRole('combobox', { name: 'Language' })).toHaveValue('en')
  })

  it('la paridad de claves está en verde', () => {
    expect(findParityIssues({ es, en })).toEqual([])
  })
})
