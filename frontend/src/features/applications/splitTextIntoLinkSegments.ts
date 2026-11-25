export type TextSegment =
  | { kind: 'text'; value: string }
  | { kind: 'link'; href: string; value: string }

/** Candidatas a URL: empiezan por `http://` o `https://` y llegan hasta un espacio. */
const URL_CANDIDATE = /https?:\/\/[^\s<>"]+/gi
const TRAILING_PUNCTUATION = /[.,;:!?]/

/**
 * Quita del final la puntuación de la frase y los `)` que no abrió la propia URL
 * (D-FE-63): `https://a.dev/x.` → `https://a.dev/x`, `(ver https://a.dev/x)` → sin `)`.
 */
function trimTrailing(candidate: string): string {
  let end = candidate.length
  for (;;) {
    const last = candidate[end - 1]
    if (last === undefined) break
    if (TRAILING_PUNCTUATION.test(last)) {
      end -= 1
      continue
    }
    if (last === ')') {
      const body = candidate.slice(0, end)
      const opened = body.split('(').length - 1
      const closed = body.split(')').length - 1
      if (closed > opened) {
        end -= 1
        continue
      }
    }
    break
  }
  return candidate.slice(0, end)
}

function safeHref(value: string): string | null {
  try {
    const url = new URL(value)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null
    if (url.hostname === '') return null
    return url.href
  } catch {
    return null
  }
}

/**
 * Parte el texto publicado en trozos de texto y enlaces `http(s)` (RF-F6-04.9).
 * Se pinta con nodos de React, nunca como HTML; cualquier otro esquema queda como
 * texto. Unir los `value` reproduce el texto original exacto.
 */
export function splitTextIntoLinkSegments(text: string): TextSegment[] {
  const segments: TextSegment[] = []
  let buffer = ''
  let cursor = 0

  for (const match of text.matchAll(URL_CANDIDATE)) {
    const start = match.index
    const value = trimTrailing(match[0])
    const href = safeHref(value)
    if (href === null) continue

    buffer += text.slice(cursor, start)
    if (buffer !== '') segments.push({ kind: 'text', value: buffer })
    buffer = ''
    segments.push({ kind: 'link', href, value })
    cursor = start + value.length
  }

  buffer += text.slice(cursor)
  if (buffer !== '') segments.push({ kind: 'text', value: buffer })
  return segments
}
