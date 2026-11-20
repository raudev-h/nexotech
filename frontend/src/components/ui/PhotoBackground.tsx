import { PHOTO_BACKGROUNDS, PHOTO_POSITIONS, type PhotoBackgroundName } from './photoBackgrounds'

interface PhotoBackgroundProps {
  background: PhotoBackgroundName
}

/**
 * Imagen decorativa a pantalla completa y fija tras el contenido. Es el
 * elemento LCP de su pantalla, así que va en un `<img>` (visible para el
 * escáner de precarga) con `fetchpriority="high"`, no en un fondo CSS.
 */
export function PhotoBackground({ background }: PhotoBackgroundProps) {
  const [small, large] = PHOTO_BACKGROUNDS[background]

  return (
    <img
      src={large.src}
      srcSet={`${small.src} ${small.width}w, ${large.src} ${large.width}w`}
      sizes="100vw"
      alt=""
      fetchPriority="high"
      decoding="async"
      className={`pointer-events-none fixed inset-0 -z-10 h-full w-full object-cover ${PHOTO_POSITIONS[background]}`}
    />
  )
}
