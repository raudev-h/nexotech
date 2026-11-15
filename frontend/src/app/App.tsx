import { LanguageSelector } from '../components/ui/LanguageSelector'
import { AuthProvider } from '../features/auth/AuthProvider'
import { I18nProvider } from '../features/i18n/I18nProvider'
import { AppRoutes } from './AppRoutes'
import { RouterProvider } from './RouterProvider'
import { matchRoute } from './routes'
import { useRouter } from './useRouter'

function AppShell() {
  const { pathname } = useRouter()
  const isLogin = matchRoute(pathname).route.id === 'login'

  return (
    <div className="relative min-h-screen bg-slate-900 text-slate-100">
      <header
        className={
          isLogin ? 'absolute top-0 right-0 z-20 p-4' : 'flex justify-end p-4'
        }
      >
        <LanguageSelector />
      </header>
      <main className={isLogin ? undefined : 'p-4'} data-testid="app-shell">
        <AppRoutes />
      </main>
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
