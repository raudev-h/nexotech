import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { I18nProvider } from '../i18n/I18nProvider'
import type { Locale } from '../i18n/i18n'

/** Pinta un componente de F6 dentro del proveedor de idioma (solo tests). */
export function renderInLocale(ui: ReactElement, locale: Locale = 'es') {
  return render(<I18nProvider initialLocale={locale}>{ui}</I18nProvider>)
}
