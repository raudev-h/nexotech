import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { useTranslation } from '../i18n/useTranslation'

interface PublishFeedbackDialogProps {
  busy: boolean
  onConfirm: () => void
  onCancel: () => void
}

/**
 * Confirmación antes de publicar (RF-F6-04.5, D-FE-66). Publicar no destruye
 * nada, así que el botón es `primary`; el foco sigue empezando en Cancelar.
 */
export function PublishFeedbackDialog({ busy, onConfirm, onCancel }: PublishFeedbackDialogProps) {
  const { t } = useTranslation()

  return (
    <ConfirmDialog
      title={t('feedback.publishDialog.title')}
      description={t('feedback.publishDialog.description')}
      confirmLabel={t('feedback.publishDialog.confirm')}
      busyLabel={t('feedback.actions.publishing')}
      cancelLabel={t('common.cancel')}
      busy={busy}
      onConfirm={onConfirm}
      onCancel={onCancel}
      confirmVariant="primary"
    >
      <p className="mt-4 font-semibold text-warning-fg">{t('feedback.publishDialog.irreversible')}</p>
    </ConfirmDialog>
  )
}
