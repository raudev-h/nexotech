import { useId, useState } from 'react'
import { Button } from '../../components/ui/Button'
import { controlClassName } from '../../components/ui/control'
import { Field } from '../../components/ui/Field'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import {
  countFeedbackCharacters,
  FEEDBACK_MAX_CHARACTERS,
  validateFeedbackText,
  type FeedbackTextIssue,
} from './validateFeedbackText'

/** Acción de F6 en vuelo; la pone `ApplicationDetailPage` (plan 005 §4.2). */
export type FeedbackAction = 'save' | 'publish' | 'generate'

export interface FeedbackGenerateRequest {
  /** El texto local difiere del base: hay que confirmar antes de regenerar (D-FE-61). */
  hasUnsavedChanges: boolean
}

export interface FeedbackEditorProps {
  /** Texto base al montar. Para reiniciar el editor se cambia su `key` (D-FE-62). */
  initialText: string
  /** Cualquier petición del detalle en vuelo: todo deshabilitado (D-FE-67). */
  busy: boolean
  /** La acción de F6 pulsada, que muestra su texto de espera. */
  pendingAction: FeedbackAction | null
  /** Error del servidor junto al campo, sin borrar lo escrito (p. ej. `html_not_allowed`). */
  errorKey: TranslationKey | null
  /** `generate` en el fallo total ("Generar borrador"); `regenerate` en un borrador. */
  generateKind?: 'generate' | 'regenerate'
  onSave: (text: string) => void
  onPublish: (text: string) => void
  onGenerate: (request: FeedbackGenerateRequest) => void
}

const ISSUE_KEYS: Record<Exclude<FeedbackTextIssue, null>, TranslationKey> = {
  empty: 'feedback.issues.empty',
  tooLong: 'feedback.issues.tooLong',
  nullCharacter: 'feedback.issues.nullCharacter',
}

/**
 * Texto plano con contador, Guardar, Publicar y Regenerar (RF-F6-04.1, .2).
 * No llama a la API: emite callbacks (D-FE-55).
 */
export function FeedbackEditor({
  initialText,
  busy,
  pendingAction,
  errorKey,
  generateKind = 'regenerate',
  onSave,
  onPublish,
  onGenerate,
}: FeedbackEditorProps) {
  const { t, translateWithValues, formatNumber } = useTranslation()
  const [baseText] = useState(initialText)
  const [text, setText] = useState(initialText)
  const [issue, setIssue] = useState<FeedbackTextIssue>(null)
  const id = useId()

  const count = countFeedbackCharacters(text)
  const shownErrorKey = issue ? ISSUE_KEYS[issue] : errorKey

  /** Las reglas exactas y baratas se comprueban antes de enviar (D-FE-60). */
  function submit(send: (value: string) => void) {
    if (busy) return
    const found = validateFeedbackText(text)
    setIssue(found)
    if (found === null) send(text)
  }

  const generateLabel =
    pendingAction === 'generate'
      ? t('feedback.actions.generating')
      : t(generateKind === 'generate' ? 'feedback.actions.generate' : 'feedback.actions.regenerate')

  return (
    <div className="flex flex-col gap-3">
      <Field
        id={id}
        label={t('feedback.editorLabel')}
        error={shownErrorKey ? t(shownErrorKey) : null}
        counter={{
          text: translateWithValues('feedback.counter', {
            count: formatNumber(count),
            max: formatNumber(FEEDBACK_MAX_CHARACTERS),
          }),
          over: count > FEEDBACK_MAX_CHARACTERS,
        }}
      >
        <textarea
          id={id}
          value={text}
          rows={12}
          disabled={busy}
          aria-invalid={shownErrorKey ? 'true' : undefined}
          onChange={(event) => {
            setText(event.target.value)
            setIssue(null)
          }}
          className={`${controlClassName} px-3 py-2 break-words whitespace-pre-wrap`}
        />
      </Field>

      <div className="flex flex-wrap justify-end gap-3">
        <Button
          variant="ghost"
          disabled={busy}
          onClick={() => {
            if (!busy) onGenerate({ hasUnsavedChanges: text !== baseText })
          }}
        >
          {generateLabel}
        </Button>
        <Button variant="secondary" disabled={busy} onClick={() => submit(onSave)}>
          {pendingAction === 'save' ? t('feedback.actions.saving') : t('feedback.actions.save')}
        </Button>
        <Button variant="primary" disabled={busy} onClick={() => submit(onPublish)}>
          {pendingAction === 'publish'
            ? t('feedback.actions.publishing')
            : t('feedback.actions.publish')}
        </Button>
      </div>
    </div>
  )
}
