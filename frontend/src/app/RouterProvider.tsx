import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { RouterContext, type NavigateOptions, type RouterContextValue } from './routerContext'
import { withViewTransition } from './viewTransition'

interface RouterProviderProps {
  children: ReactNode
  initialPath?: string
}

interface Location {
  pathname: string
  search: string
  state: unknown
}

/** Las entradas sin estado guardan `{}` (comportamiento previo); se exponen como `null`. */
function stateOf(raw: unknown): unknown {
  if (raw === null || raw === undefined) {
    return null
  }
  if (typeof raw === 'object' && Object.keys(raw).length === 0) {
    return null
  }
  return raw
}

function currentLocation(): Location {
  if (typeof window === 'undefined') {
    return { pathname: '/', search: '', state: null }
  }
  return {
    pathname: window.location.pathname,
    search: window.location.search,
    state: stateOf(window.history.state),
  }
}

function locationOf(to: string, state: unknown = null): Location {
  if (typeof window === 'undefined') {
    const [pathname = '/', query] = to.split('?')
    return { pathname, search: query ? `?${query}` : '', state: stateOf(state) }
  }
  const url = new URL(to, window.location.origin)
  return { pathname: url.pathname, search: url.search, state: stateOf(state) }
}

export function RouterProvider({ children, initialPath }: RouterProviderProps) {
  const [location, setLocation] = useState<Location>(() =>
    initialPath ? locationOf(initialPath) : currentLocation(),
  )

  // Ruta pintada ahora: decide si el cambio se anima (landing ↔ detalle).
  const pathnameRef = useRef(location.pathname)
  useEffect(() => {
    pathnameRef.current = location.pathname
  }, [location.pathname])

  useEffect(() => {
    const handlePopState = () => {
      const next = currentLocation()
      withViewTransition(pathnameRef.current, next.pathname, () => setLocation(next))
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const navigate = useCallback((to: string, options?: NavigateOptions) => {
    const next = locationOf(to, options?.state)
    const historyState = options?.state ?? {}
    withViewTransition(pathnameRef.current, next.pathname, () => {
      if (options?.replace) {
        window.history.replaceState(historyState, '', to)
      } else {
        window.history.pushState(historyState, '', to)
      }
      setLocation(next)
    })
  }, [])

  const value = useMemo<RouterContextValue>(
    () => ({
      pathname: location.pathname,
      search: location.search,
      state: location.state,
      navigate,
    }),
    [location, navigate],
  )

  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>
}
