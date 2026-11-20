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
      <h2 className="text-xl font-semibold text-fg">{title}</h2>
      {description ? <p className="text-fg-muted">{description}</p> : null}
      {action}
    </section>
  )
}
