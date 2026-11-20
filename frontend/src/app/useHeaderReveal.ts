import { useEffect, useState, type RefObject } from 'react'

/** Por debajo de esta distancia la cabecera está «arriba del todo». */
const TOP_ZONE = 64
/** Desplazamiento mínimo para cambiar de estado; evita parpadeos con el trackpad. */
const DELTA = 8

export interface HeaderReveal {
  /** Oculta mientras se baja; reaparece en cuanto se sube. */
  hidden: boolean
  /** Fuera de la zona superior: necesita fondo para leerse sobre el contenido. */
  scrolled: boolean
}

/**
 * Cabecera que se esconde al bajar y reaparece al subir, sin tener que volver
 * al principio. Solo escucha cuando `enabled` (pantallas con foto).
 *
 * Si se pasa `ref`, reaparece también cuando el foco llega a ella con el
 * tabulador, para que el foco de teclado nunca quede tapado. No basta con
 * `focus-within` ni `:focus-visible`: tras usar un desplegable con el ratón el
 * foco se queda en él y la barra no se ocultaría al bajar.
 */
export function useHeaderReveal(enabled: boolean, ref?: RefObject<HTMLElement | null>): HeaderReveal {
  const [state, setState] = useState<HeaderReveal>({ hidden: false, scrolled: false })

  useEffect(() => {
    if (!enabled) return
    let lastY = window.scrollY

    const onScroll = () => {
      const y = window.scrollY
      if (y <= TOP_ZONE) {
        lastY = y
        setState((prev) => (prev.hidden || prev.scrolled ? { hidden: false, scrolled: false } : prev))
        return
      }
      if (Math.abs(y - lastY) < DELTA) return
      const hidden = y > lastY
      lastY = y
      setState((prev) => (prev.hidden === hidden && prev.scrolled ? prev : { hidden, scrolled: true }))
    }

    // Navegación con teclado: el tabulador marca la llegada; el puntero la anula.
    let viaKeyboard = false
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Tab') viaKeyboard = true
    }
    const onPointerDown = () => {
      viaKeyboard = false
    }
    const onFocusIn = (event: FocusEvent) => {
      if (!viaKeyboard || !ref?.current?.contains(event.target as Node)) return
      setState((prev) => (prev.hidden ? { ...prev, hidden: false } : prev))
    }

    window.addEventListener('scroll', onScroll, { passive: true })
    document.addEventListener('keydown', onKeyDown, true)
    document.addEventListener('pointerdown', onPointerDown, true)
    document.addEventListener('focusin', onFocusIn)
    return () => {
      window.removeEventListener('scroll', onScroll)
      document.removeEventListener('keydown', onKeyDown, true)
      document.removeEventListener('pointerdown', onPointerDown, true)
      document.removeEventListener('focusin', onFocusIn)
      setState({ hidden: false, scrolled: false })
    }
  }, [enabled, ref])

  return enabled ? state : { hidden: false, scrolled: false }
}
