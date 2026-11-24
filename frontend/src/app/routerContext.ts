import { createContext } from 'react'

export interface NavigateOptions {
  replace?: boolean
  /** Se guarda en `history.state` de la entrada nueva (D-FE-47). */
  state?: unknown
}

export interface RouterContextValue {
  pathname: string
  /** Query string actual, con `?` inicial o vacía. */
  search: string
  /** Estado de la entrada actual del historial, o `null` si no tiene. */
  state: unknown
  navigate: (to: string, options?: NavigateOptions) => void
}

export const RouterContext = createContext<RouterContextValue | null>(null)
