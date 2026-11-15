import { LanguageSelector } from '../components/ui/LanguageSelector'
import { AuthProvider } from '../features/auth/AuthProvider'
import { I18nProvider } from '../features/i18n/I18nProvider'
import { AppRoutes } from './AppRoutes'
import { RouterProvider } from './RouterProvider'

function App() {
  return (
    <I18nProvider>
      <RouterProvider>
        <AuthProvider>
          <div className="min-h-screen bg-slate-900 text-slate-100">
            <header className="flex justify-end p-4">
              <LanguageSelector />
            </header>
            <main className="p-4" data-testid="app-shell">
              <AppRoutes />
            </main>
          </div>
        </AuthProvider>
      </RouterProvider>
    </I18nProvider>
  )
}

export default App
