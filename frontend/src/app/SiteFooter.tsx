import { useTranslation } from '../features/i18n/useTranslation'

interface SiteFooterProps {
  /** En pantallas con foto: superpuesto a la imagen, sin fondo. */
  overPhoto: boolean
}

/** Pie mínimo y discreto (T-FE-16.02): producto, año y lema, sin textos fijos. */
export function SiteFooter({ overPhoto }: SiteFooterProps) {
  const { t } = useTranslation()
  const year = new Date().getFullYear()

  return (
    <footer
      className={
        // Casi imperceptible: sin fondo ni desenfoque y con un borde muy tenue.
        overPhoto
          ? 'photo-theme absolute inset-x-0 bottom-0 z-20 border-t border-glass-line/30'
          : 'border-t border-line/30'
      }
    >
      <p className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-2 px-4 py-2 text-xs text-fg-subtle">
        <span>{t('common.appName')}</span>
        <span aria-hidden="true">·</span>
        <span>{year}</span>
        <span aria-hidden="true">·</span>
        <span>{t('footer.tagline')}</span>
      </p>
    </footer>
  )
}
