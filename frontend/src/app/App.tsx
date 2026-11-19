import { useRef } from 'react'
import { LanguageSelector } from '../components/ui/LanguageSelector'
import { AuthProvider } from '../features/auth/AuthProvider'
import { I18nProvider } from '../features/i18n/I18nProvider'
import { AppRoutes } from './AppRoutes'
import { RouterProvider } from './RouterProvider'
import { matchRoute } from './routes'
import { useRouteFocus } from './useRouteFocus'
import { useRouter } from './useRouter'
import { ThemeSelector } from '../features/theme/ThemeSelector'

function AppShell() {
  const { pathname } = useRouter()
  const isLogin = matchRoute(pathname).route.id === 'login'
  const mainRef = useRef<HTMLElement>(null)
  const announcement = useRouteFocus(mainRef)

  return (
    <div className="relative min-h-screen bg-canvas text-fg">
      <header
        className={
          isLogin ? 'photo-theme absolute top-0 right-0 z-20 p-4' : 'flex justify-end p-4'
        }
      >
        <div className="flex flex-wrap items-center justify-end gap-3">
          <LanguageSelector />
          {/* El login tiene siempre el aspecto de foto: no depende del tema, así que no lo ofrece. */}
          {isLogin ? null : <ThemeSelector />}
        </div>
      </header>
      <main ref={mainRef} className={isLogin ? undefined : 'p-4'} data-testid="app-shell">
        <AppRoutes />
      </main>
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
