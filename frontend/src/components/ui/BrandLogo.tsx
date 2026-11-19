import { useId } from 'react'
import { useTranslation } from '../../features/i18n/useTranslation'

interface BrandLogoProps {
  className?: string
}

/**
 * Logotipo NEXOTECH (T-FE-15.06): símbolo de nodos enlazados y wordmark. Usa
 * `currentColor`, así hereda el color del texto en cualquier tema o foto.
 */
export function BrandLogo({ className = '' }: BrandLogoProps) {
  const { t } = useTranslation()
  const titleId = useId()

  return (
    <svg
      role="img"
      aria-labelledby={titleId}
      viewBox="0 0 196 32"
      className={`h-7 w-auto ${className}`}
      fill="none"
    >
      <title id={titleId}>{t('common.appName')}</title>
      <g stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
        <path d="M6 26V6l20 20V6" />
      </g>
      <circle cx="6" cy="6" r="3.5" fill="currentColor" />
      <circle cx="26" cy="26" r="3.5" fill="currentColor" />
      <text
        x="40"
        y="23"
        fill="currentColor"
        fontFamily="system-ui, sans-serif"
        fontSize="19"
        fontWeight="700"
        letterSpacing="2.5"
      >
        {t('common.appName')}
      </text>
    </svg>
  )
}
