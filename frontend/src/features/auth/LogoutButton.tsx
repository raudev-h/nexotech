import { useState } from 'react'
import { Button } from '../../components/ui/Button'
import { useTranslation } from '../i18n/useTranslation'
import { useAuth } from './useAuth'

export function LogoutButton() {
  const { logout } = useAuth()
  const { t } = useTranslation()
  const [submitting, setSubmitting] = useState(false)

  async function handleLogout() {
    if (submitting) {
      return
    }

    setSubmitting(true)

    try {
      await logout()
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Button variant="secondary" onClick={handleLogout} disabled={submitting}>
      {submitting ? t('auth.loggingOut') : t('auth.logout')}
    </Button>
  )
}
