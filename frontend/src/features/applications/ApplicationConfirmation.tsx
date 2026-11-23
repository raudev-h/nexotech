import { useEffect, useId, useRef, useState } from 'react'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { controlClassName } from '../../components/ui/control'
import type { TranslationKey } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'

interface ApplicationConfirmationProps {
  /** `<origin>/tracking#<token>`. Solo vive en memoria: no se guarda en ningún sitio. */
  trackingLink: string
  /** Id del título, para que la sección que lo contiene tome su nombre. */
  headingId?: string
}

/** Tiempo que se ve «Enlace copiado» antes de vaciar la región viva. */
const COPIED_VISIBLE_MS = 4000

/**
 * Confirmación tras postularse (CA-B-07-13): el enlace de seguimiento en un
 * campo de solo lectura, un botón para copiarlo y el aviso de que no se puede
 * recuperar. Sustituye al formulario, así no hay doble envío.
 */
export function ApplicationConfirmation({ trackingLink, headingId }: ApplicationConfirmationProps) {
  const { t } = useTranslation()
  const headingRef = useRef<HTMLHeadingElement>(null)
  const fieldRef = useRef<HTMLInputElement>(null)
  const [message, setMessage] = useState('')
  const lastMessage = useRef('')
  const clearTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const fieldId = useId()
  const warningId = useId()

  // El formulario acaba de desaparecer: el foco no puede quedarse en él.
  useEffect(() => {
    headingRef.current?.focus()
  }, [])

  useEffect(() => () => clearTimeout(clearTimer.current), [])

  function report(key: TranslationKey, clearAfter?: number) {
    clearTimeout(clearTimer.current)
    let text = t(key)
    // VoiceOver no repite un aviso idéntico al anterior: un espacio duro lo distingue.
    if (text === lastMessage.current) text += ' '
    lastMessage.current = text
    setMessage(text)
    if (clearAfter) clearTimer.current = setTimeout(() => setMessage(''), clearAfter)
  }

  async function copy() {
    try {
      // Sin contexto seguro `navigator.clipboard` no existe: cae en el mismo fallo.
      await navigator.clipboard.writeText(trackingLink)
      report('applications.confirmation.copied', COPIED_VISIBLE_MS)
    } catch {
      // Se deja el enlace seleccionado para copiarlo a mano (Ctrl+C / mantener pulsado).
      fieldRef.current?.focus()
      fieldRef.current?.select()
      report('applications.confirmation.copyFailed')
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <h1
        id={headingId}
        ref={headingRef}
        tabIndex={-1}
        className="rounded text-3xl font-bold text-fg focus:outline-none focus-visible:ring-2 focus-visible:ring-focus/40"
      >
        {t('applications.confirmation.title')}
      </h1>
      <p className="max-w-[65ch] text-fg-soft">{t('applications.confirmation.description')}</p>

      <Field id={fieldId} label={t('applications.confirmation.linkLabel')}>
        <input
          ref={fieldRef}
          id={fieldId}
          type="text"
          readOnly
          value={trackingLink}
          spellCheck={false}
          aria-describedby={warningId}
          onFocus={(event) => event.currentTarget.select()}
          className={`${controlClassName} w-full px-3 py-2 font-mono text-sm`}
        />
      </Field>

      <p
        id={warningId}
        className="flex items-start gap-3 rounded-lg border border-line-strong px-4 py-3 font-semibold text-fg"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="mt-0.5 h-5 w-5 shrink-0"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7.5v5.5M12 16.5h.01" />
        </svg>
        {t('applications.confirmation.notRecoverable')}
      </p>

      <div className="flex flex-wrap items-center gap-3">
        {/* No se deshabilita al copiar: es idempotente y se puede repetir tras un fallo. */}
        <Button type="button" variant="secondary" onClick={copy} className="min-h-11">
          {t('applications.confirmation.copy')}
        </Button>
        {/* Región viva fuera del botón: dentro, su texto no se anuncia de forma fiable. */}
        <p role="status" className="text-sm font-medium text-fg-muted">
          {message}
        </p>
      </div>
    </div>
  )
}
