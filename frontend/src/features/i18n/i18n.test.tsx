import { beforeEach, describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { LanguageSelector } from '../../components/ui/LanguageSelector'
import { I18nProvider } from './I18nProvider'
import { LOCALE_STORAGE_KEY } from './i18n'
import { useTranslation } from './useTranslation'

function Probe() {
  const { locale, t } = useTranslation()
  return <span>{`${locale}:${t('common.appName')}`}</span>
}

function renderApp() {
  return render(
    <I18nProvider>
      <LanguageSelector />
      <Probe />
    </I18nProvider>,
  )
}

describe('i18n base', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('arranca en español e ignora el idioma del navegador', () => {
    renderApp()

    expect(screen.getByText('es:NEXOTECH')).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Idioma' })).toHaveValue('es')
  })

  it('cambia a inglés, persiste y mantiene el selector accesible', async () => {
    const user = userEvent.setup()
    const { unmount } = renderApp()

    await user.selectOptions(screen.getByRole('combobox', { name: 'Idioma' }), 'en')

    expect(screen.getByRole('combobox', { name: 'Language' })).toHaveValue('en')
    expect(screen.getByText('en:NEXOTECH')).toBeInTheDocument()
    expect(localStorage.getItem(LOCALE_STORAGE_KEY)).toBe('en')

    unmount()
    renderApp()

    expect(screen.getByRole('combobox', { name: 'Language' })).toHaveValue('en')
    expect(screen.getByText('en:NEXOTECH')).toBeInTheDocument()
  })

  it('resuelve las claves anidadas de los textos', () => {
    renderApp()

    expect(screen.getByRole('option', { name: 'Español' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'English' })).toBeInTheDocument()
  })
})
