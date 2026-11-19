import type { RouteId } from './routes'

/**
 * Rutas con foto de fondo y tema de foto (cristal, texto blanco). En ellas la
 * cabecera y el pie son transparentes sobre la imagen y no se ofrece el
 * selector de tema, porque su aspecto no depende de él.
 *
 * Hoy solo el login; la landing y el detalle público se añaden al pasar a
 * `PhotoScreen` (T-FE-17.01 y T-FE-17.06).
 */
const PHOTO_ROUTES: ReadonlySet<RouteId> = new Set<RouteId>(['login'])

export function isPhotoRoute(routeId: RouteId): boolean {
  return PHOTO_ROUTES.has(routeId)
}
