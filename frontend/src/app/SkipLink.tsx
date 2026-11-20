import type { MouseEvent } from 'react'
import { useTranslation } from '../features/i18n/useTranslation'

export const MAIN_CONTENT_ID = 'contenido'

/**
 * «Saltar al contenido» (T-FE-16.03, WCAG 2.4.1). Oculto hasta recibir el foco
 * con el primer Tab. Lleva el foco al `h1` de la página (primer elemento con
 * sentido del contenido) o, si aún no hay, al propio `<main>`; ambos son
 * enfocables solo por programa (`tabindex="-1"`), sin entrar en el orden de Tab.
 */
export function SkipLink() {
  const { t } = useTranslation()

  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    const main = document.getElementById(MAIN_CONTENT_ID)
    if (!main) return
    event.preventDefault()

    const heading = main.querySelector<HTMLElement>('h1')
    const target = heading ?? main
    if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1')
    target.focus()
  }

  return (
    <a
      href={`#${MAIN_CONTENT_ID}`}
      onClick={handleClick}
      className="sr-only rounded-lg border border-line-strong bg-surface font-semibold text-fg shadow-2xl focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2"
    >
      {t('nav.skipToContent')}
    </a>
  )
}
