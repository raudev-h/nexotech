import { describe, expect, it } from 'vitest'
import {
  hasLoginErrors,
  normalizeLoginInput,
  validateLoginForm,
} from './loginValidation'

describe('validación local del login', () => {
  it('normaliza el email a minúsculas y recorta espacios', () => {
    expect(
      normalizeLoginInput({ email: '  Ana@Example.COM ', password: '12345678' }),
    ).toEqual({ email: 'ana@example.com', password: '12345678' })
  })

  it('marca un email inválido', () => {
    const errors = validateLoginForm({ email: 'no-es-email', password: '12345678' })

    expect(errors.email).toBe('validation.emailInvalid')
    expect(hasLoginErrors(errors)).toBe(true)
  })

  it('marca una contraseña fuera de 8 a 128 caracteres', () => {
    expect(validateLoginForm({ email: 'ana@example.com', password: '1234567' }).password).toBe(
      'validation.passwordLength',
    )
    expect(
      validateLoginForm({ email: 'ana@example.com', password: 'a'.repeat(129) })
        .password,
    ).toBe('validation.passwordLength')
  })

  it('acepta los límites de la contraseña', () => {
    expect(validateLoginForm({ email: 'ana@example.com', password: 'a'.repeat(8) })).toEqual({})
    expect(validateLoginForm({ email: 'ana@example.com', password: 'a'.repeat(128) })).toEqual({})
  })

  it('exige email y contraseña', () => {
    const errors = validateLoginForm({ email: '   ', password: '' })

    expect(errors.email).toBe('validation.emailInvalid')
    expect(errors.password).toBe('validation.passwordLength')
    expect(hasLoginErrors(errors)).toBe(true)
  })
})
