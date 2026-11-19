import { useEffect, useState } from 'react'
import type { EditorDraft } from '../job-postings/editorDraftStorage'
import { useRouter } from '../../app/useRouter'
import { BrandLogo } from '../../components/ui/BrandLogo'
import { Button } from '../../components/ui/Button'
import { FormError } from '../../components/ui/FormError'
import { GlassPanel } from '../../components/ui/GlassPanel'
import { PhotoScreen } from '../../components/ui/PhotoScreen'
import { ParticleBackground } from '../../components/ParticleBackground'
import {
  clearEditorDraft,
  editorDraftIdFromReturnTo,
  readEditorDraft,
} from '../job-postings/editorDraftStorage'
import { useTranslation } from '../i18n/useTranslation'
import { LoginForm } from './LoginForm'
import { getReturnToFromLocation, resolveReturnTo } from './returnTo'
import { useAuth } from './useAuth'
import { useDocumentTitle } from '../../app/useDocumentTitle'

export function LoginPage() {
  const { t } = useTranslation()
  useDocumentTitle(t('auth.loginTitle'))
  const { status, notice } = useAuth()
  const { navigate } = useRouter()
  const [dismissedRecovery, setDismissedRecovery] = useState(false)
  const [returnTo] = useState(() => resolveReturnTo(getReturnToFromLocation()))
  const draftId = editorDraftIdFromReturnTo(returnTo)
  const recoveryDraft: EditorDraft | null =
    status === 'authenticated' && !dismissedRecovery && draftId
      ? readEditorDraft(draftId)
      : null

  useEffect(() => {
    if (status !== 'authenticated') {
      return
    }

    if (draftId && !dismissedRecovery && readEditorDraft(draftId)) {
      return
    }

    navigate(returnTo, { replace: true })
  }, [status, returnTo, navigate, draftId, dismissedRecovery])

  function handleRestoreDraft() {
    setDismissedRecovery(true)
  }

  function handleDiscardDraft() {
    if (draftId) {
      clearEditorDraft(draftId)
    }

    setDismissedRecovery(true)
  }

  return (
    <PhotoScreen
      background="login"
      className="flex w-full items-center justify-center overflow-hidden p-4"
    >
      <ParticleBackground
        className="z-[1]"
        overlayClassName="bg-gradient-to-b from-scrim/60 via-scrim/35 to-scrim/80"
      />

      <GlassPanel as="section" className="relative z-10 w-full max-w-sm p-6">
        <BrandLogo className="mb-5" />
        <h1 className="text-2xl font-bold">{t('auth.loginTitle')}</h1>
        <p className="mt-1 mb-5 text-sm text-fg-muted">{t('auth.welcome')}</p>

        {notice ? (
          <FormError className="mb-4">
            {t(
              notice === 'expired'
                ? 'errors.sessionExpired'
                : 'errors.authenticationRequired',
            )}
          </FormError>
        ) : null}

        {recoveryDraft ? (
          <div className="mb-4 rounded-lg border border-line bg-sunken p-3 text-sm text-fg">
            <p>{t('auth.draftFound')}</p>
            <div className="mt-3 flex gap-2">
              <Button onClick={handleRestoreDraft}>
                {t('auth.restoreDraft')}
              </Button>
              <Button variant="secondary" onClick={handleDiscardDraft}>
                {t('auth.discardDraft')}
              </Button>
            </div>
          </div>
        ) : null}

        <LoginForm />
      </GlassPanel>
    </PhotoScreen>
  )
}
