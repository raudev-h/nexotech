import { flushSync } from 'react-dom'
import { matchRoute, type RouteId } from './routes'

/** Pantallas entre las que el cambio se funde suavemente (landing ↔ detalle). */
const ANIMATED_ROUTES: ReadonlySet<RouteId> = new Set<RouteId>(['home', 'publicJobDetail'])

type StartViewTransition = (update: () => void) => unknown

function routeIdOf(pathname: string): RouteId {
  return matchRoute(pathname).route.id
}

function prefersReducedMotion(): boolean {
  return (
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

/**
 * Aplica `update` dentro de una transición de vista (View Transitions API) si
 * se pasa de la landing al detalle o al revés, el navegador la admite y no se
 * pide movimiento reducido. Si no, la aplica directamente: es una mejora
 * progresiva y la navegación nunca depende de ella. `flushSync` hace que React
 * pinte la pantalla nueva dentro de la captura de la transición.
 */
export function withViewTransition(fromPathname: string, toPathname: string, update: () => void) {
  const start = (document as Document & { startViewTransition?: StartViewTransition })
    .startViewTransition
  const from = routeIdOf(fromPathname)
  const to = routeIdOf(toPathname)
  const animate =
    typeof start === 'function' &&
    from !== to &&
    ANIMATED_ROUTES.has(from) &&
    ANIMATED_ROUTES.has(to) &&
    !prefersReducedMotion()

  if (!animate) {
    update()
    return
  }
  start.call(document, () => flushSync(update))
}

/**
 * Fundido corto al sustituir los resultados tras cambiar un filtro. Marca el
 * documento con `data-transition="filter"` para que el CSS use un cruce simple,
 * sin el acercamiento del cambio de pantalla. Mismas condiciones de soporte y
 * de movimiento reducido que la navegación.
 */
export function withFilterTransition(update: () => void) {
  const start = (document as Document & { startViewTransition?: StartViewTransition })
    .startViewTransition
  if (typeof start !== 'function' || prefersReducedMotion()) {
    update()
    return
  }
  const root = document.documentElement
  root.dataset.transition = 'filter'
  const transition = start.call(document, () => flushSync(update)) as { finished?: Promise<unknown> }
  const clear = () => {
    delete root.dataset.transition
  }
  if (transition?.finished) transition.finished.then(clear, clear)
  else clear()
}

export type SwapDirection = 'forward' | 'backward'

/**
 * Cambio de vista dentro de la misma pantalla (descripción ↔ formulario de
 * postulación). Marca `data-transition="apply-forward|apply-backward"` para que
 * el CSS deslice en el sentido del recorrido. `afterUpdate` (mover el foco) se
 * ejecuta cuando la vista nueva ya es la definitiva: al acabar la transición,
 * o justo después del cambio si no hay transición.
 */
export function withSwapTransition(
  direction: SwapDirection,
  update: () => void,
  afterUpdate?: () => void,
) {
  const start = (document as Document & { startViewTransition?: StartViewTransition })
    .startViewTransition
  if (typeof start !== 'function' || prefersReducedMotion()) {
    flushSync(update)
    afterUpdate?.()
    return
  }
  const root = document.documentElement
  root.dataset.transition = `apply-${direction}`
  const transition = start.call(document, () => flushSync(update)) as { finished?: Promise<unknown> }
  const done = () => {
    delete root.dataset.transition
    afterUpdate?.()
  }
  if (transition?.finished) transition.finished.then(done, done)
  else done()
}
