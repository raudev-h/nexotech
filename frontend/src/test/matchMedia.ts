/**
 * `matchMedia` controlable para jsdom, que no lo implementa. Simula las
 * preferencias del sistema que usa la interfaz (esquema de color y movimiento
 * reducido) y avisa a los oyentes de `change` cuando cambian.
 */
type Listener = (event: MediaQueryListEvent) => void

const state = {
  colorScheme: 'light' as 'light' | 'dark',
  reducedMotion: false,
  /** Ancho del viewport simulado: escritorio por defecto. */
  viewportWidth: 1280,
}

const lists = new Set<{ query: string; listeners: Set<Listener> }>()

function matches(query: string): boolean {
  if (query.includes('prefers-color-scheme: dark')) return state.colorScheme === 'dark'
  if (query.includes('prefers-color-scheme: light')) return state.colorScheme === 'light'
  if (query.includes('prefers-reduced-motion: reduce')) return state.reducedMotion
  if (query.includes('prefers-reduced-motion: no-preference')) return !state.reducedMotion
  const minWidth = /min-width:\s*([\d.]+)(rem|px)/.exec(query)
  if (minWidth?.[1]) {
    const px = Number(minWidth[1]) * (minWidth[2] === 'rem' ? 16 : 1)
    return state.viewportWidth >= px
  }
  return false
}

function notify() {
  for (const entry of lists) {
    const event = { matches: matches(entry.query), media: entry.query } as MediaQueryListEvent
    for (const listener of entry.listeners) listener(event)
  }
}

export function installMatchMedia() {
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    writable: true,
    value: (query: string): MediaQueryList => {
      const entry = { query, listeners: new Set<Listener>() }
      lists.add(entry)
      return {
        media: query,
        get matches() {
          return matches(query)
        },
        onchange: null,
        addEventListener: (_type: string, listener: Listener) => entry.listeners.add(listener),
        removeEventListener: (_type: string, listener: Listener) =>
          entry.listeners.delete(listener),
        addListener: (listener: Listener) => entry.listeners.add(listener),
        removeListener: (listener: Listener) => entry.listeners.delete(listener),
        dispatchEvent: () => true,
      } as unknown as MediaQueryList
    },
  })
}

export function setSystemColorScheme(scheme: 'light' | 'dark') {
  state.colorScheme = scheme
  notify()
}

export function setReducedMotion(reduce: boolean) {
  state.reducedMotion = reduce
  notify()
}

export function setViewportWidth(width: number) {
  state.viewportWidth = width
  notify()
}

export function resetMatchMedia() {
  state.colorScheme = 'light'
  state.reducedMotion = false
  state.viewportWidth = 1280
  lists.clear()
}
