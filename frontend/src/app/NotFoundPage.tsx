import { useTranslation } from '../features/i18n/useTranslation'
import { Link } from './Link'
import { useDocumentTitle } from './useDocumentTitle'

/** Ruta desconocida: encabezado y título propios y un camino de vuelta (T-FE-14.03). */
export function NotFoundPage() {
  const { t } = useTranslation()
  useDocumentTitle(t('common.notFoundTitle'))

  return (
    <section data-route="notFound" className="mx-auto flex max-w-2xl flex-col gap-4 py-12">
      <h1 className="text-3xl font-bold text-slate-100">{t('common.notFoundTitle')}</h1>
      <Link to="/" className="text-blue-200 underline underline-offset-4">
        {t('publicJobs.backToList')}
      </Link>
    </section>
  )
}
