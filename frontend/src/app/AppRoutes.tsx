import { LoginPage } from '../features/auth/LoginPage'
import { PanelPlaceholder } from './PanelPlaceholder'
import { ProtectedRoute } from './ProtectedRoute'
import { matchRoute } from './routes'
import { useRouter } from './useRouter'

export function AppRoutes() {
  const { pathname } = useRouter()
  const match = matchRoute(pathname)

  switch (match.route.id) {
    case 'login':
      return (
        <div data-route="login">
          <LoginPage />
        </div>
      )
    case 'panel':
      return (
        <ProtectedRoute>
          <PanelPlaceholder />
        </ProtectedRoute>
      )
    case 'panelJobNew':
    case 'panelJobDetail':
    case 'panelJobEdit':
      return (
        <ProtectedRoute>
          <section data-route={match.route.id} />
        </ProtectedRoute>
      )
    default:
      return <section data-route={match.route.id} />
  }
}
