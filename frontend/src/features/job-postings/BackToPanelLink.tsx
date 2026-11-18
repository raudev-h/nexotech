import { Link } from '../../app/Link'
import { useTranslation } from '../i18n/useTranslation'

export function BackToPanelLink() {
  const { t } = useTranslation()

  return (
    <Link
      to="/panel"
      className="mb-4 inline-block text-blue-300 underline hover:text-blue-200"
    >
      <span aria-hidden="true">← </span>
      {t('jobPosting.actions.backToPanel')}
    </Link>
  )
}
