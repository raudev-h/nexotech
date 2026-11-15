import { describe, expect, it } from 'vitest'
import {
  DEFAULT_RETURN_TO,
  getReturnToFromLocation,
  isSafeReturnTo,
  resolveReturnTo,
} from './returnTo'

describe('returnTo seguro', () => {
  it('acepta rutas internas del panel', () => {
    expect(resolveReturnTo('/panel/jobs/1/edit')).toBe('/panel/jobs/1/edit')
    expect(resolveReturnTo('/panel')).toBe('/panel')
  })

  it('rechaza URLs externas y protocolo relativo', () => {
    expect(resolveReturnTo('https://externo')).toBe(DEFAULT_RETURN_TO)
    expect(resolveReturnTo('//externo')).toBe(DEFAULT_RETURN_TO)
    expect(resolveReturnTo('javascript:alert(1)')).toBe(DEFAULT_RETURN_TO)
    expect(resolveReturnTo('/panel/../../externo')).toBe(DEFAULT_RETURN_TO)
  })

  it('usa /panel cuando no hay valor', () => {
    expect(resolveReturnTo(null)).toBe(DEFAULT_RETURN_TO)
    expect(resolveReturnTo(undefined)).toBe(DEFAULT_RETURN_TO)
    expect(resolveReturnTo('')).toBe(DEFAULT_RETURN_TO)
  })

  it('solo considera seguras las rutas /panel', () => {
    expect(isSafeReturnTo('/panel/jobs/2')).toBe(true)
    expect(isSafeReturnTo('/login')).toBe(false)
    expect(isSafeReturnTo('https://externo')).toBe(false)
  })

  it('lee returnTo de la query de la ubicación', () => {
    window.history.replaceState(
      {},
      '',
      '/login?returnTo=%2Fpanel%2Fjobs%2F9%2Fedit',
    )

    expect(getReturnToFromLocation()).toBe('/panel/jobs/9/edit')
  })
})
