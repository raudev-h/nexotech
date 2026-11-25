import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { translate, type Locale, type TranslationKey } from '../i18n/i18n'
import { DiscardEditsDialog } from './DiscardEditsDialog'
import { renderInLocale } from './feedbackRenderHelpers'
import { PublishFeedbackDialog } from './PublishFeedbackDialog'

interface DialogCase {
  name: string
  render: (props: { busy: boolean; onConfirm: () => void; onCancel: () => void }) => ReactElement
  title: TranslationKey
  confirm: TranslationKey
  busyLabel: TranslationKey
  /** Aviso que debe verse dentro del diálogo. */
  notice: TranslationKey
}

const CASES: DialogCase[] = [
  {
    name: 'PublishFeedbackDialog',
    render: (props) => <PublishFeedbackDialog {...props} />,
    title: 'feedback.publishDialog.title',
    confirm: 'feedback.publishDialog.confirm',
    busyLabel: 'feedback.actions.publishing',
    notice: 'feedback.publishDialog.irreversible',
  },
  {
    name: 'DiscardEditsDialog',
    render: (props) => <DiscardEditsDialog {...props} />,
    title: 'feedback.discardEditsDialog.title',
    confirm: 'feedback.discardEditsDialog.confirm',
    busyLabel: 'feedback.actions.generating',
    notice: 'feedback.discardEditsDialog.description',
  },
]

function renderDialog(
  dialog: DialogCase,
  locale: Locale,
  { busy = false }: { busy?: boolean } = {},
) {
  const onConfirm = vi.fn()
  const onCancel = vi.fn()
  renderInLocale(dialog.render({ busy, onConfirm, onCancel }), locale)
  return { onConfirm, onCancel }
}

/** `Esc` en un `<dialog>` modal llega como un evento `cancel` cancelable. */
function pressEscape(dialog: HTMLElement): boolean {
  const event = new Event('cancel', { cancelable: true })
  fireEvent(dialog, event)
  return event.defaultPrevented
}

describe.each(CASES)('$name (T-FE-123, D-FE-66)', (dialog) => {
  describe.each(['es', 'en'] as const)('en %s', (locale) => {
    it('CA-F6-04-05 muestra título, aviso y botones traducidos', () => {
      renderDialog(dialog, locale)

      expect(screen.getByRole('dialog', { name: translate(locale, dialog.title) })).toBeVisible()
      expect(screen.getByText(translate(locale, dialog.notice))).toBeVisible()
      expect(screen.getByRole('button', { name: translate(locale, 'common.cancel') })).toBeVisible()
      expect(screen.getByRole('button', { name: translate(locale, dialog.confirm) })).toBeVisible()
    })

    it('CA-F6-04-05 el foco inicial está en Cancelar', () => {
      renderDialog(dialog, locale)
      expect(screen.getByRole('button', { name: translate(locale, 'common.cancel') })).toHaveFocus()
    })

    it('CA-F6-04-05 Confirmar llama a onConfirm', async () => {
      const user = userEvent.setup()
      const { onConfirm, onCancel } = renderDialog(dialog, locale)

      await user.click(screen.getByRole('button', { name: translate(locale, dialog.confirm) }))

      expect(onConfirm).toHaveBeenCalledTimes(1)
      expect(onCancel).not.toHaveBeenCalled()
    })

    it('Cancelar llama a onCancel', async () => {
      const user = userEvent.setup()
      const { onConfirm, onCancel } = renderDialog(dialog, locale)

      await user.click(screen.getByRole('button', { name: translate(locale, 'common.cancel') }))

      await waitFor(() => expect(onCancel).toHaveBeenCalledTimes(1))
      expect(onConfirm).not.toHaveBeenCalled()
    })

    it('CA-F6-04-05 Esc no cierra mientras busy y muestra el texto de espera', () => {
      renderDialog(dialog, locale, { busy: true })

      const element = screen.getByRole('dialog', { name: translate(locale, dialog.title) })
      expect(pressEscape(element)).toBe(true)
      expect(element).toHaveAttribute('open')
      expect(screen.getByRole('button', { name: translate(locale, dialog.busyLabel) })).toBeDisabled()
      expect(screen.getByRole('button', { name: translate(locale, 'common.cancel') })).toBeDisabled()
    })

    it('sin busy, Esc no se bloquea', () => {
      renderDialog(dialog, locale)
      const element = screen.getByRole('dialog', { name: translate(locale, dialog.title) })
      expect(pressEscape(element)).toBe(false)
    })
  })
})

describe('PublishFeedbackDialog (D-FE-66)', () => {
  it('RF-F6-04.5 incluye la descripción de que el candidato podrá leerlo', () => {
    renderInLocale(<PublishFeedbackDialog busy={false} onConfirm={vi.fn()} onCancel={vi.fn()} />)
    expect(screen.getByText(translate('es', 'feedback.publishDialog.description'))).toBeVisible()
  })
})
