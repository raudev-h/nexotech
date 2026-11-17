import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { LanguageSelector } from '../../components/ui/LanguageSelector'
import { I18nProvider } from '../i18n/I18nProvider'
import { JobPostingContent } from './JobPostingContent'

const TITLE = 'Desarrollador de datos'
const DESCRIPTION = 'Trabajarás con Python.\nNo se traduce.'

function renderContent() {
  return render(
    <I18nProvider initialLocale="es">
      <JobPostingContent title={TITLE} description={DESCRIPTION} />
      <LanguageSelector />
    </I18nProvider>,
  )
}

describe('contenido de usuario (CA-07-08, CA-03-09)', () => {
  it('el título y la descripción no cambian al cambiar de idioma', async () => {
    const user = userEvent.setup()
    renderContent()

    expect(screen.getByRole('heading', { name: TITLE })).toBeInTheDocument()
    expect(screen.getByText(/Trabajarás con Python/)).toBeInTheDocument()

    await user.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')

    expect(screen.getByRole('combobox', { name: 'Language' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: TITLE })).toBeInTheDocument()
    expect(screen.getByText(/Trabajarás con Python/)).toBeInTheDocument()
  })

  it('conserva el texto escrito tal cual, incluidos los saltos de línea', () => {
    renderContent()

    const description = screen.getByText(/Trabajarás con Python/)
    expect(description).toHaveClass('whitespace-pre-line')
    expect(description.textContent).toBe(DESCRIPTION)
  })
})
