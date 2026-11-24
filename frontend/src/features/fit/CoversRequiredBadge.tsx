import { useTranslation } from '../i18n/useTranslation'

interface CoversRequiredBadgeProps {
  covers: boolean | null
}

/** "Cubre los obligatorios" como texto visible; nada si no cubre o no se ha calculado. */
export function CoversRequiredBadge({ covers }: CoversRequiredBadgeProps) {
  const { t } = useTranslation()

  if (covers !== true) {
    return null
  }

  return (
    <span className="inline-block rounded-full border border-success px-3 py-1 text-sm font-semibold whitespace-nowrap text-success-fg">
      {t('fit.coversRequired')}
    </span>
  )
}
