import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { useTranslation } from '../i18n/useTranslation'

interface DiscardEditsDialogProps {
  busy: boolean
  onConfirm: () => void
  onCancel: () => void
}

/**
 * Confirmación de regenerar cuando hay cambios que se perderían (RF-F6-02.21,
 * D-FE-61): tras `409 feedback_has_edits` o con cambios sin guardar.
 */
export function DiscardEditsDialog({ busy, onConfirm, onCancel }: DiscardEditsDialogProps) {
  const { t } = useTranslation()

  return (
    <ConfirmDialog
      title={t('feedback.discardEditsDialog.title')}
      description={t('feedback.discardEditsDialog.description')}
      confirmLabel={t('feedback.discardEditsDialog.confirm')}
      busyLabel={t('feedback.actions.generating')}
      cancelLabel={t('common.cancel')}
      busy={busy}
      onConfirm={onConfirm}
      onCancel={onCancel}
    />
  )
}
