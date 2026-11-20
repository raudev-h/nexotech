import { createContext } from 'react'

export interface RouterContextValue {
  pathname: string
  /** Query string actual, con `?` inicial o vacía. */
  search: string
  navigate: (to: string, options?: { replace?: boolean }) => void
}

export const RouterContext = createContext<RouterContextValue | null>(null)
