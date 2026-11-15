import { Button } from './Button'

interface ErrorStateProps {
  title: string
  description?: string
  retryLabel: string
  onRetry: () => void
  className?: string
}

export function ErrorState({
  title,
  description,
  retryLabel,
  onRetry,
  className = '',
}: ErrorStateProps) {
  return (
    <section role="alert" className={`flex flex-col items-center gap-3 text-center ${className}`}>
      <h2 className="text-xl font-semibold text-slate-100">{title}</h2>
      {description ? <p className="text-slate-300">{description}</p> : null}
      <Button variant="secondary" onClick={onRetry}>
        {retryLabel}
      </Button>
    </section>
  )
}
