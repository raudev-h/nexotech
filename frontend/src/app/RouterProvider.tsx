import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { RouterContext, type RouterContextValue } from './routerContext'

interface RouterProviderProps {
  children: ReactNode
  initialPath?: string
}

function currentPathname() {
  return typeof window === 'undefined' ? '/' : window.location.pathname
}

function pathnameOf(to: string) {
  if (typeof window === 'undefined') {
    return to.split('?')[0] ?? '/'
  }
  return new URL(to, window.location.origin).pathname
}

export function RouterProvider({ children, initialPath }: RouterProviderProps) {
  const [pathname, setPathname] = useState(() => initialPath ?? currentPathname())

  useEffect(() => {
    const handlePopState = () => setPathname(currentPathname())
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  const navigate = useCallback((to: string, options?: { replace?: boolean }) => {
    if (options?.replace) {
      window.history.replaceState({}, '', to)
    } else {
      window.history.pushState({}, '', to)
    }
    setPathname(pathnameOf(to))
  }, [])

  const value = useMemo<RouterContextValue>(
    () => ({ pathname, navigate }),
    [pathname, navigate],
  )

  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>
}
