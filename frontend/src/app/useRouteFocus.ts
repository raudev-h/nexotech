import { useEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'
import { useRouter } from './useRouter'

/** Tiempo máximo esperando a que la nueva página pinte su `h1` (p. ej. tras cargar datos). */
const MAX_WAIT_MS = 10_000

interface Announcement {
  pathname: string
  text: string
}

/**
 * Tras una navegación de la SPA (cambio de `pathname`, no de query), lleva el
 * foco al `h1` de la nueva página y devuelve su texto para anunciarlo en una
 * única región `polite` (RNF-FE-05). La carga inicial no mueve el foco.
 *
 * Si el `h1` aún no existe (la página está cargando), espera a que aparezca.
 * Si mientras tanto el usuario lleva el foco a otro sitio, no se lo quita.
 */
export function useRouteFocus(container: RefObject<HTMLElement | null>): string {
  const { pathname } = useRouter()
  // Última ruta atendida: así la carga inicial y los efectos dobles de
  // StrictMode (misma ruta) no mueven el foco.
  const handledPathname = useRef(pathname)
  const [announcement, setAnnouncement] = useState<Announcement | null>(null)

  useEffect(() => {
    if (handledPathname.current === pathname) return
    handledPathname.current = pathname

    const root = container.current
    if (!root) return

    // El elemento que lanzó la navegación (un enlace que sigue montado, por
    // ejemplo en la cabecera) o el body si ese elemento ya desapareció.
    const origin = document.activeElement
    let done = false
    let cancelled = false

    const focusHeading = (): boolean => {
      if (done || cancelled) return true
      const heading = root.querySelector<HTMLElement>('h1')
      if (!heading) return false

      done = true
      const active = document.activeElement
      const userMovedFocus =
        active !== null && active !== document.body && active !== origin && active !== heading
      if (userMovedFocus) return true

      if (!heading.hasAttribute('tabindex')) heading.setAttribute('tabindex', '-1')
      heading.focus()
      setAnnouncement({ pathname, text: heading.textContent?.trim() ?? '' })
      return true
    }

    const observer = new MutationObserver(() => {
      if (focusHeading()) observer.disconnect()
    })
    observer.observe(root, { childList: true, subtree: true })
    // Primera comprobación tras el commit: la página puede tener ya su `h1`.
    queueMicrotask(() => {
      if (focusHeading()) observer.disconnect()
    })
    const timeout = window.setTimeout(() => observer.disconnect(), MAX_WAIT_MS)

    return () => {
      cancelled = true
      observer.disconnect()
      window.clearTimeout(timeout)
    }
  }, [pathname, container])

  // Un anuncio de otra ruta ya no vale: la región queda vacía hasta el nuevo.
  return announcement?.pathname === pathname ? announcement.text : ''
}
