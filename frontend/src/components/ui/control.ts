/**
 * Estilo común de los controles de formulario (`input`, `select`, `textarea`),
 * con tokens (T-FE-15.03). Sin relleno ni tamaño de texto: cada uso añade
 * `px-3 py-2` o la variante compacta `px-3 py-1 text-sm`, para no mezclar
 * utilidades en conflicto.
 */
export const controlClassName =
  'rounded-lg border border-line-strong bg-sunken text-fg outline-none transition-colors focus:border-focus focus:ring-2 focus:ring-focus/40 disabled:cursor-not-allowed disabled:opacity-60'
