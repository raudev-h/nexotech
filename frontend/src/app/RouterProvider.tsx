import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { RouterContext, type RouterContextValue } from './routerContext'
import { withViewTransition } from './viewTransition'

interface RouterProviderProps {
  children: ReactNode
  initialPath?: string
}

interface Location {
  pathname: string
  search: string
}

function currentLocation(): Location {
  if (typeof window === 'undefined') {
    return { pathname: '/', search: '' }
  }
  return { pathname: window.location.pathname, search: window.location.search }
}

function locationOf(to: string): Location {
  if (typeof window === 'undefined') {
    const [pathname = '/', query] = to.split('?')
    return { pathname, search: query ? `?${query}` : '' }
  }
  const url = new URL(to, window.location.origin)
  return { pathname: url.pathname, search: url.search }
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

  const navigate = useCallback((to: string, options?: { replace?: boolean }) => {
    const next = locationOf(to)
    withViewTransition(pathnameRef.current, next.pathname, () => {
      if (options?.replace) {
        window.history.replaceState({}, '', to)
      } else {
        window.history.pushState({}, '', to)
      }
      setLocation(next)
    })
  }, [])

  const value = useMemo<RouterContextValue>(
    () => ({ pathname: location.pathname, search: location.search, navigate }),
    [location, navigate],
  )

  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>
}
