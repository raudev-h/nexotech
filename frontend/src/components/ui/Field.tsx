import type { ReactNode } from 'react'
import { FormError } from './FormError'

interface FieldProps {
  id: string
  label: string
  error?: string | null
  hint?: string
  children: ReactNode
}

export function Field({ id, label, error, hint, children }: FieldProps) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-slate-200">
        {label}
      </label>
      {children}
      {hint ? (
        <p id={`${id}-hint`} className="text-xs text-slate-400">
          {hint}
        </p>
      ) : null}
      {error ? <FormError id={`${id}-error`}>{error}</FormError> : null}
    </div>
  )
}
