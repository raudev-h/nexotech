import { describe, expect, it } from 'vitest'
import {
  countFeedbackCharacters,
  FEEDBACK_MAX_CHARACTERS,
  validateFeedbackText,
} from './validateFeedbackText'

describe('countFeedbackCharacters (T-FE-109)', () => {
  it('cuenta puntos de código, no unidades UTF-16', () => {
    expect(countFeedbackCharacters('hola')).toBe(4)
    expect(countFeedbackCharacters('🚀')).toBe(1)
    expect('🚀'.length).toBe(2)
  })

  it('el límite es 8000', () => {
    expect(FEEDBACK_MAX_CHARACTERS).toBe(8000)
  })
})

describe('validateFeedbackText (T-FE-109)', () => {
  it.each<[string, string, ReturnType<typeof validateFeedbackText>]>([
    ['vacío', '', 'empty'],
    ['solo espacios y saltos', '   \n', 'empty'],
    ['8 001 puntos de código', 'a'.repeat(8001), 'tooLong'],
    ['con el carácter nulo', 'hola\u0000mundo', 'nullCharacter'],
  ])('CA-F6-04-02 texto %s → %s', (_label, text, issue) => {
    expect(validateFeedbackText(text)).toBe(issue)
  })

  it('CA-F6-04-02 8 000 emojis (16 000 unidades UTF-16) son válidos', () => {
    const text = '😀'.repeat(8000)
    expect(text.length).toBeGreaterThan(8000)
    expect(validateFeedbackText(text)).toBeNull()
  })

  it('CA-F6-04-02 el HTML lo decide el servidor: <b>hola</b> pasa', () => {
    expect(validateFeedbackText('<b>hola</b>')).toBeNull()
  })

  it('un texto normal es válido', () => {
    expect(validateFeedbackText('Gracias por postularte.')).toBeNull()
  })
})
