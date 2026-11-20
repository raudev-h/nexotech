import { useEffect } from 'react'
import { useTranslation } from '../features/i18n/useTranslation'

/**
 * Título único por página con el tema primero: «Página | NEXOTECH»
 * (WCAG 2.4.2). Se actualiza en cada transición de la SPA y al cambiar de
 * idioma. Con `undefined` (p. ej. mientras carga) no toca el título actual.
 */
export function useDocumentTitle(page: string | null | undefined) {
  const { t } = useTranslation()
  const appName = t('common.appName')

  useEffect(() => {
    if (page === undefined) return
    document.title = page ? `${page} | ${appName}` : appName
  }, [page, appName])
}
