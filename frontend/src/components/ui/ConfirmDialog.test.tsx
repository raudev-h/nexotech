import { StrictMode } from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ConfirmDialog } from './ConfirmDialog'

function renderDialog(onCancel = vi.fn(), onConfirm = vi.fn()) {
  render(
    <StrictMode>
      <ConfirmDialog
        title="¿Eliminar?"
        description="No se puede deshacer."
        confirmLabel="Eliminar"
        busyLabel="Eliminando…"
        cancelLabel="Cancelar"
        busy={false}
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    </StrictMode>,
  )
  return { onCancel, onConfirm }
}

function tick() {
  return new Promise((resolve) => setTimeout(resolve, 10))
}

describe('ConfirmDialog', () => {
  it('sigue abierto en StrictMode aunque el navegador emita el close del doble montaje', async () => {
    const { onCancel } = renderDialog()

    await tick()

    expect(screen.getByRole('dialog', { name: '¿Eliminar?' })).toHaveAttribute('open')
    expect(onCancel).not.toHaveBeenCalled()
  })

  it('«Cancelar» cierra el diálogo y avisa con onCancel', async () => {
    const user = userEvent.setup()
    const { onCancel, onConfirm } = renderDialog()

    await user.click(screen.getByRole('button', { name: 'Cancelar' }))

    await waitFor(() => expect(onCancel).toHaveBeenCalledTimes(1))
    expect(onConfirm).not.toHaveBeenCalled()
  })

  it('«Eliminar» llama a onConfirm sin cerrar por su cuenta', async () => {
    const user = userEvent.setup()
    const { onCancel, onConfirm } = renderDialog()

    await user.click(screen.getByRole('button', { name: 'Eliminar' }))
    await tick()

    expect(onConfirm).toHaveBeenCalledTimes(1)
    expect(onCancel).not.toHaveBeenCalled()
  })
})
