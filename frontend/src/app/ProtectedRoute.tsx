import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { LoadingState } from '../components/ui/LoadingState'
import { useAuth } from '../features/auth/useAuth'
import { useTranslation } from '../features/i18n/useTranslation'
import { useRouter } from './useRouter'

interface ProtectedRouteProps {
  children: ReactNode
}

function currentLocation(): string {
  if (typeof window === 'undefined') {
    return '/panel'
  }

  return `${window.location.pathname}${window.location.search}`
}

export function ProtectedRoute({ children }: ProtectedRouteProps) {
  const { status } = useAuth()
  const { navigate } = useRouter()
  const { t } = useTranslation()

  useEffect(() => {
    if (status !== 'anonymous') {
      return
    }

    navigate(`/login?returnTo=${encodeURIComponent(currentLocation())}`, {
      replace: true,
    })
  }, [status, navigate])

  if (status !== 'authenticated') {
    return <LoadingState message={t('common.loading')} />
  }

  return <>{children}</>
}
