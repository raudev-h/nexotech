import { describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { API_URL } from '../../lib/api'
import { translate } from '../i18n/i18n'
import { I18nProvider } from '../i18n/I18nProvider'
import { RouterProvider } from '../../app/RouterProvider'
import { server } from '../../test/msw/server'
import {
  MOCK_CREDENTIALS,
  MOCK_RATE_LIMITED_EMAIL,
} from '../../test/msw/state'
import {
  readEditorDraft,
  saveEditorDraft,
  type EditorDraftForm,
} from '../job-postings/editorDraftStorage'
import { AuthProvider } from './AuthProvider'
import { LoginPage } from './LoginPage'

const t = (key: Parameters<typeof translate>[1]) => translate('es', key)

const draftForm: EditorDraftForm = {
  title: 'Backend Engineer',
  description: 'A job description long enough to be a draft.',
  level: 'mid',
  modality: 'remote',
  location: '',
  requirements: [{ skillId: '1', kind: 'required' }],
}

function renderAt(pathname: string) {
  window.history.replaceState({}, '', pathname)
  return render(
    <I18nProvider initialLocale="es">
      <RouterProvider>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </RouterProvider>
    </I18nProvider>,
  )
}

async function fillAndSubmit(email: string, password: string) {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText(t('auth.email')), email)
  await user.type(screen.getByLabelText(t('auth.password')), password)
  await user.click(screen.getByRole('button', { name: t('auth.submit') }))
}

describe('LoginPage', () => {
  it('muestra el formato pedido con la invitación a registrarse', () => {
    renderAt('/login')

    expect(
      screen.getByRole('heading', { name: t('auth.loginTitle') }),
    ).toBeInTheDocument()
    expect(screen.getByText(t('auth.welcome'))).toBeInTheDocument()
    expect(screen.getByLabelText(t('auth.email'))).toBeInTheDocument()
    expect(screen.getByLabelText(t('auth.password'))).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: t('auth.rememberMe') })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: t('auth.submit') })).toBeInTheDocument()
    expect(screen.getByText(t('auth.noAccount'))).toBeInTheDocument()
    expect(screen.getByText(t('auth.signup'))).toBeInTheDocument()
  })

  it('marca email y contraseña inválidos sin llamar al servidor', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch')
    renderAt('/login')

    await fillAndSubmit('no-es-email', '123')

    expect(screen.getByText(t('validation.emailInvalid'))).toBeInTheDocument()
    expect(screen.getByText(t('validation.passwordLength'))).toBeInTheDocument()
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('muestra un error genérico con credenciales inválidas y no marca campos', async () => {
    renderAt('/login')

    await fillAndSubmit(MOCK_CREDENTIALS.email, 'contrasena-incorrecta')

    expect(
      await screen.findByText(t('errors.invalidCredentials')),
    ).toBeInTheDocument()
    expect(screen.queryByText(t('validation.emailInvalid'))).not.toBeInTheDocument()
    expect(
      screen.queryByText(t('validation.passwordLength')),
    ).not.toBeInTheDocument()
    expect(screen.queryByText('invalid_credentials')).not.toBeInTheDocument()
  })

  it('autentica con credenciales válidas y redirige al panel', async () => {
    renderAt('/login')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    await waitFor(() => expect(window.location.pathname).toBe('/panel'))
    expect(sessionStorage.getItem('nexotech.session')).not.toBeNull()
    expect(sessionStorage.getItem('nexotech.session')).not.toContain(
      MOCK_CREDENTIALS.password,
    )
  })

  it('restaura un returnTo interno seguro', async () => {
    renderAt('/login?returnTo=%2Fpanel%2Fjobs%2F1%2Fedit')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    await waitFor(() =>
      expect(window.location.pathname).toBe('/panel/jobs/1/edit'),
    )
  })

  it('rechaza returnTo externo y va al panel', async () => {
    renderAt('/login?returnTo=https%3A%2F%2Fexterno')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    await waitFor(() => expect(window.location.pathname).toBe('/panel'))
    expect(window.location.href).not.toContain('externo')
  })

  it('rechaza returnTo de protocolo relativo y va al panel', async () => {
    renderAt('/login?returnTo=%2F%2Fexterno')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    await waitFor(() => expect(window.location.pathname).toBe('/panel'))
  })

  it('avisa de demasiados intentos y deshabilita el envío', async () => {
    renderAt('/login')

    await fillAndSubmit(MOCK_RATE_LIMITED_EMAIL, MOCK_CREDENTIALS.password)

    expect(await screen.findByText(t('errors.tooManyAttempts'))).toBeInTheDocument()
    expect(screen.getByRole('button', { name: t('auth.submit') })).toBeDisabled()
  })

  it('muestra el error de red traducido', async () => {
    server.use(
      http.post(`${API_URL}/v1/auth/login`, () => HttpResponse.error()),
    )
    renderAt('/login')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    expect(await screen.findByText(t('errors.network'))).toBeInTheDocument()
  })

  it('tras el login ofrece recuperar el borrador y vuelve a la edición', async () => {
    saveEditorDraft({
      jobPostingId: '1',
      returnTo: '/panel/jobs/1/edit',
      form: draftForm,
    })
    renderAt('/login?returnTo=%2Fpanel%2Fjobs%2F1%2Fedit')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    expect(await screen.findByText(t('auth.draftFound'))).toBeInTheDocument()
    await userEvent
      .setup()
      .click(screen.getByRole('button', { name: t('auth.restoreDraft') }))

    await waitFor(() =>
      expect(window.location.pathname).toBe('/panel/jobs/1/edit'),
    )
    expect(readEditorDraft('1')).not.toBeNull()
  })

  it('tras el login permite descartar el borrador y vuelve a la edición', async () => {
    saveEditorDraft({
      jobPostingId: '1',
      returnTo: '/panel/jobs/1/edit',
      form: draftForm,
    })
    renderAt('/login?returnTo=%2Fpanel%2Fjobs%2F1%2Fedit')

    await fillAndSubmit(MOCK_CREDENTIALS.email, MOCK_CREDENTIALS.password)

    expect(await screen.findByText(t('auth.draftFound'))).toBeInTheDocument()
    await userEvent
      .setup()
      .click(screen.getByRole('button', { name: t('auth.discardDraft') }))

    await waitFor(() =>
      expect(window.location.pathname).toBe('/panel/jobs/1/edit'),
    )
    expect(readEditorDraft('1')).toBeNull()
  })
})
