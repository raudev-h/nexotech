import type { ReactNode } from 'react'
import { PhotoBackground } from './PhotoBackground'
import type { PhotoBackgroundName } from './photoBackgrounds'

interface PhotoScreenProps {
  background: PhotoBackgroundName
  className?: string
  /** Velo degradado bajo el texto (estilo banner, T-FE-17b.01). */
  scrim?: 'left'
  children: ReactNode
}

/**
 * Pantalla con foto de fondo (login, landing y detalle público). Activa el
 * tema de foto (`.photo-theme` en `src/index.css`): esquema oscuro, texto
 * blanco y tokens de cristal en todo el subárbol, sea cual sea el tema global
 * (T-FE-15.04). `isolate` crea el contexto de apilamiento para la foto (`-z-10`).
 */
export function PhotoScreen({ background, className = '', scrim, children }: PhotoScreenProps) {
  return (
    <div className={`photo-theme scheme-dark text-fg relative isolate min-h-screen bg-canvas ${className}`}>
      <PhotoBackground background={background} />
      {scrim ? (
        <div
          data-scrim={scrim}
          aria-hidden="true"
          className="photo-scrim-left pointer-events-none fixed inset-0 -z-[5]"
        />
      ) : null}
      {children}
    </div>
  )
}
