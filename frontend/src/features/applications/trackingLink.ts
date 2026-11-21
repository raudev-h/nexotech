/**
 * Enlace privado de seguimiento (spec 002 §7). El token va en el fragmento
 * (`#`), que el navegador no envía al servidor ni en la cabecera `Referer`.
 */
export function buildTrackingLink(origin: string, token: string): string {
  return `${origin.replace(/\/+$/, '')}/tracking#${token}`
}

/** Token del fragmento (`location.hash`), o `null` si no hay ninguno. */
export function readTrackingToken(hash: string): string | null {
  const token = hash.replace(/^#/, '').trim()
  return token === '' ? null : token
}
