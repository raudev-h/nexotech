import type { AnchorHTMLAttributes, MouseEvent } from 'react'
import { useRouter } from './useRouter'

interface LinkProps extends Omit<AnchorHTMLAttributes<HTMLAnchorElement>, 'href'> {
  to: string
}

function isModifiedClick(event: MouseEvent<HTMLAnchorElement>) {
  return event.metaKey || event.ctrlKey || event.shiftKey || event.altKey
}

/**
 * Enlace interno: pinta un `<a href>` real (accesible, abrible en otra pestaña)
 * pero navega con el router de la app sin recargar la página.
 */
export function Link({ to, onClick, target, ...rest }: LinkProps) {
  const { navigate } = useRouter()

  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(event)
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      isModifiedClick(event) ||
      (target && target !== '_self')
    ) {
      return
    }
    event.preventDefault()
    navigate(to)
  }

  return <a {...rest} href={to} target={target} onClick={handleClick} />
}
