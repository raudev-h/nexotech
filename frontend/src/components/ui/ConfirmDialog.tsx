import { useEffect, useEffectEvent, useId, useRef } from 'react'
import type { ReactNode, SyntheticEvent } from 'react'
import { Button } from './Button'

interface ConfirmDialogProps {
  title: string
  description: string
  confirmLabel: string
  busyLabel: string
  cancelLabel: string
  busy: boolean
  onConfirm: () => void
  onCancel: () => void
  /** Contenido extra entre la descripción y los botones (p. ej. los campos del descarte). */
  children?: ReactNode
  /** `danger` para lo destructivo; `primary` cuando confirmar no destruye nada. */
  confirmVariant?: 'danger' | 'primary'
}

/**
 * Confirmación modal sobre `<dialog>` nativo: el navegador aporta el foco
 * contenido, la página inerte, `Esc` y la vuelta del foco al botón que la abrió.
 * Se monta solo mientras está abierta.
 */
export function ConfirmDialog({
  title,
  description,
  confirmLabel,
  busyLabel,
  cancelLabel,
  busy,
  onConfirm,
  onCancel,
  children,
  confirmVariant = 'danger',
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)
  const titleId = useId()
  const descriptionId = useId()
  const handleClose = useEffectEvent(() => onCancel())

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return

    if (!dialog.open) dialog.showModal()
    // En una acción destructiva el foco empieza en la opción segura.
    cancelRef.current?.focus()

    // El navegador emite `close` en una tarea posterior. En StrictMode, el `close`
    // de la limpieza del primer montaje llega cuando el diálogo ya se ha reabierto:
    // si sigue abierto, ese evento está desfasado y se ignora.
    const listener = () => {
      if (dialog.open) return
      handleClose()
    }
    dialog.addEventListener('close', listener)

    return () => {
      dialog.removeEventListener('close', listener)
      if (dialog.open) dialog.close()
    }
  }, [])

  // Mientras se procesa, `Esc` no cierra el diálogo.
  const preventWhileBusy = (event: SyntheticEvent<HTMLDialogElement>) => {
    if (busy) event.preventDefault()
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      aria-describedby={descriptionId}
      onCancel={preventWhileBusy}
      className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-2xl border border-line bg-surface p-6 text-fg"
    >
      <h2 id={titleId} className="text-lg font-semibold">
        {title}
      </h2>
      <p id={descriptionId} className="mt-2 text-fg-muted">
        {description}
      </p>
      {children}
      <div className="mt-6 flex flex-wrap justify-end gap-3">
        <Button
          ref={cancelRef}
          variant="secondary"
          disabled={busy}
          onClick={() => dialogRef.current?.close()}
        >
          {cancelLabel}
        </Button>
        <Button variant={confirmVariant} disabled={busy} onClick={onConfirm}>
          {busy ? busyLabel : confirmLabel}
        </Button>
      </div>
    </dialog>
  )
}
