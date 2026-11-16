import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Button } from './Button'
import { EmptyState } from './EmptyState'
import { ErrorState } from './ErrorState'
import { Field } from './Field'
import { FormError } from './FormError'
import { LoadingState } from './LoadingState'

describe('primitivas UI', () => {
  it('Button responde al clic', async () => {
    const onClick = vi.fn()
    const user = userEvent.setup()

    render(<Button onClick={onClick}>Guardar</Button>)

    await user.click(screen.getByRole('button', { name: 'Guardar' }))
    expect(onClick).toHaveBeenCalledTimes(1)
  })

  it('Field asocia la etiqueta y muestra el error', () => {
    render(
      <Field id="email" label="Email" error="Este campo es obligatorio">
        <input id="email" />
      </Field>,
    )

    expect(screen.getByLabelText('Email')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Este campo es obligatorio')
  })

  it('FormError se anuncia con role alert', () => {
    render(<FormError>Error de prueba</FormError>)

    expect(screen.getByRole('alert')).toHaveTextContent('Error de prueba')
  })

  it('LoadingState se anuncia con role status', () => {
    render(<LoadingState message="Cargando vacantes" />)

    expect(screen.getByRole('status')).toHaveTextContent('Cargando vacantes')
  })

  it('EmptyState muestra título y descripción', () => {
    render(<EmptyState title="Sin resultados" description="Prueba otro filtro" />)

    expect(screen.getByRole('heading', { name: 'Sin resultados' })).toBeInTheDocument()
    expect(screen.getByText('Prueba otro filtro')).toBeInTheDocument()
  })

  it('ErrorState ofrece reintentar', async () => {
    const onRetry = vi.fn()
    const user = userEvent.setup()

    render(
      <ErrorState
        title="No se pudo cargar"
        description="Revisa la conexión"
        retryLabel="Reintentar"
        onRetry={onRetry}
      />,
    )

    await user.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })
})
