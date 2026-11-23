import { render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ConfirmDialog } from './ConfirmDialog'

function renderDialog(props: Partial<Parameters<typeof ConfirmDialog>[0]> = {}) {
  render(
    <ConfirmDialog
      title="¿Saltar etapas?"
      description="No se puede volver atrás."
      confirmLabel="Sí, avanzar"
      busyLabel="Guardando…"
      cancelLabel="Cancelar"
      busy={false}
      onConfirm={vi.fn()}
      onCancel={vi.fn()}
      {...props}
    />,
  )
  return screen.getByRole('dialog', { name: '¿Saltar etapas?' })
}

describe('ConfirmDialog con contenido y variante (T-FE-25.02)', () => {
  it('renderiza los children entre la descripción y los botones', () => {
    const dialog = renderDialog({ children: <p>Nueva etapa: Oferta</p> })

    const content = within(dialog).getByText('Nueva etapa: Oferta')
    const description = within(dialog).getByText('No se puede volver atrás.')
    const confirm = within(dialog).getByRole('button', { name: 'Sí, avanzar' })
    expect(description.compareDocumentPosition(content) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(content.compareDocumentPosition(confirm) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('usa la variante danger por defecto', () => {
    const dialog = renderDialog()

    expect(within(dialog).getByRole('button', { name: 'Sí, avanzar' })).toHaveClass('bg-danger')
  })

  it('con confirmVariant primary usa el botón primario', () => {
    const dialog = renderDialog({ confirmVariant: 'primary' })

    const confirm = within(dialog).getByRole('button', { name: 'Sí, avanzar' })
    expect(confirm).toHaveClass('bg-brand')
    expect(confirm).not.toHaveClass('bg-danger')
  })
})
