import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'
import App from '../../app/App'
import { API_URL } from '../../lib/api'
import { API_ERROR_CODES, type ApiErrorCode } from '../../lib/api/errors'
import { server } from '../../test/msw/server'
import { MOCK_CREDENTIALS } from '../../test/msw/state'
import { ERROR_MESSAGE_CODES, ERROR_MESSAGE_KEYS, errorMessageKey } from './errorMessages'
import { translate } from './i18n'

/** Código HTTP verosímil para cada `code`; el mapeo no depende del status. */
const STATUS_BY_CODE: Record<ApiErrorCode, number> = {
  invalid_credentials: 401,
  authentication_required: 401,
  too_many_attempts: 429,
  validation_error: 422,
  html_not_allowed: 422,
  job_opening_not_found: 404,
  job_opening_not_editable: 409,
  job_opening_not_deletable: 409,
  invalid_status_transition: 409,
  invalid_job_requirements: 422,
  service_unavailable: 503,
  analysis_not_relaunchable: 409,
  application_has_no_accounts: 409,
  too_many_ownership_checks: 429,
  application_requires_evidence_source: 422,
  repo_analysis_consent_required: 422,
  invalid_declared_skills: 422,
  invalid_code_host_accounts: 422,
  code_host_unavailable: 503,
  application_already_exists: 409,
  job_opening_not_accepting_applications: 409,
  application_not_found: 404,
  invalid_stage_transition: 409,
  rejection_reason_required: 422,
  feedback_already_published: 409,
  feedback_has_edits: 409,
  application_not_rejected: 409,
}

/** Texto interno del backend: nunca debe llegar a la pantalla (CA-10-06). */
function internalMessage(code: string): string {
  return `MENSAJE_INTERNO_DEL_BACKEND_${code}`
}

describe('mapeo de todos los errores (T-FE-12.01, CA-10-06)', () => {
  it('cubre los 27 code del contrato (11 de 001, 10 de 002, 3 de 003 y 3 de 005) más network, unknown y sessionExpired (T-FE-33, T-FE-104)', () => {
    expect(API_ERROR_CODES).toHaveLength(27)
    expect([...ERROR_MESSAGE_CODES].sort()).toEqual(
      [...API_ERROR_CODES, 'network', 'unknown', 'sessionExpired'].sort(),
    )
  })

  it.each(ERROR_MESSAGE_CODES)('%s tiene clave con texto en ambos idiomas', (code) => {
    const key = ERROR_MESSAGE_KEYS[code]

    expect(key.startsWith('errors.')).toBe(true)
    for (const locale of ['es', 'en'] as const) {
      const text = translate(locale, key)
      expect(text).not.toBe(key)
      expect(text.trim()).not.toBe('')
    }
  })

  it('cada code tiene un texto propio y no reutiliza el genérico', () => {
    const keys = ERROR_MESSAGE_CODES.map((code) => ERROR_MESSAGE_KEYS[code])
    expect(new Set(keys).size).toBe(keys.length)
  })

  it.each([
    ['analysis_not_relaunchable', 'errors.analysisNotRelaunchable'],
    ['application_has_no_accounts', 'errors.applicationHasNoAccounts'],
    ['too_many_ownership_checks', 'errors.tooManyOwnershipChecks'],
  ] as const)('el código nuevo %s usa su clave propia (T-FE-33)', (code, key) => {
    expect(errorMessageKey(code)).toBe(key)
  })

  it.each([
    ['feedback_already_published', 'errors.feedbackAlreadyPublished'],
    ['feedback_has_edits', 'errors.feedbackHasEdits'],
    ['application_not_rejected', 'errors.applicationNotRejected'],
  ] as const)('T-FE-104 el código de F6 %s usa su clave propia', (code, key) => {
    expect(errorMessageKey(code)).toBe(key)
  })

  it('un code desconocido cae en errors.unknown', () => {
    expect(errorMessageKey('no_existe')).toBe('errors.unknown')
  })

  it('un code fuera de los admitidos en un contexto cae en errors.unknown', () => {
    expect(errorMessageKey('job_opening_not_found', ['network'])).toBe('errors.unknown')
    expect(errorMessageKey('network', ['network'])).toBe('errors.network')
  })

  it.each(API_ERROR_CODES)(
    'el login nunca renderiza el message del backend para %s',
    async (code) => {
      server.use(
        http.post(`${API_URL}/v1/auth/login`, () =>
          HttpResponse.json(
            { code, message: internalMessage(code) },
            { status: STATUS_BY_CODE[code] },
          ),
        ),
      )
      window.history.replaceState({}, '', '/login')
      render(<App />)
      const user = userEvent.setup()

      await user.type(
        await screen.findByLabelText(translate('es', 'auth.email')),
        MOCK_CREDENTIALS.email,
      )
      await user.type(
        screen.getByLabelText(translate('es', 'auth.password')),
        MOCK_CREDENTIALS.password,
      )
      await user.click(screen.getByRole('button', { name: translate('es', 'auth.submit') }))

      const alert = await screen.findByRole('alert')
      expect(alert.textContent?.trim()).not.toBe('')
      expect(document.body).not.toHaveTextContent(internalMessage(code))
    },
  )

  it.each(API_ERROR_CODES)(
    'la landing nunca renderiza el message del backend para %s',
    async (code) => {
      server.use(
        http.get(`${API_URL}/v1/job-openings`, () =>
          HttpResponse.json(
            { code, message: internalMessage(code) },
            { status: STATUS_BY_CODE[code] },
          ),
        ),
      )
      window.history.replaceState({}, '', '/')
      render(<App />)

      await waitFor(() => expect(screen.getByRole('alert')).toBeInTheDocument())
      expect(document.body).not.toHaveTextContent(internalMessage(code))
    },
  )
})
