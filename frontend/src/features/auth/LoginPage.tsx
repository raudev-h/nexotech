import { useEffect, useState } from 'react'
import type { EditorDraft } from '../job-postings/editorDraftStorage'
import backgroundImage from '../../assets/image.jpg'
import { useRouter } from '../../app/useRouter'
import { Button } from '../../components/ui/Button'
import { FormError } from '../../components/ui/FormError'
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
    <div className="relative flex min-h-screen w-full items-center justify-center overflow-hidden bg-slate-950 p-4">
      <img
        src={backgroundImage}
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full object-fill"
      />
      <ParticleBackground
        className="z-[1]"
        overlayClassName="bg-gradient-to-b from-slate-950/60 via-slate-950/35 to-slate-950/80"
      />

      <section className="relative z-10 w-full max-w-sm rounded-2xl border border-white/20 bg-white/5 p-6 text-slate-100 shadow-2xl backdrop-blur-sm">
        <h1 className="text-2xl font-bold">{t('auth.loginTitle')}</h1>
        <p className="mt-1 mb-5 text-sm text-slate-200">{t('auth.welcome')}</p>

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
          <div className="mb-4 rounded-lg border border-white/20 bg-slate-950/40 p-3 text-sm text-slate-100">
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
      </section>
    </div>
  )
}
