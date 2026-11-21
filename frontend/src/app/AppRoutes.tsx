import { TrackingPage } from '../features/applications/TrackingPage'
import { LoginPage } from '../features/auth/LoginPage'
import { ApplicationListPage } from '../features/recruiter-applications/ApplicationListPage'
import { JobPostingDetailPage } from '../features/job-postings/JobPostingDetailPage'
import { JobPostingEditPage } from '../features/job-postings/JobPostingEditPage'
import { JobPostingFormPage } from '../features/job-postings/JobPostingFormPage'
import { JobPostingListPage } from '../features/job-postings/JobPostingListPage'
import { PublicJobDetailPage } from '../features/public-jobs/PublicJobDetailPage'
import { PublicJobListPage } from '../features/public-jobs/PublicJobListPage'
import { NotFoundPage } from './NotFoundPage'
import { ProtectedRoute } from './ProtectedRoute'
import { matchRoute } from './routes'
import { useRouter } from './useRouter'

export function AppRoutes() {
  const { pathname } = useRouter()
  const match = matchRoute(pathname)

  switch (match.route.id) {
    case 'home':
      return <PublicJobListPage />
    case 'publicJobDetail':
      return <PublicJobDetailPage key={match.params.id} />
    case 'tracking':
      return <TrackingPage />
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
      return (
        <ProtectedRoute>
          <JobPostingDetailPage key={match.params.id} />
        </ProtectedRoute>
      )
    case 'panelJobEdit':
      return (
        <ProtectedRoute>
          <JobPostingEditPage />
        </ProtectedRoute>
      )
    case 'panelJobApplications':
      return (
        <ProtectedRoute>
          <ApplicationListPage key={match.params.id} />
        </ProtectedRoute>
      )
    case 'panelApplicationDetail':
      // Protegida ya (T-FE-24.06); la página de detalle llega en la fase 25.
      return (
        <ProtectedRoute>
          <NotFoundPage />
        </ProtectedRoute>
      )
    default:
      return <NotFoundPage />
  }
}
