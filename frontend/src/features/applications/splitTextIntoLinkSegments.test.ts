import { describe, expect, it } from 'vitest'
import { splitTextIntoLinkSegments, type TextSegment } from './splitTextIntoLinkSegments'

function joined(segments: TextSegment[]): string {
  return segments.map((segment) => segment.value).join('')
}

describe('splitTextIntoLinkSegments (T-FE-112)', () => {
  it('CA-F6-04-09 deja fuera el punto final de la URL', () => {
    expect(splitTextIntoLinkSegments('Mira https://ejemplo.dev/curso.')).toEqual([
      { kind: 'text', value: 'Mira ' },
      { kind: 'link', href: 'https://ejemplo.dev/curso', value: 'https://ejemplo.dev/curso' },
      { kind: 'text', value: '.' },
    ])
  })

  it('CA-F6-04-09 deja fuera el paréntesis de cierre sin pareja', () => {
    expect(splitTextIntoLinkSegments('(ver https://a.dev/x)')).toEqual([
      { kind: 'text', value: '(ver ' },
      { kind: 'link', href: 'https://a.dev/x', value: 'https://a.dev/x' },
      { kind: 'text', value: ')' },
    ])
  })

  it('CA-F6-04-09 conserva un paréntesis con pareja dentro de la URL', () => {
    const url = 'https://es.wikipedia.org/wiki/Python_(lenguaje)'
    expect(splitTextIntoLinkSegments(`Lee ${url}.`)).toEqual([
      { kind: 'text', value: 'Lee ' },
      { kind: 'link', href: url, value: url },
      { kind: 'text', value: '.' },
    ])
  })

  it('CA-F6-04-09 http:// sin dominio queda como texto', () => {
    expect(splitTextIntoLinkSegments('falta http:// aquí')).toEqual([
      { kind: 'text', value: 'falta http:// aquí' },
    ])
  })

  it.each([
    'javascript:alert(1)',
    'data:text/html,<script>alert(1)</script>',
    'ftp://ejemplo.dev/archivo',
  ])('CA-F6-04-09 %s queda como texto', (text) => {
    const segments = splitTextIntoLinkSegments(`antes ${text} después`)
    expect(segments.every((segment) => segment.kind === 'text')).toBe(true)
    expect(joined(segments)).toBe(`antes ${text} después`)
  })

  it('CA-F6-04-09 enlaza http además de https', () => {
    expect(splitTextIntoLinkSegments('http://a.dev')).toEqual([
      { kind: 'link', href: 'http://a.dev/', value: 'http://a.dev' },
    ])
  })

  it('CA-F6-04-09 un texto sin URLs da un único segmento', () => {
    expect(splitTextIntoLinkSegments('Hola,\nsin enlaces.')).toEqual([
      { kind: 'text', value: 'Hola,\nsin enlaces.' },
    ])
  })

  it('CA-F6-04-09 unir los value reproduce el texto original exacto', () => {
    const text =
      'Gracias.\n\nRecursos: https://a.dev/x, (ver https://b.dev/y) y http://c.dev!\nFin: https://d.dev/z?q=1;'
    const segments = splitTextIntoLinkSegments(text)
    expect(joined(segments)).toBe(text)
    expect(segments.filter((segment) => segment.kind === 'link')).toHaveLength(4)
  })

  it('un texto vacío da una lista vacía', () => {
    expect(splitTextIntoLinkSegments('')).toEqual([])
  })
})
