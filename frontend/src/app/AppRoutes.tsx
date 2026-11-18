import { LoginPage } from '../features/auth/LoginPage'
import { JobPostingEditPage } from '../features/job-postings/JobPostingEditPage'
import { JobPostingFormPage } from '../features/job-postings/JobPostingFormPage'
import { JobPostingListPage } from '../features/job-postings/JobPostingListPage'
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
          <JobPostingListPage />
        </ProtectedRoute>
      )
    case 'panelJobNew':
      return (
        <ProtectedRoute>
          <JobPostingFormPage />
        </ProtectedRoute>
      )
    case 'panelJobDetail':
    case 'panelJobEdit':
      return (
        <ProtectedRoute>
          {match.route.id === 'panelJobEdit' ? <JobPostingEditPage /> : <section data-route={match.route.id} />}
        </ProtectedRoute>
      )
    default:
      return <section data-route={match.route.id} />
  }
}
