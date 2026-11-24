import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { describe, expect, it } from 'vitest'

/**
 * Cabeceras de la página de seguimiento en Cloudflare Pages (T-FE-19.08,
 * CA-B-08-07, RNF-FE-10, RNF-FE-11). Se lee `public/_headers` como texto: cada
 * bloque empieza con una ruta a principio de línea y sus cabeceras van sangradas.
 */
const HEADERS_PATH = resolve(cwd(), 'public', '_headers')

function headersFor(path: string): Record<string, string> {
  const lines = readFileSync(HEADERS_PATH, 'utf8').replace(/\r\n/g, '\n').split('\n')
  const headers: Record<string, string> = {}
  let inBlock = false

  for (const line of lines) {
    if (line.trim() === '' || line.trimStart().startsWith('#')) continue
    if (!/^\s/.test(line)) {
      inBlock = line.trim() === path
      continue
    }
    if (inBlock) {
      const separator = line.indexOf(':')
      headers[line.slice(0, separator).trim().toLowerCase()] = line.slice(separator + 1).trim()
    }
  }

  return headers
}

/**
 * Plan B (`docker compose up`): nginx no lee `_headers`, así que las mismas
 * cabeceras van en `nginx.conf` (T-FE-19.09, A-FE-01).
 */
const NGINX_PATH = resolve(cwd(), 'nginx.conf')

function nginxLocation(signature: string): string {
  const config = readFileSync(NGINX_PATH, 'utf8').replace(/\r\n/g, '\n')
  const start = config.indexOf(`location ${signature} {`)
  if (start === -1) return ''
  return config.slice(start, config.indexOf('}', start) + 1)
}

describe('nginx.conf (T-FE-19.09, CA-B-08-07)', () => {
  const tracking = nginxLocation('= /tracking')

  it('tiene un bloque exacto para /tracking', () => {
    expect(tracking).not.toBe('')
  })

  it('/tracking no envía Referer (RNF-FE-10)', () => {
    expect(tracking).toMatch(/add_header\s+Referrer-Policy\s+"no-referrer"\s+always;/)
  })

  it('/tracking no se indexa (RNF-FE-11)', () => {
    expect(tracking).toMatch(/add_header\s+X-Robots-Tag\s+"noindex"\s+always;/)
  })

  it('sirve la SPA sin redirección interna, que perdería las cabeceras', () => {
    expect(tracking).toMatch(/try_files\s+\/index\.html\s+=404;/)
    expect(tracking).not.toContain('$uri')
  })

  it('no afecta al resto de rutas: la landing sí se indexa (RNF-FE-08)', () => {
    expect(nginxLocation('/')).not.toContain('X-Robots-Tag')
  })
})

describe('public/_headers (T-FE-19.08, CA-B-08-07)', () => {
  it('existe', () => {
    expect(existsSync(HEADERS_PATH)).toBe(true)
  })

  it('/tracking no envía Referer (RNF-FE-10)', () => {
    expect(headersFor('/tracking')['referrer-policy']).toBe('no-referrer')
  })

  it('/tracking no se indexa (RNF-FE-11)', () => {
    expect(headersFor('/tracking')['x-robots-tag']).toBe('noindex')
  })

  it('no afecta a la landing: las vacantes públicas sí se indexan (RNF-FE-08)', () => {
    expect(headersFor('/')['x-robots-tag']).toBeUndefined()
  })
})
