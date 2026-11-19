import { BrandLogo } from '../components/ui/BrandLogo'
import { LanguageSelector } from '../components/ui/LanguageSelector'
import { LogoutButton } from '../features/auth/LogoutButton'
import { useAuth } from '../features/auth/useAuth'
import { useTranslation } from '../features/i18n/useTranslation'
import { ThemeSelector } from '../features/theme/ThemeSelector'
import { Link } from './Link'
import type { RouteId } from './routes'

interface SiteHeaderProps {
  routeId: RouteId
  /** En pantallas con foto: transparente y superpuesta, sin selector de tema. */
  overPhoto: boolean
}

const PANEL_ROUTES: ReadonlySet<RouteId> = new Set<RouteId>([
  'panel',
  'panelJobNew',
  'panelJobEdit',
  'panelJobDetail',
])

const NAV_LINK =
  'rounded-lg px-3 py-2 font-semibold text-link underline-offset-4 hover:text-link-hover hover:underline aria-[current=page]:underline'

/**
 * Cabecera común (T-FE-16.01): marca, navegación principal y ajustes. La
 * página actual se marca con `aria-current="page"` y subrayado, no solo con
 * color. Una única fila que salta de línea en pantallas estrechas: con un solo
 * enlace no hace falta menú desplegable.
 */
export function SiteHeader({ routeId, overPhoto }: SiteHeaderProps) {
  const { t } = useTranslation()
  const { session } = useAuth()
  const onPanel = PANEL_ROUTES.has(routeId)

  return (
    <header
      className={
        overPhoto
          ? 'photo-theme absolute inset-x-0 top-0 z-20 text-fg'
          : 'border-b border-line bg-surface text-fg'
      }
    >
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
        <Link
          to="/"
          aria-current={routeId === 'home' ? 'page' : undefined}
          className="rounded-lg text-fg"
        >
          <BrandLogo />
        </Link>

        <nav aria-label={t('nav.label')} className="me-auto">
          <ul className="flex flex-wrap items-center gap-1">
            {session ? (
              <li>
                <Link to="/panel" aria-current={onPanel ? 'page' : undefined} className={NAV_LINK}>
                  {t('nav.panel')}
                </Link>
              </li>
            ) : routeId !== 'login' ? (
              <li>
                <Link to="/login" className={NAV_LINK}>
                  {t('nav.recruiterAccess')}
                </Link>
              </li>
            ) : null}
          </ul>
        </nav>

        <div className="flex flex-wrap items-center gap-3">
          <LanguageSelector />
          {overPhoto ? null : <ThemeSelector />}
          {session ? <LogoutButton /> : null}
        </div>
      </div>
    </header>
  )
}
