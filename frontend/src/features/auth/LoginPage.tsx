import { useEffect } from 'react'
import backgroundImage from '../../assets/image.jpg'
import { useRouter } from '../../app/useRouter'
import { useTranslation } from '../i18n/useTranslation'
import { LoginForm } from './LoginForm'
import { getReturnToFromLocation, resolveReturnTo } from './returnTo'
import { useAuth } from './useAuth'

export function LoginPage() {
  const { t } = useTranslation()
  const { status } = useAuth()
  const { navigate } = useRouter()

  useEffect(() => {
    if (status === 'authenticated') {
      navigate(resolveReturnTo(getReturnToFromLocation()), { replace: true })
    }
  }, [status, navigate])

  return (
    <div className="relative flex min-h-screen w-full items-center justify-center overflow-hidden bg-slate-950 p-4">
      <img
        src={backgroundImage}
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full scale-110 object-cover blur-2xl"
      />
      <img
        src={backgroundImage}
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full object-contain"
      />
      <div
        className="absolute inset-0 bg-gradient-to-b from-slate-950/60 via-slate-950/35 to-slate-950/80"
        aria-hidden="true"
      />

      <section className="relative z-10 w-full max-w-sm rounded-2xl border border-white/20 bg-white/10 p-6 text-slate-100 shadow-2xl backdrop-blur-3xl">
        <h1 className="text-2xl font-bold">{t('auth.loginTitle')}</h1>
        <p className="mt-1 mb-5 text-sm text-slate-200">{t('auth.welcome')}</p>
        <LoginForm />
      </section>
    </div>
  )
}
