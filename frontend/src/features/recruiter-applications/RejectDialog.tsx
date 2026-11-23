import { useId, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { controlClassName } from '../../components/ui/control'
import { Field } from '../../components/ui/Field'
import { FormError } from '../../components/ui/FormError'
import { focusFirstInvalid } from '../../components/ui/focusFirstInvalid'
import type { RejectApplicationRequest, RejectionReason } from '../../lib/api/wire'
import type { TranslationKey } from '../i18n/i18n'
import { errorMessageKey } from '../i18n/errorMessages'
import { useTranslation } from '../i18n/useTranslation'
import { REJECTION_REASONS, REJECTION_REASON_KEYS } from './stageLabels'

/** Máximo de la nota interna (CA-API-31). */
export const INTERNAL_NOTE_MAX = 2000

interface RejectDialogProps {
  busy: boolean
  /** Error del servidor que no obliga a recargar: se muestra dentro y se conserva lo escrito. */
  errorKey: TranslationKey | null
  onConfirm: (body: RejectApplicationRequest) => void
  onCancel: () => void
}

interface RejectErrors {
  reasons: boolean
  note: boolean
}

/**
 * Descarte con motivos y nota interna (RF-F6-01). Reutiliza `ConfirmDialog`
 * (D-FE-26): foco inicial en "Cancelar", `Esc` y página inerte del `<dialog>`.
 * Comprueba en el cliente lo que el backend rechazaría (CA-F6-01-02, CA-API-31).
 */
export function RejectDialog({ busy, errorKey, onConfirm, onCancel }: RejectDialogProps) {
  const { t } = useTranslation()
  const [reasons, setReasons] = useState<Set<RejectionReason>>(() => new Set())
  const [note, setNote] = useState('')
  const [errors, setErrors] = useState<RejectErrors>({ reasons: false, note: false })
  const contentRef = useRef<HTMLDivElement>(null)
  const noteId = useId()
  const reasonsErrorId = useId()
  const noteOver = note.length > INTERNAL_NOTE_MAX

  function toggleReason(reason: RejectionReason, checked: boolean) {
    setReasons((current) => {
      const next = new Set(current)
      if (checked) next.add(reason)
      else next.delete(reason)
      return next
    })
    if (checked) setErrors((current) => ({ ...current, reasons: false }))
  }

  function confirm() {
    const found = { reasons: reasons.size === 0, note: noteOver }
    // Se pintan los errores antes de mover el foco al primer control inválido.
    flushSync(() => setErrors(found))
    if (found.reasons || found.note) {
      focusFirstInvalid(contentRef.current)
      return
    }
    // En el orden en que se ofrecen, sin repetir por construcción.
    onConfirm({
      reasons: REJECTION_REASONS.filter((reason) => reasons.has(reason)),
      internalNote: note,
    })
  }

  return (
    <ConfirmDialog
      title={t('recruiterApplications.rejectDialog.title')}
      description={t('recruiterApplications.rejectDialog.description')}
      confirmLabel={t('recruiterApplications.rejectDialog.confirm')}
      busyLabel={t('recruiterApplications.rejectDialog.rejecting')}
      cancelLabel={t('common.cancel')}
      busy={busy}
      onConfirm={confirm}
      onCancel={onCancel}
    >
      <div ref={contentRef} className="mt-4 flex flex-col gap-4">
        <p className="font-semibold text-danger-fg">{t('recruiterApplications.rejectDialog.irreversible')}</p>

        <fieldset
          data-invalid={errors.reasons ? 'true' : undefined}
          aria-describedby={errors.reasons ? reasonsErrorId : undefined}
          disabled={busy}
          className="flex flex-col gap-2"
        >
          <legend className="mb-1 text-sm font-medium text-fg-muted">
            {t('recruiterApplications.rejectDialog.reasons')}
          </legend>
          {REJECTION_REASONS.map((reason) => (
            <label key={reason} className="flex items-center gap-2 text-fg">
              <input
                type="checkbox"
                name="reasons"
                value={reason}
                checked={reasons.has(reason)}
                onChange={(event) => toggleReason(reason, event.target.checked)}
                className="size-4 accent-brand"
              />
              {t(REJECTION_REASON_KEYS[reason])}
            </label>
          ))}
          {errors.reasons ? (
            <p id={reasonsErrorId} className="text-sm text-danger-fg">
              {t(errorMessageKey('rejection_reason_required'))}
            </p>
          ) : null}
        </fieldset>

        <Field
          id={noteId}
          label={t('recruiterApplications.rejectDialog.internalNote')}
          hint={t('recruiterApplications.rejectDialog.internalNoteHelp')}
          counter={{
            text: `${note.length}/${INTERNAL_NOTE_MAX}${noteOver ? ` · ${t('jobPosting.form.overLimit')}` : ''}`,
            over: noteOver,
          }}
          error={errors.note ? t('recruiterApplications.rejectDialog.noteTooLong') : null}
        >
          <textarea
            id={noteId}
            name="internalNote"
            rows={4}
            value={note}
            disabled={busy}
            aria-invalid={errors.note ? 'true' : undefined}
            onChange={(event) => {
              setNote(event.target.value)
              if (event.target.value.length <= INTERNAL_NOTE_MAX) {
                setErrors((current) => ({ ...current, note: false }))
              }
            }}
            className={`${controlClassName} px-3 py-2 aria-invalid:border-danger`}
          />
        </Field>

        {errorKey ? <FormError>{t(errorKey)}</FormError> : null}
      </div>
    </ConfirmDialog>
  )
}
