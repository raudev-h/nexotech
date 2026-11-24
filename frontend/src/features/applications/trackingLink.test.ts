import { describe, expect, it } from 'vitest'
import { buildTrackingLink, readTrackingToken } from './trackingLink'

describe('buildTrackingLink (T-FE-19.03, CA-B-07-13)', () => {
  it('pone el token en el fragmento de /tracking', () => {
    expect(buildTrackingLink('https://nexotech-3ii.pages.dev', 'abc_DEF-123')).toBe(
      'https://nexotech-3ii.pages.dev/tracking#abc_DEF-123',
    )
  })

  it('no duplica la barra si el origen termina en /', () => {
    expect(buildTrackingLink('http://localhost:5173/', 'tok')).toBe(
      'http://localhost:5173/tracking#tok',
    )
  })

  it('el token nunca va en la ruta ni en la query', () => {
    const url = new URL(buildTrackingLink('https://example.test', 'secret-token'))
    expect(url.pathname).toBe('/tracking')
    expect(url.search).toBe('')
    expect(url.hash).toBe('#secret-token')
  })
})

describe('readTrackingToken (T-FE-19.03, CA-B-08-06)', () => {
  it('sin fragmento no hay token', () => {
    expect(readTrackingToken('')).toBeNull()
  })

  it('un # solo no es un token', () => {
    expect(readTrackingToken('#')).toBeNull()
  })

  it('un fragmento con solo espacios no es un token', () => {
    expect(readTrackingToken('#   ')).toBeNull()
  })

  it('devuelve el token sin el #', () => {
    expect(readTrackingToken('#abc_DEF-123')).toBe('abc_DEF-123')
  })

  it('ida y vuelta con buildTrackingLink', () => {
    const url = new URL(buildTrackingLink('https://example.test', 'xyz-789'))
    expect(readTrackingToken(url.hash)).toBe('xyz-789')
  })
})
