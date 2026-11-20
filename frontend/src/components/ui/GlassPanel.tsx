import type { ElementType, HTMLAttributes, ReactNode } from 'react'

interface GlassPanelProps extends HTMLAttributes<HTMLElement> {
  as?: ElementType
  children: ReactNode
}

/**
 * Panel de cristal (T-FE-15.04), a partir del panel del login: blanco
 * translúcido, borde fino y desenfoque del fondo, sin color de relleno y sin
 * tapar la foto. Se usa dentro de `PhotoScreen`.
 */
export function GlassPanel({ as: Tag = 'div', className = '', children, ...props }: GlassPanelProps) {
  return (
    <Tag
      data-glass=""
      className={`rounded-2xl border border-glass-line bg-glass shadow-2xl backdrop-blur-md backdrop-brightness-50 ${className}`}
      {...props}
    >
      {children}
    </Tag>
  )
}
