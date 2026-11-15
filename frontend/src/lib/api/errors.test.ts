import { describe, expect, it } from 'vitest'
import { API_ERROR_CODES, ApiHttpError, normalizeError } from './errors'

describe('normalizeError', () => {
  it('mapea los 10 códigos estables de la API', () => {
    for (const code of API_ERROR_CODES) {
      const failure = normalizeError(
        new ApiHttpError(400, {
          code,
          message: 'detalle interno que no debe mostrarse',
          fieldErrors: { title: ['required'] },
        }),
      )

      expect(failure.code).toBe(code)
      expect(failure.status).toBe(400)
      expect(failure.fieldErrors).toEqual({ title: ['required'] })
      expect(JSON.stringify(failure)).not.toContain('detalle interno')
    }
  })

  it('normaliza fieldErrors con valores sueltos a listas', () => {
    const failure = normalizeError(
      new ApiHttpError(422, {
        code: 'validation_error',
        fieldErrors: { title: 'required', description: ['too_short'] },
      }),
    )

    expect(failure.fieldErrors).toEqual({
      title: ['required'],
      description: ['too_short'],
    })
  })

  it('devuelve unknown para un código no reconocido', () => {
    const failure = normalizeError(
      new ApiHttpError(500, { code: 'unexpected_code', message: 'interno' }),
    )

    expect(failure.code).toBe('unknown')
    expect(failure.status).toBe(500)
  })

  it('devuelve unknown para un error que no es de la API', () => {
    const failure = normalizeError(new Error('algo roto'))

    expect(failure.code).toBe('unknown')
    expect(failure.status).toBeNull()
    expect(failure.fieldErrors).toBeNull()
  })

  it('trata un fallo de red como network', () => {
    expect(normalizeError(new TypeError('Failed to fetch')).code).toBe('network')
    expect(normalizeError(new DOMException('Aborted', 'AbortError')).code).toBe('network')
  })
})
