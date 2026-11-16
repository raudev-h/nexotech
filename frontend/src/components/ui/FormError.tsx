import type { HTMLAttributes, ReactNode } from 'react'

interface FormErrorProps extends HTMLAttributes<HTMLParagraphElement> {
  children: ReactNode
}

export function FormError({ children, className = '', ...props }: FormErrorProps) {
  return (
    <p role="alert" className={`text-sm text-red-100 ${className}`} {...props}>
      {children}
    </p>
  )
}
