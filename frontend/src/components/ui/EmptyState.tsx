import type { ReactNode } from 'react'

interface EmptyStateProps {
  title: string
  description?: string
  action?: ReactNode
  className?: string
}

export function EmptyState({ title, description, action, className = '' }: EmptyStateProps) {
  return (
    <section className={`flex flex-col items-center gap-3 text-center ${className}`}>
      <h2 className="text-xl font-semibold text-slate-100">{title}</h2>
      {description ? <p className="text-slate-300">{description}</p> : null}
      {action}
    </section>
  )
}
