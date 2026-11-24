/** Límite de la spec (RF-F6-04.2), en puntos de código como el `len()` de Python. */
export const FEEDBACK_MAX_CHARACTERS = 8000

export type FeedbackTextIssue = 'empty' | 'tooLong' | 'nullCharacter' | null

/** Puntos de código, no unidades UTF-16: un emoji cuenta 1 (D-FE-60). */
export function countFeedbackCharacters(text: string): number {
  return Array.from(text).length
}

/**
 * Comprobación previa del cliente (D-FE-60). El HTML no se mira aquí: lo decide
 * el servidor con `422 html_not_allowed`.
 */
export function validateFeedbackText(text: string): FeedbackTextIssue {
  if (text.trim() === '') return 'empty'
  if (text.includes('\u0000')) return 'nullCharacter'
  if (countFeedbackCharacters(text) > FEEDBACK_MAX_CHARACTERS) return 'tooLong'
  return null
}
