import { cloneElement, isValidElement } from 'react'
import type { ReactElement, ReactNode } from 'react'

interface FieldProps {
  id: string
  label: string
  error?: string | null
  hint?: string
  children: ReactNode
}

type DescribableProps = { 'aria-describedby'?: string }

/**
 * Etiqueta, pista y error de un control. El error se asocia con
 * `aria-describedby` solo mientras se muestra y no es una región viva: lo
 * anuncia el lector al recibir el foco tras un envío fallido (T-FE-12.02).
 */
export function Field({ id, label, error, hint, children }: FieldProps) {
  const hintId = hint ? `${id}-hint` : null
  const errorId = error ? `${id}-error` : null

  const control = isValidElement<DescribableProps>(children)
    ? cloneElement(children as ReactElement<DescribableProps>, {
        'aria-describedby':
          [children.props['aria-describedby'], hintId, errorId].filter(Boolean).join(' ') ||
          undefined,
      })
    : children

  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-fg-muted">
        {label}
      </label>
      {control}
      {hintId ? (
        <p id={hintId} className="text-xs text-fg-subtle">
          {hint}
        </p>
      ) : null}
      {errorId ? (
        <p id={errorId} className="text-sm text-danger-fg">
          {error}
        </p>
      ) : null}
    </div>
  )
}
