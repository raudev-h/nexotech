interface LoadingStateProps {
  message: string
  className?: string
}

export function LoadingState({ message, className = '' }: LoadingStateProps) {
  return (
    <p role="status" aria-live="polite" className={`text-slate-300 ${className}`}>
      {message}
    </p>
  )
}
