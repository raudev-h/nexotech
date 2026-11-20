import type { ReactNode } from 'react'

/** Etiqueta de habilidad: borde fino, sin relleno; sobre foto, cristal (T-FE-17). */
export function Chip({ children }: { children: ReactNode }) {
  return (
    <span className="inline-block rounded-full border border-line-strong px-3 py-1 text-sm text-fg">
      {children}
    </span>
  )
}
