import type { Locale } from './i18n'

export type DateInput = string | number | Date

export function formatDate(locale: Locale, value: DateInput): string {
  const date = value instanceof Date ? value : new Date(value)
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'long',
    timeZone: 'UTC',
  }).format(date)
}

export function formatNumber(locale: Locale, value: number): string {
  return new Intl.NumberFormat(locale).format(value)
}

/**
 * Puntuación de encaje 0-100 sin decimales y truncada, nunca redondeada: 99,5 se ve "99" y solo
 * 100 se ve "100" (Q-18, CA-F3-03-07). Mismo formato en el listado y en el detalle.
 */
export function formatFitScore(locale: Locale, score: number): string {
  return new Intl.NumberFormat(locale, {
    maximumFractionDigits: 0,
    roundingMode: 'trunc',
  }).format(score)
}
