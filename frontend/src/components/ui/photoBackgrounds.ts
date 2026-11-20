import descripcion960 from '../../assets/backgrounds/descripcion-vacante-960.webp'
import descripcion1672 from '../../assets/backgrounds/descripcion-vacante-1672.webp'
import login960 from '../../assets/backgrounds/login-960.webp'
import login1915 from '../../assets/backgrounds/login-1915.webp'
import vacantes960 from '../../assets/backgrounds/vacantes-960.webp'
import vacantes1672 from '../../assets/backgrounds/vacantes-1672.webp'

interface Variant {
  src: string
  width: number
}

/**
 * Fotos de fondo en WebP, en dos anchos (T-FE-15.05). Los originales PNG/JPG
 * de `src/assets` no se importan, así que no entran en el bundle.
 */
export const PHOTO_BACKGROUNDS = {
  vacantes: [
    { src: vacantes960, width: 960 },
    { src: vacantes1672, width: 1672 },
  ],
  descripcionVacante: [
    { src: descripcion960, width: 960 },
    { src: descripcion1672, width: 1672 },
  ],
  login: [
    { src: login960, width: 960 },
    { src: login1915, width: 1915 },
  ],
} as const satisfies Record<string, readonly [Variant, Variant]>

export type PhotoBackgroundName = keyof typeof PHOTO_BACKGROUNDS

/**
 * Encuadre de cada foto con `object-cover`. En `descripcionVacante` el portátil
 * está abajo: anclarla por abajo evita que se corte en ventanas anchas.
 */
export const PHOTO_POSITIONS: Record<PhotoBackgroundName, string> = {
  vacantes: 'object-left lg:object-center',
  descripcionVacante: 'object-bottom',
  login: 'object-center',
}
