import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { I18nProvider } from '../i18n/I18nProvider'
import { translate, type Locale } from '../i18n/i18n'
import { AnalysisRelaunchButton } from './AnalysisRelaunchButton'

describe('AnalysisRelaunchButton (T-FE-42, CA-F1-04-09)', () => {
  it.each(['completed', 'not_applicable', 'pending', 'running'] as const)(
    'no se renderiza con %s',
    (status) => {
      render(
        <I18nProvider initialLocale="es">
          <AnalysisRelaunchButton status={status} onRelaunch={() => {}} />
        </I18nProvider>,
      )

      expect(screen.queryByRole('button')).not.toBeInTheDocument()
    },
  )

  it('con failed muestra el botón traducido en los dos idiomas', () => {
    for (const locale of ['es', 'en'] as Locale[]) {
      const { unmount } = render(
        <I18nProvider initialLocale={locale}>
          <AnalysisRelaunchButton status="failed" onRelaunch={() => {}} />
        </I18nProvider>,
      )

      expect(
        screen.getByRole('button', { name: translate(locale, 'analysis.relaunch') }),
      ).toBeInTheDocument()
      unmount()
    }
  })

  it('mientras envía está deshabilitado y muestra el texto de envío', () => {
    render(
      <I18nProvider initialLocale="es">
        <AnalysisRelaunchButton status="failed" busy onRelaunch={() => {}} />
      </I18nProvider>,
    )

    const button = screen.getByRole('button', { name: translate('es', 'analysis.relaunching') })
    expect(button).toBeDisabled()
  })

  it('al pulsar llama a onRelaunch una sola vez', async () => {
    const user = userEvent.setup()
    const onRelaunch = vi.fn()
    render(
      <I18nProvider initialLocale="es">
        <AnalysisRelaunchButton status="failed" onRelaunch={onRelaunch} />
      </I18nProvider>,
    )

    await user.click(screen.getByRole('button', { name: translate('es', 'analysis.relaunch') }))

    expect(onRelaunch).toHaveBeenCalledTimes(1)
  })

  it('deshabilitado no dispara onRelaunch aunque se pulse', async () => {
    const user = userEvent.setup()
    const onRelaunch = vi.fn()
    render(
      <I18nProvider initialLocale="es">
        <AnalysisRelaunchButton status="failed" busy onRelaunch={onRelaunch} />
      </I18nProvider>,
    )

    await user.click(screen.getByRole('button', { name: translate('es', 'analysis.relaunching') }))

    expect(onRelaunch).not.toHaveBeenCalled()
  })
})
