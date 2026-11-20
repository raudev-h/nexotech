import { cloneElement, isValidElement } from 'react'
import type { ReactElement, ReactNode } from 'react'

interface FieldProps {
  id: string
  label: string
  error?: string | null
  hint?: string
  /**
   * Contador de caracteres («12/120»). Se asocia al control como descripción:
   * se oye al llegar al campo, sin interrumpir al escribir (no es región viva).
   */
  counter?: { text: string; over: boolean }
  children: ReactNode
}

type DescribableProps = { 'aria-describedby'?: string }

/**
 * Etiqueta, pista y error de un control. El error se asocia con
 * `aria-describedby` solo mientras se muestra y no es una región viva: lo
 * anuncia el lector al recibir el foco tras un envío fallido (T-FE-12.02).
 */
export function Field({ id, label, error, hint, counter, children }: FieldProps) {
  const hintId = hint ? `${id}-hint` : null
  const counterId = counter ? `${id}-counter` : null
  const errorId = error ? `${id}-error` : null

  const control = isValidElement<DescribableProps>(children)
    ? cloneElement(children as ReactElement<DescribableProps>, {
        'aria-describedby':
          [children.props['aria-describedby'], hintId, counterId, errorId].filter(Boolean).join(' ') ||
          undefined,
      })
    : children

  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-fg-muted">
        {label}
      </label>
      {control}
      {hintId || counterId ? (
        <div className="flex flex-wrap justify-between gap-x-4 text-xs text-fg-subtle">
          {hintId ? <p id={hintId}>{hint}</p> : null}
          {counter ? (
            <p
              id={counterId ?? undefined}
              className={`ms-auto tabular-nums ${counter.over ? 'font-semibold text-danger-fg' : ''}`}
            >
              {counter.text}
            </p>
          ) : null}
        </div>
      ) : null}
      {errorId ? (
        <p id={errorId} className="text-sm text-danger-fg">
          {error}
        </p>
      ) : null}
    </div>
  )
}
