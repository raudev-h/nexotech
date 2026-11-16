import type { TranslationKey } from '../i18n/i18n'

export interface LoginInput {
  email: string
  password: string
}

export type LoginValidationErrors = Partial<
  Record<'email' | 'password', TranslationKey>
>

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const MIN_PASSWORD_LENGTH = 8
const MAX_PASSWORD_LENGTH = 128

export function normalizeLoginInput(input: LoginInput): LoginInput {
  return {
    email: input.email.trim().toLowerCase(),
    password: input.password,
  }
}

export function validateLoginForm(input: LoginInput): LoginValidationErrors {
  const normalized = normalizeLoginInput(input)
  const errors: LoginValidationErrors = {}

  if (!EMAIL_PATTERN.test(normalized.email)) {
    errors.email = 'validation.emailInvalid'
  }

  if (
    normalized.password.length < MIN_PASSWORD_LENGTH ||
    normalized.password.length > MAX_PASSWORD_LENGTH
  ) {
    errors.password = 'validation.passwordLength'
  }

  return errors
}

export function hasLoginErrors(errors: LoginValidationErrors): boolean {
  return Object.keys(errors).length > 0
}
