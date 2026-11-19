import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { focusFirstInvalid } from '../../components/ui/focusFirstInvalid'
import { normalizeError, type ApiFailure } from '../../lib/api/errors'
import { errorMessageKey, type ErrorMessageCode } from '../i18n/errorMessages'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { useAuth } from './useAuth'
import {
  hasLoginErrors,
  normalizeLoginInput,
  validateLoginForm,
  type LoginValidationErrors,
} from './loginValidation'

const LOGIN_ERROR_CODES = [
  'invalid_credentials',
  'too_many_attempts',
  'authentication_required',
  'validation_error',
  'service_unavailable',
  'network',
] as const satisfies readonly ErrorMessageCode[]

function loginErrorKey(failure: ApiFailure): TranslationKey {
  return errorMessageKey(failure.code, LOGIN_ERROR_CODES)
}

const inputClasses =
  'rounded-lg border border-white/25 bg-slate-950/40 px-3 py-2 text-slate-100 outline-none transition focus:border-blue-300 focus:ring-2 focus:ring-blue-300/40'

export function LoginForm() {
  const { t } = useTranslation()
  const { login } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [rememberMe, setRememberMe] = useState(false)
  const [fieldErrors, setFieldErrors] = useState<LoginValidationErrors>({})
  const [formError, setFormError] = useState<TranslationKey | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [locked, setLocked] = useState(false)
  const formRef = useRef<HTMLFormElement>(null)
  // Cada envío fallido por validación pide mover el foco al primer error.
  const [focusRequest, setFocusRequest] = useState(0)

  useEffect(() => {
    if (focusRequest > 0) focusFirstInvalid(formRef.current)
  }, [focusRequest])

  const disabled = submitting || locked

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (disabled) {
      return
    }

    const input = normalizeLoginInput({ email, password })
    const errors = validateLoginForm(input)

    setFieldErrors(errors)
    setFormError(null)

    if (hasLoginErrors(errors)) {
      setFocusRequest((count) => count + 1)
      return
    }

    setSubmitting(true)

    try {
      await login(input)
    } catch (error) {
      const failure = normalizeError(error)
      setFormError(loginErrorKey(failure))

      if (failure.code === 'too_many_attempts') {
        setLocked(true)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form ref={formRef} noValidate onSubmit={handleSubmit} className="flex flex-col gap-4">
      <Field
        id="login-email"
        label={t('auth.email')}
        error={fieldErrors.email ? t(fieldErrors.email) : null}
      >
        <input
          id="login-email"
          name="email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          aria-invalid={Boolean(fieldErrors.email)}
          className={inputClasses}
        />
      </Field>

      <Field
        id="login-password"
        label={t('auth.password')}
        error={fieldErrors.password ? t(fieldErrors.password) : null}
      >
        <input
          id="login-password"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          aria-invalid={Boolean(fieldErrors.password)}
          className={inputClasses}
        />
      </Field>

      <label className="flex items-center gap-2 text-sm text-slate-200">
        <input
          type="checkbox"
          checked={rememberMe}
          onChange={(event) => setRememberMe(event.target.checked)}
          className="h-4 w-4 rounded border-white/30 bg-slate-950/40"
        />
        {t('auth.rememberMe')}
      </label>

      {formError ? <FormError>{t(formError)}</FormError> : null}

      <Button type="submit" disabled={disabled} className="w-full">
        {submitting ? t('auth.submitting') : t('auth.submit')}
      </Button>

      <p className="text-center text-sm text-slate-300">
        {t('auth.noAccount')}{' '}
        <span className="font-semibold text-blue-200">{t('auth.signup')}</span>
      </p>
    </form>
  )
}
