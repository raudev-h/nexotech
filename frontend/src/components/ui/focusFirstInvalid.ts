const INVALID_SELECTOR = '[aria-invalid="true"], [data-invalid="true"]'
const FOCUSABLE_SELECTOR =
  'input:not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled])'

/**
 * Lleva el foco al primer control inválido del formulario, en orden del DOM.
 * Si lo inválido es un grupo (`fieldset`), entra en su primer control.
 * Devuelve el elemento enfocado o `null`.
 */
export function focusFirstInvalid(root: HTMLElement | null): HTMLElement | null {
  const invalid = root?.querySelector<HTMLElement>(INVALID_SELECTOR)
  if (!invalid) return null

  const target = invalid.matches(FOCUSABLE_SELECTOR)
    ? invalid
    : invalid.querySelector<HTMLElement>(FOCUSABLE_SELECTOR)

  target?.focus()
  return target ?? null
}
