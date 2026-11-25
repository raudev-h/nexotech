import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cwd } from 'node:process'
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { formatDate } from '../i18n/format'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, translateWithValues, type Locale } from '../i18n/i18n'
import { useTranslation } from '../i18n/useTranslation'
import { PublishedFeedback } from './PublishedFeedback'

const PUBLISHED_AT = '2026-11-24T23:30:00.000Z'

/** Botón de prueba que pasa la interfaz a inglés. */
function LocaleSwitch() {
  const { setLocale } = useTranslation()
  return (
    <button type="button" onClick={() => setLocale('en')}>
      switch-locale
    </button>
  )
}

function renderFeedback(text: string, locale: Locale = 'es') {
  return render(
    <I18nProvider initialLocale={locale}>
      <LocaleSwitch />
      <PublishedFeedback feedback={{ text, publishedAt: PUBLISHED_AT }} />
    </I18nProvider>,
  )
}

function publishedOn(locale: Locale) {
  return translateWithValues(locale, 'tracking.feedback.publishedOn', {
    date: formatDate(locale, PUBLISHED_AT),
  })
}

describe('PublishedFeedback (T-FE-133, D-FE-56, D-FE-63)', () => {
  it.each(['es', 'en'] as const)('muestra el título tracking.feedback.title como <h2> (%s)', (locale) => {
    renderFeedback('Gracias.', locale)
    expect(
      screen.getByRole('heading', { level: 2, name: translate(locale, 'tracking.feedback.title') }),
    ).toBeVisible()
  })

  it.each(['es', 'en'] as const)('CA-F6-04-08 la fecha sale sin hora (%s)', (locale) => {
    renderFeedback('Gracias.', locale)

    const date = screen.getByText(formatDate(locale, PUBLISHED_AT))
    expect(date.tagName).toBe('TIME')
    expect(date).toHaveAttribute('dateTime', PUBLISHED_AT)
    expect(date.closest('p')).toHaveTextContent(publishedOn(locale))
    expect(date.textContent).not.toMatch(/\d{1,2}:\d{2}/)
  })

  it('CA-F6-04-08 la fecha cambia al cambiar de idioma', () => {
    renderFeedback('Gracias.', 'es')
    expect(screen.getByText(formatDate('es', PUBLISHED_AT))).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'switch-locale' }))

    expect(screen.getByText(formatDate('en', PUBLISHED_AT))).toBeInTheDocument()
    expect(screen.queryByText(formatDate('es', PUBLISHED_AT))).toBeNull()
  })

  it('CA-F6-04-09 conserva los saltos de línea y no traduce el texto', () => {
    const text = 'Hola:\n\nGracias por postularte.\nUn saludo.'
    renderFeedback(text, 'en')

    const body = screen.getByTestId('published-feedback-text')
    expect(body).toHaveClass('whitespace-pre-wrap')
    expect(body.textContent).toBe(text)
  })

  it('CA-F6-04-09 las URL https son enlaces con target="_blank" y rel="noopener noreferrer"', () => {
    renderFeedback('Mira https://ejemplo.dev/curso. Y también (http://a.dev/x).')

    const links = screen.getAllByRole('link')
    expect(links.map((link) => link.getAttribute('href'))).toEqual([
      'https://ejemplo.dev/curso',
      'http://a.dev/x',
    ])
    for (const link of links) {
      expect(link).toHaveAttribute('target', '_blank')
      expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    }
    expect(screen.getByTestId('published-feedback-text').textContent).toBe(
      'Mira https://ejemplo.dev/curso. Y también (http://a.dev/x).',
    )
  })

  it('CA-F6-04-09 javascript: y <script> quedan como texto; ningún <script> ni href que no sea http(s)', () => {
    const text = 'javascript:alert(1) <script>alert(2)</script> <a href="javascript:x">trampa</a> data:text/html,hola'
    const { container } = renderFeedback(text)

    expect(screen.getByTestId('published-feedback-text').textContent).toBe(text)
    expect(container.querySelector('script')).toBeNull()
    expect(screen.queryAllByRole('link')).toHaveLength(0)
    for (const element of container.querySelectorAll('[href]')) {
      expect(element.getAttribute('href')).toMatch(/^https?:\/\//)
    }
  })

  it('D-FE-56 el componente no importa nada de features/feedback', () => {
    const source = readFileSync(
      resolve(cwd(), 'src/features/applications/PublishedFeedback.tsx'),
      'utf8',
    )
    expect(source).not.toMatch(/from ['"][^'"]*feedback\//)
    expect(source).not.toContain('dangerouslySetInnerHTML')
  })
})
