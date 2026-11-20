import type { ReactNode } from 'react'
import { CodeIcon } from './icons'

interface CategoryPillProps {
  /** Nombre del dato, solo para lectores de pantalla («Nivel»). */
  label: string
  children: ReactNode
}

/**
 * Píldora del estilo banner (T-FE-17b.03): icono `</>` en acento, borde fino y
 * fondo oscuro sutil. No hay campo de categoría: muestra el nivel.
 */
export function CategoryPill({ label, children }: CategoryPillProps) {
  return (
    <p
      data-pill=""
      className="inline-flex items-center gap-2 self-start rounded-full border border-line bg-glass px-4 py-1.5 text-sm font-medium text-fg"
    >
      <CodeIcon className="h-4 w-4 text-accent" />
      <span className="sr-only">{label}: </span>
      <span>{children}</span>
    </p>
  )
}
