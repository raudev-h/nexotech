/**
 * Preferencia de esquema de color (T-FE-15.02).
 *
 * - `system`: no se guarda nada y el `<meta name="color-scheme">` vale
 *   `light dark`, así que la página sigue al sistema operativo.
 * - `light` / `dark`: se guarda tal cual y se fija en el `<meta>`; el CSS lo
 *   lleva a la propiedad `color-scheme` (ver `src/index.css`).
 *
 * `index.html` aplica el valor guardado con un script en línea antes del
 * primer pintado; este módulo mantiene el mismo contrato en tiempo de ejecución.
 */
export const COLOR_SCHEME_STORAGE_KEY = 'nexotech.colorScheme'

export type ColorSchemePreference = 'system' | 'light' | 'dark'
export type ResolvedColorScheme = 'light' | 'dark'

export function isStoredScheme(value: unknown): value is 'light' | 'dark' {
  return value === 'light' || value === 'dark'
}

export function readPreference(): ColorSchemePreference {
  try {
    const stored = localStorage.getItem(COLOR_SCHEME_STORAGE_KEY)
    return isStoredScheme(stored) ? stored : 'system'
  } catch {
    return 'system'
  }
}

export function writePreference(preference: ColorSchemePreference) {
  try {
    if (preference === 'system') {
      localStorage.removeItem(COLOR_SCHEME_STORAGE_KEY)
    } else {
      localStorage.setItem(COLOR_SCHEME_STORAGE_KEY, preference)
    }
  } catch {
    // Sin almacenamiento la preferencia se aplica igual, solo que no persiste.
  }
}

function colorSchemeMeta(): HTMLMetaElement {
  let meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.name = 'color-scheme'
    document.head.append(meta)
  }
  return meta
}

export function applyPreference(preference: ColorSchemePreference) {
  colorSchemeMeta().content = preference === 'system' ? 'light dark' : preference
}

const DARK_QUERY = '(prefers-color-scheme: dark)'

export function systemScheme(): ResolvedColorScheme {
  return typeof window.matchMedia === 'function' && window.matchMedia(DARK_QUERY).matches
    ? 'dark'
    : 'light'
}

/** Avisa cuando cambia el esquema del sistema; devuelve la función para dejar de escuchar. */
export function onSystemSchemeChange(listener: (scheme: ResolvedColorScheme) => void) {
  if (typeof window.matchMedia !== 'function') return () => undefined
  const query = window.matchMedia(DARK_QUERY)
  const handle = () => listener(query.matches ? 'dark' : 'light')
  query.addEventListener('change', handle)
  return () => query.removeEventListener('change', handle)
}
