import { LogoutButton } from '../features/auth/LogoutButton'
import { useAuth } from '../features/auth/useAuth'
import { useTranslation } from '../features/i18n/useTranslation'

export function PanelPlaceholder() {
  const { t } = useTranslation()
  const { session } = useAuth()

  return (
    <section
      data-route="panel"
      className="mx-auto max-w-3xl rounded-2xl border border-slate-800 bg-slate-900/60 p-8"
    >
      <h1 className="text-2xl font-bold text-slate-100">{t('panel.title')}</h1>
      {session ? (
        <p className="mt-2 text-slate-300">
          {t('panel.signedInAs')} {session.recruiter.email}
        </p>
      ) : null}
      <div className="mt-6">
        <LogoutButton />
      </div>
    </section>
  )
}
