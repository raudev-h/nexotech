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
    <div
      className="relative flex min-h-[calc(100vh-7rem)] items-center justify-center overflow-hidden rounded-3xl p-4"
      style={{
        backgroundImage: `url(${backgroundImage})`,
        backgroundSize: 'cover',
        backgroundPosition: 'center',
      }}
    >
      <div className="absolute inset-0 bg-slate-950/45" aria-hidden="true" />

      <section className="relative z-10 w-full max-w-md rounded-2xl border border-white/20 bg-white/10 p-8 text-slate-100 shadow-2xl backdrop-blur-lg">
        <h1 className="text-3xl font-bold">{t('auth.loginTitle')}</h1>
        <p className="mt-2 mb-6 text-sm text-slate-200">{t('auth.welcome')}</p>
        <LoginForm />
      </section>
    </div>
  )
}
