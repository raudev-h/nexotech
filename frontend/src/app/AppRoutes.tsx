import { LoginPage } from '../features/auth/LoginPage'
import { PanelPlaceholder } from './PanelPlaceholder'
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
      return <PanelPlaceholder />
    default:
      return <section data-route={match.route.id} />
  }
}
