import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { RouterContext, type RouterContextValue } from './routerContext'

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

  useEffect(() => {
    const handlePopState = () => setLocation(currentLocation())
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const navigate = useCallback((to: string, options?: { replace?: boolean }) => {
    if (options?.replace) {
      window.history.replaceState({}, '', to)
    } else {
      window.history.pushState({}, '', to)
    }
    setLocation(locationOf(to))
  }, [])

  const value = useMemo<RouterContextValue>(
    () => ({ pathname: location.pathname, search: location.search, navigate }),
    [location, navigate],
  )

  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>
}
