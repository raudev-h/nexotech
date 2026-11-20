import { useRef } from 'react'
import { AuthProvider } from '../features/auth/AuthProvider'
import { I18nProvider } from '../features/i18n/I18nProvider'
import { AppRoutes } from './AppRoutes'
import { isPhotoRoute } from './photoRoutes'
import { RouterProvider } from './RouterProvider'
import { matchRoute } from './routes'
import { SiteFooter } from './SiteFooter'
import { SiteHeader } from './SiteHeader'
import { MAIN_CONTENT_ID, SkipLink } from './SkipLink'
import { useRouteFocus } from './useRouteFocus'
import { useRouter } from './useRouter'

function AppShell() {
  const { pathname } = useRouter()
  const routeId = matchRoute(pathname).route.id
  // Login (y en la Fase 17 landing y detalle): siempre aspecto de foto, sin selector de tema.
  const overPhoto = isPhotoRoute(routeId)
  const mainRef = useRef<HTMLElement>(null)
  const announcement = useRouteFocus(mainRef)

  return (
    <div className="relative flex min-h-screen flex-col bg-canvas text-fg">
      <SkipLink />
      <SiteHeader routeId={routeId} overPhoto={overPhoto} />
      <main
        ref={mainRef}
        id={MAIN_CONTENT_ID}
        tabIndex={-1}
        className={overPhoto ? 'flex-1 outline-none' : 'flex-1 p-4 outline-none'}
        data-testid="app-shell"
      >
        <AppRoutes />
      </main>
      <SiteFooter overPhoto={overPhoto} />
      {/* Única región educada para anunciar la página tras navegar (T-FE-14.04). */}
      <div
        data-testid="route-announcer"
        aria-live="polite"
        aria-atomic="true"
        className="sr-only"
      >
        {announcement}
      </div>
    </div>
  )
}

function App() {
  return (
    <I18nProvider>
      <RouterProvider>
        <AuthProvider>
          <AppShell />
        </AuthProvider>
      </RouterProvider>
    </I18nProvider>
  )
}

export default App
